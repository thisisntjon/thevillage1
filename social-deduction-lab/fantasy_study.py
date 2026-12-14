"""Run the thousand-rehearsal Lanternhold study and replay it from disk."""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import fmean

from fantasy_rehearsal import frozen_take, rehearse
from fantasy_world import make_plan
from object_calibration import save_calibration
from story_engine import NAMES, run_story
from story_premises import HELD_OUT
from story_training import Performer, TEST_SEEDS, Take, digest, story_score


WORLD = 17
STAGES = (0, 8, 24, 60, 120, 240, 500, 750, 1000)
FANTASY_SEEDS = tuple(range(32))
RESULTS = Path(__file__).with_name("results")
CHECKPOINT = RESULTS / "lanternhold-1000-cast.json"
REPORT = RESULTS / "lanternhold-1000-study.json"


def observation(story):
    events = [event for scene in story["scenes"] for event in scene["events"]]
    counts = Counter(event["kind"] for event in events)
    return {
        "seed": story["seed"], "score": round(story_score(story), 6),
        "ending": story["ending"]["key"], "metrics": story["metrics"],
        "asides": counts["aside"], "offers": counts["offer"],
        "factsDisclosed": len({event["factId"] for event in events if "factId" in event}),
        "notebookUses": sum(bool(event.get("fromNotebook")) for event in events),
        "digest": digest(story),
    }


def summarize(rows):
    return {
        "takes": len(rows), "meanScore": round(fmean(row["score"] for row in rows), 4),
        "meanAnswers": round(fmean(row["metrics"]["answered_questions"] for row in rows), 4),
        "meanAsides": round(fmean(row["asides"] for row in rows), 4),
        "meanOffers": round(fmean(row["offers"] for row in rows), 4),
        "meanFactsDisclosed": round(fmean(row["factsDisclosed"] for row in rows), 4),
        "takesUsingNotebook": sum(bool(row["notebookUses"]) for row in rows),
        "continuityErrors": sum(row["metrics"]["continuity_errors"] for row in rows),
        "endings": dict(sorted(Counter(row["ending"] for row in rows).items())),
    }


def fantasy_arm(plan, cast, notebooks):
    rows = [observation(frozen_take(plan, seed, cast, notebooks)) for seed in FANTASY_SEEDS]
    return {"summary": summarize(rows), "rows": rows}


def ferry_arm(cast):
    rows = []
    for seed in TEST_SEEDS:
        policies = {performer.seat: Take(performer) for performer in cast}
        rows.append(observation(run_story(HELD_OUT, seed, policies)))
    return {"summary": summarize(rows), "rows": rows}


def record(cast, notebooks):
    return {"world": WORLD, "rehearsals": STAGES[-1], "format": 1,
            "performers": [actor.snapshot() for actor in cast], "notebooks": notebooks}


def study():
    plans = [make_plan(WORLD, chapter) for chapter in (1, 2)]
    fresh = [Performer(seat) for seat in range(len(NAMES))]
    empty_books = [{} for _ in NAMES]
    report = {"world": WORLD, "rehearsals": STAGES[-1], "fantasySeeds": list(FANTASY_SEEDS),
              "transferPremise": HELD_OUT["id"], "transferSeeds": list(TEST_SEEDS), "milestones": []}
    for number, cast, books in rehearse(WORLD, STAGES[-1], STAGES):
        frozen = digest(record(cast, books))
        arms = [fantasy_arm(plan, cast, books) for plan in plans]
        # A fresh actor receives one private fact when assigned a chapter.
        known = [[len(set(books[role["seat"]]) | {role["privateFactId"]}) for role in plan["brief"]["roles"]]
                 for plan in plans]
        report["milestones"].append({"rehearsals": number, "knownFactsBySeat": known, "chapters": arms})
        if number == STAGES[-1]:
            report["controls"] = {
                "craftOnly": [fantasy_arm(plan, cast, empty_books) for plan in plans],
                "loreOnly": [fantasy_arm(plan, fresh, books) for plan in plans],
            }
            report["transfer"] = {"before": ferry_arm(fresh), "after": ferry_arm(cast)}
            checkpoint = record(cast, books)
            report["checkpointDigest"] = digest(checkpoint)
        if frozen != digest(record(cast, books)):
            raise RuntimeError("An evaluation changed the rehearsing cast.")
        print(f"{number:4d} rehearsals | " + " / ".join(str(arm["summary"]["meanScore"]) for arm in arms))
    if [actor["rehearsals"] for actor in checkpoint["performers"]] != [STAGES[-1]] * len(NAMES):
        raise RuntimeError("The ensemble did not complete the requested rehearsal count.")
    save_calibration(CHECKPOINT, checkpoint)
    save_calibration(REPORT, report)


def verify():
    checkpoint = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    if digest(checkpoint) != report["checkpointDigest"] or checkpoint["rehearsals"] != STAGES[-1]:
        raise ValueError("Study and cast checkpoint differ.")
    cast = [Performer(seat, actor) for seat, actor in enumerate(checkpoint["performers"])]
    final = report["milestones"][-1]
    for chapter in (1, 2):
        plan = make_plan(checkpoint["world"], chapter)
        replay = fantasy_arm(plan, cast, checkpoint["notebooks"])
        if replay != final["chapters"][chapter - 1]:
            raise ValueError(f"Chapter {chapter} replay diverged from the archived evaluation.")
    if ferry_arm(cast) != report["transfer"]["after"]:
        raise ValueError("The held-out ferry replay diverged from the archived evaluation.")
    print("Replayed 64 fantasy performances and 32 held-out ferry performances from the saved ensemble.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="load the saved ensemble and replay the final panel")
    if parser.parse_args().verify:
        verify()
    else:
        study()
