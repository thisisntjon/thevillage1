"""Local spectator controls for replaying a village evening with one change."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
from threading import Lock, Thread
from urllib.parse import parse_qs, urlsplit
import webbrowser

from bicycle_replay import replay_bicycle
from dilemma_training_view import training_overview, view_training_case
from evening_replay import replay_evening
from mill_replay import replay_mill
from object_calibration import resolve_gain
from object_world import shared_baseline
from personality import LABELS, SHARED_BELIEF, TRAITS, default_profiles, validate_profiles
from study_dilemma import catalog as dilemma_catalog, replay_dilemma
from village import DAY, PEOPLE
from village_cast import generate_cast, validate_cast
from villager_humor import humor_style


HERE = Path(__file__).resolve().parent
CAST = HERE / "settings" / "personality-cast.json"
DEFAULT_SEED = 27
DEFAULT_DAY = 2
MAX_DAY = 30


def read_saved_cast(path=None):
    source = Path(path or CAST)
    saved = source.read_text(encoding="utf-8")
    try:
        record = json.loads(saved)
        if isinstance(record, dict) and "version" in record:
            if record["version"] != 2:
                raise ValueError("Unknown saved cast version")
            roster = validate_cast(record["roster"]) if record.get("roster") is not None else None
            return roster, validate_profiles(record.get("profiles"), roster=roster)
        return None, validate_profiles(record)
    except ValueError as error:
        raise ValueError(f"Cannot read the saved villagers in {source}: {error}") from error


def load_cast(path=None):
    try:
        return read_saved_cast(path)[1]
    except FileNotFoundError:
        return default_profiles()


def save_cast(profiles, path=None, *, roster=None):
    roster = validate_cast(roster) if roster is not None else None
    profiles = validate_profiles(profiles, roster=roster)
    destination = Path(path or CAST)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=destination.parent,
                                       prefix=".personality-", suffix=".tmp", delete=False)
    try:
        with temp:
            json.dump({"version": 2, "roster": roster, "profiles": profiles}, temp, indent=2)
            temp.write("\n")
        os.replace(temp.name, destination)
    finally:
        Path(temp.name).unlink(missing_ok=True)
    return profiles


def seed_number(value):
    if type(value) not in (str, int) or not re.fullmatch(r"-?[0-9]{1,39}", str(value)):
        raise ValueError("Use a whole-number seed with up to 39 digits")
    return int(value)


def bounded_int(value, label, low, high=None):
    if type(value) is not int or value < low or (high is not None and value > high):
        limit = f"between {low} and {high}" if high is not None else f"of at least {low}"
        raise ValueError(f"{label} must be a whole number {limit}")
    return value


def config(seed=None, day=DEFAULT_DAY, prize=40, invite=1140, profiles=None, object_influence=None, roster=None):
    day = bounded_int(day, "Day", 1)
    seed = secrets.randbits(63) if seed is None else seed_number(seed)
    if profiles is None and roster is None:
        roster = generate_cast(seed)
    if roster is None:
        people = [{"id": i, "name": name, "employer": employer, "home": f"home{i}", "goal": goal}
                  for i, (name, employer, goal, _) in enumerate(PEOPLE)]
    else:
        roster = validate_cast(roster)
        people = [{"id": p["id"], "name": p["name"], "home": f"home{p['id']}",
                   "employer": p["employer"], "goal": p["goal"], "background": p["background"]} for p in roster]
        if profiles is None:
            profiles = {p["id"]: p["personality"] for p in roster}
    names = {person["id"]: person["name"] for person in people}
    for person in people:
        person["humor_style"] = humor_style(person["id"], names)
    return {"seed": str(seed), "day": day, "max_day": max(MAX_DAY, day),
            "prize": bounded_int(prize, "Prize", 0),
            "invite": bounded_int(invite, "Invitation time", 0, DAY - 1), "assertiveness": 90,
            "roster": roster, "people": people, "profiles": validate_profiles(profiles, roster=roster),
            "traits": TRAITS, "labels": LABELS, "belief": SHARED_BELIEF, "baseline": shared_baseline(),
            "object_influence": resolve_gain(object_influence)}


class ReplayServer(ThreadingHTTPServer):
    def __init__(self, settings, port=0, cast_path=None):
        super().__init__(("127.0.0.1", port), ReplayHandler)
        self.settings = settings
        self.cast_path = cast_path
        self.cast_lock = Lock()
        self.url = f"http://127.0.0.1:{self.server_port}"


class ReplayHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def respond(self, status, data, mime="application/json; charset=utf-8"):
        content = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def local(self):
        hosts = (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (origin is None or origin in {"http://" + h for h in hosts})

    def do_GET(self):
        if not self.local():
            return self.respond(403, {"error": "Open this replay on its local address"})
        url = urlsplit(self.path)
        story_files = {
            "/story": ("story_theatre.html", "text/html; charset=utf-8"),
            "/story/player.js": ("story_player.js", "text/javascript; charset=utf-8"),
        }
        if url.path in story_files:
            filename, mime = story_files[url.path]
            source = HERE / filename
            if not source.is_file():
                return self.respond(404, {"error": "Story asset unavailable"})
            return self.respond(200, source.read_bytes(), mime)
        if url.path == "/dilemma/training":
            return self.respond(200, (HERE / "dilemma_training.html").read_bytes(), "text/html; charset=utf-8")
        if url.path == "/api/dilemma/training":
            try:
                return self.respond(200, training_overview())
            except (OSError, ValueError) as error:
                return self.respond(503, {"error": f"Cannot load the saved training results: {error}"})
        if url.path == "/dilemma":
            return self.respond(200, (HERE / "dilemma_sandbox.html").read_bytes(), "text/html; charset=utf-8")
        if url.path == "/api/dilemma":
            return self.respond(200, dilemma_catalog())
        if url.path == "/api/config":
            query = parse_qs(url.query, keep_blank_values=True)
            if "seed" in query:
                try:
                    current = self.server.settings
                    day = bounded_int(int(query.get("day", [DEFAULT_DAY])[0]), "Day", 1, current["max_day"])
                    return self.respond(200, config(seed_number(query["seed"][0]), day, current["prize"],
                                                    current["invite"], object_influence=current["object_influence"]))
                except ValueError as error:
                    return self.respond(400, {"error": str(error)})
            return self.respond(200, self.server.settings)
        if url.path == "/":
            return self.respond(200, (HERE / "personality_sandbox.html").read_bytes(), "text/html; charset=utf-8")
        return self.respond(404, {"error": "Unknown replay page"})

    def do_POST(self):
        if not self.local():
            return self.respond(403, {"error": "Open this replay on its local address"})
        if self.path not in ("/api/replay", "/api/mill", "/api/bicycle", "/api/cast", "/api/village", "/api/dilemma",
                             "/api/dilemma/training", "/api/story"):
            return self.respond(404, {"error": "Unknown replay action"})
        if self.headers.get_content_type() != "application/json":
            return self.respond(415, {"error": "Send replay settings as JSON"})
        try:
            size = bounded_int(int(self.headers.get("Content-Length", 0)), "Request length", 1, 32768)
            values = json.loads(self.rfile.read(size).decode("utf-8"))
            if not isinstance(values, dict):
                raise ValueError("Supply a replay settings object")
            if self.path == "/api/story":
                from story_training import (DEFAULT_STAGE, MAX_STAGE, heldout_comparison,
                                            load_story_study, rehearse, story_replay)
                action = values.get("action", "funeral")
                if action == "study":
                    return self.respond(200, load_story_study())
                if action == "practice":
                    start = bounded_int(values.get("start", 0), "Previous rehearsals", 0, MAX_STAGE - 1)
                    count = bounded_int(values.get("count", 12), "Rehearsals", 1, min(24, MAX_STAGE - start))
                    return self.respond(200, rehearse(start=start, count=count))
                if action not in ("funeral", "compare"):
                    raise ValueError("Choose the funeral, practice, comparison, or study")
                seed = seed_number(values.get("seed", 27))
                stage = bounded_int(values.get("stage", DEFAULT_STAGE if action == "compare" else 0),
                                    "Rehearsals", 0, MAX_STAGE)
                if action == "compare":
                    return self.respond(200, heldout_comparison(seed=seed, stage=stage))
                return self.respond(200, story_replay("funeral", seed=seed, stage=stage))
            if self.path == "/api/dilemma/training":
                return self.respond(200, view_training_case(values.get("case"), values.get("focal")))
            if self.path == "/api/dilemma":
                return self.respond(200, replay_dilemma(values.get("arrangement"), values.get("profiles")))
            settings = self.server.settings
            if self.path == "/api/village":
                if values.get("original") and values.get("saved"):
                    raise ValueError("Choose either the original cast or a saved cast")
                if values.get("original"):
                    return self.respond(200, config(DEFAULT_SEED, profiles=default_profiles(), object_influence=1.))
                roster, profiles = None, None
                if values.get("saved"):
                    try:
                        roster, profiles = read_saved_cast(self.server.cast_path)
                    except FileNotFoundError:
                        return self.respond(404, {"error": "Save a cast from Personalities to load it here."})
                day = bounded_int(values.get("day", DEFAULT_DAY), "Day", 1, settings["max_day"])
                return self.respond(200, config(values.get("seed"), day, settings["prize"], settings["invite"],
                                                profiles, settings["object_influence"], roster))
            roster = values.get("roster", settings["roster"])
            if roster is not None:
                roster = validate_cast(roster)
            profiles = validate_profiles(values.get("profiles"), roster=roster)
            if self.path == "/api/cast":
                with self.server.cast_lock:
                    save_cast(profiles, self.server.cast_path, roster=roster)
                result = {"saved": True}
            else:
                seed = seed_number(values.get("seed"))
                day = bounded_int(values.get("day"), "Day", 1, settings["max_day"])
                village = dict(prize=bounded_int(values.get("prize", settings["prize"]), "Prize", 0),
                               invite=bounded_int(values.get("invite", settings["invite"]), "Invitation time", 0, DAY - 1),
                               object_influence=values.get("object_influence", settings["object_influence"]), roster=roster)
                if self.path == "/api/mill":
                    result = replay_mill(seed, day, profiles, **village)
                elif self.path == "/api/bicycle":
                    result = replay_bicycle(seed, day, profiles, **village)
                else:
                    result = replay_evening(seed, day, profiles, values.get("mode"),
                                            values.get("assertiveness", settings["assertiveness"]), **village)
        except (ValueError, TypeError) as error:
            return self.respond(400, {"error": str(error)})
        except OSError as error:
            return self.respond(500, {"error": f"Local replay file could not be read or saved: {error}"})
        return self.respond(200, result)


_viewer_server = None


def open_from_viewer(seed, day, prize, invite, profiles, object_influence=None, roster=None):
    global _viewer_server
    settings = config(seed, DEFAULT_DAY if seed is None else day, prize, invite, profiles, object_influence, roster)
    if _viewer_server is None:
        _viewer_server = ReplayServer(settings)
        Thread(target=_viewer_server.serve_forever, daemon=True).start()
    else:
        _viewer_server.settings = settings
    webbrowser.open_new_tab(_viewer_server.url)
    return _viewer_server.url


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", help="Replay a particular generated village")
    parser.add_argument("--day", type=int, default=DEFAULT_DAY)
    parser.add_argument("--prize", type=int, default=40)
    parser.add_argument("--invite", type=int, default=1140, help="Invitation minute after midnight")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--story", action="store_true", help="Open the four-villager story theatre")
    args = parser.parse_args()
    with ReplayServer(config(args.seed, args.day, args.prize, args.invite), args.port) as server:
        address = f"{server.url}/story" if args.story else server.url
        print(f"Night Ledger: {address}", flush=True)
        if not args.no_browser:
            webbrowser.open_new_tab(address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
