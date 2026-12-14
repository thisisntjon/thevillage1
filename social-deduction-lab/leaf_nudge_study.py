"""Replay the same silver-map takes with the usual director and one optional leaf reading."""

import argparse
from collections import Counter
import json
from pathlib import Path

from fantasy_rehearsal import _available_premise, _events, production
from fantasy_world import make_plan
from object_calibration import save_calibration
from story_answers import factual_credit
from story_training import digest


WORLD, CHAPTER = 17, 2
RULES, NUDGE = "source-v1", "leaf-v1"
TAKES = range(32)
CHECKPOINTS = (0, 1000)
REPORT = Path(__file__).with_name("results") / "lanternhold-leaf-nudge.json"
# Published Phase 1 control counts: takes with a disclosure, a margin question, a verified answer.
PREVIOUS = {0: (20, 5, 1), 1000: (1, 11, 0)}


def observe(story, premise):
    events = list(_events(story))
    by_id = {event["id"]: event for event in events}
    question_ids = [event["id"] for event in events
                    if event["kind"] == "ask" and event.get("questionTopic") == "map-margin"]
    readings = [event["id"] for event in events if event["kind"] == "disclose"
                and event["factId"].endswith("/map-margin")]
    replies = []
    for index, event in enumerate(events):
        if event["kind"] != "answer" or event.get("questionId") not in question_ids:
            continue
        prior = events[:index]
        heard = any(e["id"] in readings and event["actor"] in e["witnesses"] for e in prior)
        verified = factual_credit(event, by_id[event["questionId"]], prior, premise)
        replies.append({"id": event["id"], "question": event["questionId"], "mode": event["answerMode"],
                        "text": event["text"], "heardLeaf": heard, "source": event["sourceEventId"],
                        "verified": verified})
    if sum(reply["verified"] for reply in replies) != story["metrics"]["factual_answers"]:
        raise ValueError("The performance score disagrees with its evidence.")

    ending = story["ending"]
    volunteer = None
    if ending["key"] == "third":
        volunteer, = [by_id[ref]["speaker"] for ref in ending["refs"] if by_id[ref]["kind"] == "offer"]
    return {"storyDigest": digest(story), "marginQuestions": question_ids, "leafReadings": readings,
            "marginReplies": replies, "engagedReplies": story["metrics"]["engaged_replies"],
            "ending": ending["key"], "volunteer": volunteer}


def actor_lines(events, omit=()):
    """Compare visible dialogue by scene, actor, move and text independently of ledger numbering."""
    return [(e["scene"], e["actor"], e["kind"], e["text"]) for e in events
            if e["actor"] is not None and e["kind"] != "resolve" and e["id"] not in omit]


def paired_take(seed, rehearsals, premise):
    options = {"answer_rules": RULES}
    control = production(WORLD, seed, rehearsals, CHAPTER, **options)
    directed = production(WORLD, seed, rehearsals, CHAPTER, **options, director_nudge=NUDGE)
    if control["practice"]["policyDigest"] != directed["practice"]["policyDigest"]:
        raise ValueError(f"Cast differs between arms at take {seed}.")
    before, after = control["story"], directed["story"]
    ordinary = list(_events(before))
    nudged = list(_events(after))
    cues = [event for event in nudged if event["kind"] == "dm_nudge"]
    if len(cues) > 1 or any(event["kind"] == "dm_nudge" for event in ordinary):
        raise ValueError(f"Director exceeded the assigned budget at take {seed}.")
    invitation = None
    extra_readings = []
    if cues:
        cue, = cues
        start = nudged.index(cue)
        if ordinary[:start] != nudged[:start]:
            raise ValueError(f"Take {seed} diverged before the intervention.")
        extra_readings = [e["id"] for e in nudged if e["kind"] == "disclose" and cue["id"] in e["refs"]]
        if len(extra_readings) != int(cue["accepted"]):
            raise ValueError(f"Invitation receipt disagrees with the reading at take {seed}.")
        invitation = {"id": cue["id"], "scene": cue["scene"], "question": cue["refs"][0],
                      "accepted": cue["accepted"], "reading": next(iter(extra_readings), None)}
    elif before != after:
        raise ValueError(f"Take {seed} changed without an invitation.")
    regular, all_directed = actor_lines(ordinary), actor_lines(nudged)
    unprompted = actor_lines(nudged, extra_readings)
    if len(regular) != 12 or len(unprompted) != len(regular):
        raise ValueError(f"An ordinary actor turn was added or lost at take {seed}.")
    return {"take": seed, "invitation": invitation, "actorDialogueChanged": regular != all_directed,
            "regularDialogueChanged": regular != unprompted, "extraActorTurns": len(extra_readings),
            "control": observe(before, premise), "nudged": observe(after, premise)}


def arm_totals(rows):
    replies = [reply for row in rows for reply in row["marginReplies"]]
    return {"leafReadTakes": sum(bool(r["leafReadings"]) for r in rows),
            "marginQuestionTakes": sum(bool(r["marginQuestions"]) for r in rows),
            "overlapTakes": sum(bool(r["marginQuestions"] and r["leafReadings"]) for r in rows),
            "verifiedAnswerTakes": sum(any(a["verified"] for a in r["marginReplies"]) for r in rows),
            "marginReplies": len(replies), "marginRepliesAfterHearing": sum(r["heardLeaf"] for r in replies),
            "verifiedMarginReplies": sum(r["verified"] for r in replies),
            "marginReplyModes": dict(sorted(Counter(r["mode"] for r in replies).items())),
            "engagedRepliesAllTopics": sum(r["engagedReplies"] for r in rows),
            "endings": dict(sorted(Counter(r["ending"] for r in rows).items()))}


def panel(rehearsals, premise):
    rows = [paired_take(seed, rehearsals, premise) for seed in TAKES]
    arms = {arm: arm_totals([row[arm] for row in rows]) for arm in ("control", "nudged")}
    control = arms["control"]
    reproduced = (control["leafReadTakes"], control["marginQuestionTakes"], control["verifiedAnswerTakes"])
    if reproduced != PREVIOUS[rehearsals]:
        raise ValueError(f"Control at {rehearsals} rehearsals differs from the published Phase 1 results.")

    invited = [row for row in rows if row["invitation"] is not None]
    accepted = sum(row["invitation"]["accepted"] for row in invited)
    gain, loss = [], []
    for row in rows:
        before = sum(r["verified"] for r in row["control"]["marginReplies"])
        after = sum(r["verified"] for r in row["nudged"]["marginReplies"])
        if after > before:
            gain.append(row["take"])
        elif after < before:
            loss.append(row["take"])
    pairs = {"invitations": len(invited), "accepted": accepted, "passed": len(invited) - accepted,
             "extraDmBeats": len(invited), "extraActorTurns": sum(r["extraActorTurns"] for r in rows),
             "actorDialogueChanged": sum(r["actorDialogueChanged"] for r in rows),
             "regularDialogueChanged": sum(r["regularDialogueChanged"] for r in rows),
             "verifiedAnswerGains": gain, "verifiedAnswerLosses": loss,
             "verifiedAnswerTies": len(rows) - len(gain) - len(loss),
             "endingChanged": [r["take"] for r in rows if r["control"]["ending"] != r["nudged"]["ending"]],
             "sameEndingDifferentVolunteer": [r["take"] for r in rows
                                              if r["control"]["ending"] == r["nudged"]["ending"]
                                              and r["control"]["volunteer"] != r["nudged"]["volunteer"]]}
    return {"rehearsals": rehearsals, "arms": arms, "paired": pairs, "takes": rows}


def study():
    plan = make_plan(WORLD, CHAPTER)
    premise = _available_premise(plan, [{} for _ in plan["brief"]["roles"]])
    premise["answerRules"] = RULES
    return {"version": 1, "world": WORLD, "chapter": CHAPTER, "answerRules": RULES, "nudge": NUDGE,
            "takeSeeds": list(TAKES), "panels": [panel(stage, premise) for stage in CHECKPOINTS]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="replay all 64 pairs and compare with the saved report")
    verify = parser.parse_args().verify
    report = study()
    if verify:
        if report != json.loads(REPORT.read_text(encoding="utf-8")):
            raise SystemExit("At least one matched take or summary differs from the saved report.")
        print("Verified 64 matched pairs (128 performances).")
    else:
        save_calibration(REPORT, report)
        print(f"Saved 64 matched pairs (128 performances) to {REPORT}")
    for stage in report["panels"]:
        print(f"{stage['rehearsals']} rehearsals | " + json.dumps(stage["paired"], sort_keys=True))
