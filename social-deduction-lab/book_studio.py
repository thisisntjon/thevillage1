"""Rehearse a book scene, select one take as history, and export its recorded scenes."""

import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from book_continuity import continuity_brief, continuity_review, format_handoff, promise_history, validate_promises
from book_sim import initial_state, perform_scene, validate_book
from object_calibration import save_calibration


SAVE_NAME = "campaign.json"
LOCK_NAME = ".campaign.lock"


def fingerprint(value):
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return sha256(data.encode("utf-8")).hexdigest()


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read {path.name} as JSON: {error}") from error


def world_of(book):
    return {key: value for key, value in book.items() if key != "scenes"}


def check_world_extension(previous, current):
    groups = {"cast", "locations", "facts"}
    if ({k: v for k, v in previous.items() if k not in groups}
            != {k: v for k, v in current.items() if k not in groups}):
        raise ValueError("Restore the selected book's world header or start a new project.")
    for group in groups:
        records = {item["id"]: item for item in current[group]}
        for locked in previous[group]:
            if records.get(locked["id"]) != locked:
                raise ValueError(f"Restore the selected {group} record {locked['id']!r}. New records may be appended.")


def extend_state(book, previous):
    """Keep existing state and initialize only newly authored people and places."""
    expanded = initial_state(book)
    if previous is not None:
        expanded["completed"] = list(previous["completed"])
        for key in ("knowledge", "locations", "conditionSources"):
            expanded[key].update(previous[key])
        if "interpretations" in previous:
            expanded["interpretations"] = dict(previous["interpretations"])
    return expanded


def take_record(book, state, index, seed, world_id, prior_id, history=()):
    performance = perform_scene(book, state, index, seed, history)
    record = {key: performance[key] for key in ("scene", "title", "seed", "events")}
    record["sceneHash"] = fingerprint(book["scenes"][index])
    record["world"] = world_id
    record["takeId"] = fingerprint([prior_id, record])
    return record, performance["state"]


def load_workspace(project):
    book = read_json(project / "book.json")
    validate_book(book)
    validate_promises(book)
    path = project / SAVE_NAME
    if not path.exists():
        return book, {"version": 1, "worlds": {}, "takes": [], "state": initial_state(book)}

    save = read_json(path)
    if (not isinstance(save, dict) or save.get("version") != 1 or not isinstance(save.get("takes"), list)
            or not save["takes"] or not isinstance(save.get("worlds"), dict)):
        raise ValueError("Unknown campaign save format.")
    if len(save["takes"]) > len(book["scenes"]):
        raise ValueError("The brief is missing previously selected scenes.")
    prior_id = previous_world_id = state = None
    for index, selected in enumerate(save["takes"]):
        if not isinstance(selected, dict) or type(selected.get("seed")) is not int:
            raise ValueError(f"Invalid selection for scene {index + 1}.")
        if selected.get("sceneHash") != fingerprint(book["scenes"][index]):
            raise ValueError(f"Selected scene {index + 1} has been edited. Restore the selected scene brief.")
        world_id = selected.get("world")
        if not isinstance(world_id, str) or world_id not in save["worlds"]:
            raise ValueError(f"The saved world for scene {index + 1} is missing.")
        world = save["worlds"][world_id]
        if not isinstance(world, dict) or fingerprint(world) != world_id:
            raise ValueError(f"The saved world for scene {index + 1} changed.")
        historical_book = dict(world, scenes=book["scenes"][:index + 1])
        if world_id != previous_world_id:
            validate_book(historical_book)
            if previous_world_id is not None:
                check_world_extension(save["worlds"][previous_world_id], world)
            state = extend_state(historical_book, state)
        rebuilt, state = take_record(historical_book, state, index, selected["seed"], world_id, prior_id,
                                     save["takes"][:index])
        if rebuilt != selected:
            raise ValueError(f"Selected scene {index + 1} did not reproduce its recorded events.")
        prior_id = selected["takeId"]
        previous_world_id = world_id
    if state != save.get("state"):
        raise ValueError("The campaign state differs from the replay of its selected takes.")
    check_world_extension(save["worlds"][previous_world_id], world_of(book))
    promise_history(book, save["takes"])
    return book, save


def next_record(book, save, seed):
    takes = save["takes"]
    if len(takes) == len(book["scenes"]):
        raise ValueError("All current scenes have been selected. Append a scene to book.json to continue.")
    world_id = fingerprint(world_of(book))
    state = save["state"]
    if takes and world_id != takes[-1]["world"]:
        state = extend_state(book, state)
    return take_record(book, state, len(takes), seed, world_id, takes[-1]["takeId"] if takes else None, takes)


def next_take(book, save, seed):
    record, state = next_record(book, save, seed)
    promise_history(book, [*save["takes"], record])
    return record, state


@contextmanager
def selection_lock(project):
    # Lock a stable sidecar: replacing campaign.json must not change the locked inode.
    with (project / LOCK_NAME).open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            if handle.tell() == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise ValueError("Another selection is in progress. Retry with the preview's take ID.") from error
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise ValueError("Another selection is in progress. Retry with the preview's take ID.") from error
            yield


def select(project, seed, requested_id):
    # Evaluate against the observed head first. Check again under the write lock
    # so a competing selection cannot silently move this request to the next scene.
    book, save = load_workspace(project)
    if requested_id:
        for take in save["takes"]:
            if take["takeId"] == requested_id:
                if take["seed"] != seed:
                    raise ValueError("The requested seed differs from the selected take.")
                return take
    candidate, state = next_take(book, save, seed)
    if requested_id is not None and requested_id != candidate["takeId"]:
        raise ValueError("This preview no longer matches the scene, seed, or selected history. Rehearse again.")
    with selection_lock(project):
        current_book, current_save = load_workspace(project)
        if current_save["takes"] and current_save["takes"][-1]["takeId"] == candidate["takeId"]:
            return current_save["takes"][-1]
        if current_save != save or current_book != book:
            raise ValueError("The book or campaign advanced during selection. Rehearse the current scene.")
        worlds = dict(save["worlds"])
        worlds[candidate["world"]] = world_of(book)
        save_calibration(project / SAVE_NAME, dict(save, takes=[*save["takes"], candidate], state=state, worlds=worlds))
    return candidate


def export_draft(project, output):
    book, save = load_workspace(project)
    if not save["takes"]:
        raise ValueError("Select a scene before exporting its draft.")
    path = output.resolve()
    protected = {project / name for name in ("book.json", SAVE_NAME, LOCK_NAME, "source.json", "source.txt")}
    original = (project / "original").resolve()
    if (project / "source.json").is_file():
        source = read_json(project / "source.json")
        if source.get("suppliedPath"):
            protected.add(Path(source["suppliedPath"]).resolve())
    if path in protected or path == original or original in path.parents:
        raise ValueError("Choose a new draft path outside the manuscript source and campaign files.")
    if path.exists():
        raise ValueError(f"Output already exists: {path}. Choose a new draft filename.")
    lines = [f"# {book['title']}", ""]
    for take in save["takes"]:
        lines.extend([f"## {take['title']}", ""])
        for event in take["events"]:
            if event["kind"] != "wait":
                lines.extend([event["text"], ""])
    # Stage the entire text before publishing to a previously unused filename.
    tmp = NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", newline="\n", delete=False)
    temporary = Path(tmp.name)
    try:
        with tmp:
            tmp.write("\n".join(lines))
        if os.name == "nt":
            os.rename(temporary, path)  # Windows rename refuses an existing destination.
        else:
            os.link(temporary, path)  # Atomic create without replacing a concurrent export.
    finally:
        temporary.unlink(missing_ok=True)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "rehearse", "select", "export", "brief", "review"):
        command = commands.add_parser(name)
        command.add_argument("project", type=Path)
        if name in ("rehearse", "select"):
            command.add_argument("--seed", type=int, required=True)
        if name == "select":
            command.add_argument("--take-id", help="select the exact preview, safe to retry")
        if name == "brief":
            command.add_argument("--actor", help="limit the handoff to this actor's known facts and promises")
        if name == "export":
            command.add_argument("--out", type=Path, required=True)
        else:
            command.add_argument("--json", action="store_true", help="print the structured result")
    args = parser.parse_args(argv)
    project = args.project.resolve()
    try:
        if args.command == "export":
            print(export_draft(project, args.out))
            return
        if args.command == "select":
            result = select(project, args.seed, args.take_id)
        elif args.command in ("brief", "review"):
            book, save = load_workspace(project)
            result = continuity_brief(book, save, args.actor) if args.command == "brief" else continuity_review(book, save)
        elif args.command == "status":
            brief = read_json(project / "book.json")
            if isinstance(brief, dict) and not brief.get("scenes") and not (project / SAVE_NAME).exists():
                result = {"title": brief.get("title", ""), "selected": 0, "total": 0, "nextScene": None,
                          "message": "Fill in the cast, locations, facts and first scene in book.json."}
            else:
                book, save = load_workspace(project)
                selected = len(save["takes"])
                result = {"title": book["title"], "selected": selected, "total": len(book["scenes"]),
                          "nextScene": book["scenes"][selected]["id"] if selected < len(book["scenes"]) else None}
        else:
            book, save = load_workspace(project)
            take, state = next_take(book, save, args.seed)
            result = dict(take, state=state)
        if args.json:
            print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))
        elif args.command in ("brief", "review"):
            print(format_handoff(result))
        elif args.command == "status":
            print(f"{result['title']} | {result['selected']} of {result['total']} scenes selected")
            print(result.get("message") or (f"Next scene: {result['nextScene']}" if result["nextScene"] else "Current brief completed."))
        else:
            print(f"{'Selected' if args.command == 'select' else 'Rehearsal'} | {result['title']} | seed {result['seed']}")
            for event in result["events"]:
                speaker = event["actor"] or "Dungeon Master"
                print(f"{event['id']}  [{speaker}]  {event['text']}")
            print(f"Take ID: {result['takeId']}")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Book studio: {error}\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
