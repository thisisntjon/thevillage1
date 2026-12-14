"""Replay an archived book opening and compare two interventions on matched continuation seeds."""

import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from book_sim import initial_state, perform_scene, validate_book
from book_studio import fingerprint, read_json


def prepare_book(original, experiment):
    book = deepcopy(original)
    cast = {actor["id"]: actor for actor in book["cast"]}
    for actor, card in experiment["cards"].items():
        cast[actor]["characterCard"] = card
    book["facts"].extend(experiment["facts"])
    for actor, facts in experiment.get("initialKnowledge", {}).items():
        cast[actor]["knows"].extend(facts)
    places = {place["id"]: place for place in book["locations"]}
    for place, conditions in experiment.get("extraConditions", {}).items():
        if places[place]["conditions"].keys() & conditions.keys():
            raise ValueError("The experiment may only append starting conditions")
        places[place]["conditions"].update(conditions)
    book["locations"].extend(experiment.get("locations", []))
    book["scenes"] = [book["scenes"][0], *experiment["scenes"]]
    if len(book["scenes"]) != 3:
        raise ValueError("Supply one conversation and one downstream scene")
    validate_book(book)
    return book


def intervention(book, contrast, arm):
    result = deepcopy(book)
    actions = result["scenes"][1]["actions"]
    alternatives = {contrast["control"], contrast["treatment"]}
    if len(alternatives) != 2 or {a["id"] for a in actions
                                 if a["id"] in alternatives and a["actor"] == contrast["actor"]} != alternatives:
        raise ValueError("Both interventions must be distinct actions of the same character")
    actions[:] = [a for a in actions if a["id"] not in alternatives or a["id"] == contrast[arm]]
    return result


def one_action(take, actor, options):
    matches = [e for e in take["events"] if e["kind"] == "act" and e["actor"] == actor and e["action"] in options]
    if len(matches) != 1:
        raise ValueError(f"Expected one of {options} for {actor} in {take['scene']} seed {take['seed']}")
    return matches[0]


def reader_text(*takes):
    parts = []
    for take in takes:
        parts.append("## " + take["title"])
        parts.extend(e["text"] for e in take["events"] if e["kind"] != "wait")
    return "\n\n".join(parts) + "\n"


def run_arm(book, prefix, seed, spec):
    hall = perform_scene(book, prefix["state"], 1, seed)
    later = perform_scene(book, hall["state"], 2, seed)
    contrast, outcome = spec["contrast"], spec["outcome"]
    cue = one_action(hall, contrast["actor"], (contrast["control"], contrast["treatment"]))
    reply = one_action(hall, outcome["actor"], (outcome["admit"], outcome["defer"]))
    if cue["beat"] != contrast["beat"] or cue["beat"] >= reply["beat"]:
        raise ValueError("The intervention must occur at its designated beat before the reply")
    disclosed = reply["action"] == outcome["admit"]
    known = hall["state"]["knowledge"][contrast["actor"]]
    if ((outcome["fact"] in known) != disclosed or
            (disclosed and known[outcome["fact"]] != reply["id"])):
        raise ValueError("Disclosure and its witness receipt disagree")
    for absent in set(prefix["state"]["knowledge"]) - set(book["scenes"][1]["cast"] + book["scenes"][2]["cast"]):
        if later["state"]["knowledge"][absent] != prefix["state"]["knowledge"][absent]:
            raise ValueError(f"Absent character {absent} acquired knowledge")
    preceding = set()
    for take in (prefix, hall, later):
        for event in take["events"]:
            if event["id"] in preceding or not preceding.issuperset(event["refs"]):
                raise ValueError(f"Broken event history at {event['id']}")
            preceding.add(event["id"])
    hall_actions = [e for e in hall["events"] if e["kind"] == "act"]
    evening_actions = [e for e in later["events"] if e["kind"] == "act"]
    if not evening_actions:
        raise ValueError("The later scene needs an observable action")
    return ({
        "cue": cue["action"], "cueEvent": cue["id"], "answer": reply["action"],
        "answerEvent": reply["id"], "answerRefs": reply["refs"],
        "answerMotivators": reply.get("motivators", []),
        "learnedAtHall": known.get(outcome["fact"]),
        "learnedByEvening": later["state"]["knowledge"][contrast["actor"]].get(outcome["fact"]),
        "hallActions": [e["action"] for e in hall_actions],
        "eveningActions": [{"action": e["action"], "event": e["id"], "refs": e["refs"]} for e in evening_actions],
        "hallHash": fingerprint(hall), "eveningHash": fingerprint(later),
    }, reader_text(prefix, hall), reader_text(later))


def study(project, archive_path, spec_path, prefix_seed):
    path = project / "book.json"
    original, archive, spec = read_json(path), read_json(archive_path), read_json(spec_path)
    if sha256(path.read_bytes()).hexdigest() != archive["packetSha256"]:
        raise ValueError("The source book differs from the archived study packet")
    archived = {r["openingSeed"]: r for r in archive["rows"]}
    start, end = archive["design"]["openingSeeds"]
    if len(archived) != len(archive["rows"]) or sorted(archived) != list(range(start, end + 1)):
        raise ValueError("Archived seed list differs from its design")
    opening = perform_scene(original, initial_state(original), 0, prefix_seed)
    old_state = opening["state"]
    book = prepare_book(original, spec)
    prefix = perform_scene(book, initial_state(book), 0, prefix_seed)
    digest = fingerprint(opening["events"])
    if digest != archived[prefix_seed]["openingLedgerHash"] or prefix["events"] != opening["events"]:
        raise ValueError("The take no longer matches the archived opening ledger")
    for section in ("knowledge", "locations", "conditionSources"):
        for group, values in old_state[section].items():
            if not values.items() <= prefix["state"][section][group].items():
                raise ValueError(f"The frozen opening lost or changed a state entry in {group}")

    contrast, outcome = spec["contrast"], spec["outcome"]
    books = {"free": book, **{arm: intervention(book, contrast, arm) for arm in ("control", "treatment")}}
    rows, drafts, evenings = [], {}, {}
    counts = {arm: Counter() for arm in books}
    transitions = Counter()
    for seed in sorted(archived):
        pair = {}
        for arm, packet in books.items():
            data, prose, evening = run_arm(packet, prefix, seed, spec)
            if arm != "free" and data["cue"] != contrast[arm]:
                raise ValueError(f"Assigned action failed for {arm} on seed {seed}")
            data["draft"] = fingerprint(prose)
            data["eveningDraft"] = fingerprint(evening)
            drafts[data["draft"]] = prose
            evenings[data["eveningDraft"]] = evening
            counts[arm][data["answer"]] += 1
            pair[arm] = data
        chosen = "control" if pair["free"]["cue"] == contrast["control"] else "treatment"
        if pair["free"] != pair[chosen]:
            raise ValueError(f"Free choice differs from its matched intervention on seed {seed}")
        before, after = (pair[a]["answer"] for a in ("control", "treatment"))
        transitions[f"{before} -> {after}"] += 1
        rows.append({"seed": seed, "changedToDisclosure": before == outcome["defer"] and after == outcome["admit"],
                     **pair})
    return {
        "design": {"prefixSeed": prefix_seed, "prefixLedgerHash": digest, "openingTextHash": fingerprint(reader_text(prefix)),
                   "sourcePacketSha256": archive["packetSha256"], "experimentHash": fingerprint(spec),
                   "continuationSeeds": sorted(archived), "sameEveningSeedAsHall": True,
                   "contrast": contrast, "outcome": outcome},
        "answerCounts": {arm: dict(counter) for arm, counter in counts.items()},
        "matchedTransitions": dict(transitions), "drafts": drafts, "evenings": evenings, "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--experiment", required=True, type=Path)
    parser.add_argument("--prefix-seed", required=True, type=int)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--out", type=Path, help="Create a new results file")
    output.add_argument("--verify", type=Path, help="Repeat all runs and compare with a saved result")
    args = parser.parse_args()
    results = study(args.project, args.archive, args.experiment, args.prefix_seed)
    if args.verify:
        if read_json(args.verify) != results:
            parser.exit(1, "Saved study differs from replay\n")
    else:
        if args.out.exists():
            parser.error("Results path already exists. Use --verify or choose a new path.")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.out.parent) as scratch:
            staged = Path(scratch) / "results.json"
            staged.write_text(json.dumps(results, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                              encoding="utf-8")
            # Publish a complete file; a concurrent publisher cannot replace this one.
            if os.name == "nt":
                os.rename(staged, args.out)
            else:
                os.link(staged, args.out)
    print(json.dumps({"seeds": len(results["rows"]), "distinctOpenings": len(results["drafts"]),
                      "answers": results["answerCounts"], "transitions": results["matchedTransitions"]}, indent=2))


if __name__ == "__main__":
    main()
