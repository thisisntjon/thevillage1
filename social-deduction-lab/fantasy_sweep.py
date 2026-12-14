"""Rebuild the 1,000 actual rehearsals, audit their choices, and compare frozen DM cues."""

import gzip
import json
from collections import Counter
from pathlib import Path
from statistics import fmean
from tempfile import NamedTemporaryFile
from unittest.mock import patch

import fantasy_rehearsal as rehearsal
import fantasy_study as study
import story_engine as engine
from fantasy_world import make_plan
from object_calibration import save_calibration
from story_training import digest, story_score


CORPUS = study.RESULTS / "lanternhold-1000-practice.jsonl.gz"
RESULT = study.RESULTS / "lanternhold-1000-sweep.json"


def player_events(story):
    return [event for scene in story["scenes"] for event in scene["events"]
            if event["actor"] is not None and event["kind"] != "resolve"]


def practice_summary(rows, plans):
    counts = Counter()
    lines, turns, epilogues = set(), set(), set()
    by_kind = {}
    endings, cues, uptake = Counter(), Counter(), Counter()
    sponsors = {1: Counter(), 2: Counter()}
    for row in rows:
        story, chapter = row["story"], row["chapter"]
        moves = player_events(story)
        kind = story["ending"]["key"]
        endings[(chapter, kind)] += 1
        epilogues.add((chapter, story["ending"]["text"]))
        turns.add((chapter, tuple((e["actor"], e["kind"]) for e in moves)))
        lines.update(e["text"] for e in moves)
        for e in moves:
            by_kind.setdefault(e["kind"], set()).add(e["text"])
        counts.update(e["kind"] for e in moves)
        counts["continuityErrors"] += story["metrics"]["continuity_errors"]
        counts["hasAside"] += any(e["kind"] == "aside" for e in moves)
        counts["hasNotebook"] += any(e.get("fromNotebook") for e in moves)
        counts["notebookLines"] += sum(bool(e.get("fromNotebook")) for e in moves)
        refs = set(story["ending"]["refs"])
        counts["endingCitesNotebook"] += any(e["id"] in refs and e.get("fromNotebook") for e in moves)
        available = any(e.get("unlocks") for e in moves) and any(e["kind"] == "offer" for e in moves)
        counts["compromiseAvailable"] += available
        if kind == "third":
            sponsor = next(e["speaker"] for e in moves if e["kind"] == "offer" and e["id"] in refs)
            sponsors[chapter][sponsor] += 1
        # The resolver uses the presence of studied_lore for deduplication and reads the spoken evidence.
        premise = dict(plans[chapter - 1]["premise"], studied_lore={})
        if engine._resolution(premise, moves)[0] != kind:
            raise ValueError("Saved choice differs from the resolver on the observed dialogue.")
        pivotal = [e for i, e in enumerate(moves)
                   if engine._resolution(premise, moves[:i] + moves[i + 1:])[0] != kind]
        peer_sensitive = any(e["actor"] != story["owner"] for e in pivotal)
        counts["peerSensitive"] += peer_sensitive
        counts["peerSensitiveCompromises"] += peer_sensitive and kind == "third"
        counts["pivotalNotebook"] += any(e.get("fromNotebook") for e in pivotal)
        counts["citesOwnerArgument"] += any(e["id"] in refs and e["actor"] == story["owner"]
                                            and e["kind"] == "press" for e in moves)
        for scene in story["scenes"][1:]:
            frame, *rest = scene["events"]
            cue = frame["agenda"]
            cues[cue] += 1
            if cue == "question":
                uptake[cue] += any(e["kind"] == "answer" and frame["refs"][0] in e["refs"] for e in rest)
            elif cue == "cost":
                uptake[cue] += any(e["kind"] == "offer" for e in rest)
            elif cue == "decision":
                uptake[cue] += kind == "third"
    return {"games": len(rows), "meanScore": round(fmean(story_score(r["story"]) for r in rows), 4),
            "counts": counts, "differentLines": len(lines), "lineCountsByKind": {k: len(v) for k, v in by_kind.items()},
            "differentActorMoveSequences": len(turns), "differentEpilogues": len(epilogues),
            "endings": {ch: {end: endings[ch, end] for end in ("keep", "risk", "third")} for ch in (1, 2)},
            "sponsors": sponsors, "dmCues": cues, "cueUptake": uptake}


def floor_experiment(plan, cast, books, saved):
    actual = rehearsal.frozen_take(plan, saved["seed"], cast, books)
    if study.observation(actual) != saved:
        raise ValueError("Frozen replay diverged from the original milestone record.")
    original = engine._dm_prompt

    def ordinary_floor(*args):
        agenda, text, refs = original(*args)
        # Keep the question and narration. Only suppress priority in speaker ordering.
        return ("ordinary_floor" if agenda == "question" else agenda), text, refs

    with patch.object(engine, "_dm_prompt", ordinary_floor):
        alternate = rehearsal.frozen_take(plan, saved["seed"], cast, books)
    return {"chapter": plan["brief"]["title"], "seed": saved["seed"],
            "questionCue": any(s["events"][0]["agenda"] == "question" for s in actual["scenes"]),
            "prioritizedAnswers": actual["metrics"]["answered_questions"],
            "ordinaryAnswers": alternate["metrics"]["answered_questions"],
            "prioritizedEnding": actual["ending"]["key"], "ordinaryEnding": alternate["ending"]["key"],
            "samePlayerEvents": player_events(actual) == player_events(alternate)}


def lore_and_voice(rows, books, plans):
    provenance = {index + 1: {e["id"]: e for e in player_events(row["story"])}
                  for index, row in enumerate(rows)}
    latest_acquisition = max(entry["practice"] for book in books for entry in book.values())
    direct_questions = [{text for text in p["premise"]["questions"]} for p in plans]
    margin_question = plans[1]["premise"]["questions"][3]
    margin_fact = plans[1]["brief"]["roles"][3]["privateFactId"]
    by_fact, first_seen, question_counts = {}, {}, Counter()
    margin_responses = Counter()
    for row in rows:
        number, chapter, story = row["rehearsal"], row["chapter"], row["story"]
        events = provenance[number]
        for event in events.values():
            first_seen.setdefault(event["text"], number)
            if "factId" in event:
                count = by_fact.setdefault(event["factId"], Counter())
                count["spoken"] += 1
                if event.get("fromNotebook"):
                    origin = books[event["actor"]][event["factId"]]
                    source = provenance[origin["practice"]][origin["event"]]
                    if (origin["practice"] >= number or source.get("factId") != event["factId"]
                            or source["kind"] != "disclose" or source["speaker"] != origin["speaker"]):
                        raise ValueError("A borrowed line lacks a matching prior disclosure.")
                    count["borrowed"] += 1
                    count["borrowedInEnding"] += event["id"] in story["ending"]["refs"]
            if event["kind"] == "ask":
                label = "specific" if event["text"] in direct_questions[chapter - 1] else "generic"
                question_counts[label + "Asked"] += 1
            elif event["kind"] == "answer":
                question = events[event["refs"][0]]
                label = "specific" if question["text"] in direct_questions[chapter - 1] else "generic"
                question_counts[label + "Answered"] += 1
                if question["text"] == margin_question and books[event["actor"]][margin_fact]["practice"] < number:
                    margin_responses[event["text"]] += 1
    return {"allSeatsKnowAllFactsAfter": latest_acquisition, "facts": by_fact, "questions": question_counts,
            "knownMarginQuestion": margin_question, "knownMarginResponses": margin_responses,
            "distinctLinesByRehearsal200": sum(n <= 200 for n in first_seen.values()),
            "lastNewLineAt": max(first_seen.values())}


def main():
    archive = json.loads(study.REPORT.read_text(encoding="utf-8"))
    checkpoint = json.loads(study.CHECKPOINT.read_text(encoding="utf-8"))
    milestones = {m["rehearsals"]: m for m in archive["milestones"]}
    plans = [make_plan(study.WORLD, n) for n in (1, 2)]
    rows, floor = [], []

    def capture(premise, seed, policies):
        story = engine.run_story(premise, seed, policies)
        number = len(rows) + 1
        chapter = 1 + (number - 1) % 2
        if story["premise_id"] != plans[chapter - 1]["premise"]["id"]:
            raise ValueError("A captured game used a different adventure from the original curriculum.")
        rows.append({"rehearsal": number, "chapter": chapter, "story": story})
        return story

    training = rehearsal.rehearse(study.WORLD, 1000, study.STAGES)
    for stage in study.STAGES:
        # Capture training alone. Frozen evaluations never enter the practice archive.
        with patch.object(rehearsal, "run_story", capture):
            number, cast, books = next(training)
        if number != stage or len(rows) != stage:
            raise ValueError("Milestone and transcript numbering disagree.")
        panel = milestones[stage]["chapters"]
        pairs = [floor_experiment(plan, cast, books, saved)
                 for plan, chapter in zip(plans, panel) for saved in chapter["rows"]]
        floor.append({"rehearsals": stage, "pairs": pairs})
    if study.record(cast, books) != checkpoint or digest(checkpoint) != archive["checkpointDigest"]:
        raise ValueError("Reconstructed performers and notebooks differ from the saved experiment.")
    report = {"world": study.WORLD, "checkpointDigest": archive["checkpointDigest"], "transcriptDigest": digest(rows),
              "pilot": practice_summary(rows[:24], plans), "full": practice_summary(rows, plans),
              "bands": [practice_summary(rows[i:i+200], plans) for i in range(0, 1000, 200)],
              "chapters": [practice_summary([r for r in rows if r["chapter"] == n], plans) for n in (1, 2)],
              "voiceAndProvenance": lore_and_voice(rows, books, plans),
              "speakerPriority": floor}
    body = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows)
    with NamedTemporaryFile(dir=CORPUS.parent, delete=False) as output:
        temp = Path(output.name)
    try:
        temp.write_bytes(gzip.compress(body.encode("utf-8"), compresslevel=9, mtime=0))
        temp.replace(CORPUS)
    finally:
        temp.unlink(missing_ok=True)
    save_calibration(RESULT, report)
    print(f"Validated {len(rows)} practice transcripts and {sum(len(s['pairs']) for s in floor)} archived "
          f"performances with matched speaker-order comparisons.")


if __name__ == "__main__":
    main()
