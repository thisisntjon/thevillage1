"""Compare what the same lender believes and does after one matched late return."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from random import Random
from statistics import fmean

from bicycle_loan import run_bicycle_branch, run_bicycle_experiment
from bicycle_replay import bicycle_case
from object_calibration import save_calibration
from village_cast import generate_cast


REPORT = Path(__file__).with_name("results") / "late-bicycle.json"
SEED_NAMESPACE = "Night Ledger / late bicycle / evaluation v1"
DAYS = (2, 3, 4, 5)


def summarize(branches):
    judgments = [b["assessment"] for b in branches]
    return {
        "lenders": len(branches),
        "accepted_explanation": sum(j["accepts"] for j in judgments),
        "lent_again": sum(b["decision"]["lend"] for b in branches),
        "accepted_but_kept": sum(b["assessment"]["accepts"] and not b["decision"]["lend"] for b in branches),
        "mean_credibility": round(fmean(j["credibility"] for j in judgments), 4),
        "mean_blame": round(fmean(j["blame"] for j in judgments), 4),
        "mean_updated_trust": round(fmean(j["trust_after"] for j in judgments), 4),
    }


def example(seed, day, case, arms):
    incident = case["appointment"]
    return {
        "seed": str(seed), "day": day, "lender": case["lender"]["name"], "borrower": case["borrower"]["name"],
        "promised_minute": incident["due_at"], "returned_minute": incident["returned_at"],
        "work_minutes_missed": next(e["missed_minutes"] for e in arms["reported"]["events"] if e["stage"] == "work"),
        "branches": {arm: {
            "accepted": branch["assessment"]["accepts"], "credibility": branch["assessment"]["credibility"],
            "blame": branch["assessment"]["blame"], "lend": branch["decision"]["lend"],
            "reason": branch["decision"]["reason"],
        } for arm, branch in arms.items()},
    }


def shared_incident(branch):
    # The sightline at the due time and the lender's own interpretation can vary.
    # Custody, timing, words at the return, work missed and tomorrow's request must match.
    return [(e["stage"], e["day"], e["minute"], e["object_id"], e["holder"], e.get("missed_minutes"),
             e["text"] if e["stage"] != "due" else None)
            for e in branch["events"] if e["stage"] != "decision"]


def study(villages=128):
    if villages < 1:
        raise ValueError("Evaluate at least one village")
    seeds = Random(SEED_NAMESPACE)
    by_arm = {"reported": [], "witnessed": []}
    choices = Counter(both_lend=0, both_keep=0, lend_only_if_witnessed=0, lend_only_if_reported=0)
    changed_choice = {(False, True): "lend_only_if_witnessed", (True, False): "lend_only_if_reported",
                      (True, True): "both_lend", (False, False): "both_keep"}
    comparisons = Counter(lower_blame_if_witnessed=0, same_blame=0, higher_blame_if_witnessed=0,
                          lower_blame_but_same_choice=0)
    privacy = Counter(tested=0, differing_events=0, differing_assessments=0, differing_decisions=0)
    visible_control = Counter(tested=0, different_credibility=0, different_lending_choice=0)
    unmatched = 0
    examples = {}
    for index in range(villages):
        seed = seeds.getrandbits(96)
        day = DAYS[index % len(DAYS)]
        case = bicycle_case(seed, day, None, roster=generate_cast(seed))
        replay = run_bicycle_experiment(**case)
        arms = replay["branches"]
        for arm, rows in by_arm.items():
            rows.append(arms[arm])

        # Keep the borrower’s words, scheduled times and both parties fixed.
        # Change the actual cause without letting this lender see the bridge.
        control = run_bicycle_branch(day, case["lender"], case["borrower"], case["appointment"], case["bicycle"],
                                     can_see_bridge=False, hidden_cause="missed_turn")
        told, saw = arms["reported"], arms["witnessed"]
        unmatched += shared_incident(saw) != shared_incident(told)
        privacy["tested"] += 1
        for field, metric in (("events", "differing_events"), ("assessment", "differing_assessments"),
                              ("decision", "differing_decisions")):
            privacy[metric] += control[field] != told[field]
        clear = run_bicycle_branch(day, case["lender"], case["borrower"], case["appointment"], case["bicycle"],
                                   can_see_bridge=True, hidden_cause="missed_turn")
        visible_control["tested"] += 1
        visible_control["different_credibility"] += clear["assessment"]["credibility"] != saw["assessment"]["credibility"]
        visible_control["different_lending_choice"] += clear["decision"]["lend"] != saw["decision"]["lend"]

        lends = told["decision"]["lend"], saw["decision"]["lend"]
        choices[changed_choice[lends]] += 1
        before, after = told["assessment"]["blame"], saw["assessment"]["blame"]
        if after < before:
            comparisons["lower_blame_if_witnessed"] += 1
            comparisons["lower_blame_but_same_choice"] += lends[0] == lends[1]
        elif before == after:
            comparisons["same_blame"] += 1
        else:
            comparisons["higher_blame_if_witnessed"] += 1
        if lends[0] != lends[1] and "changed_choice" not in examples:
            examples["changed_choice"] = example(seed, day, case, arms)
        if not any(lends) and saw["assessment"]["accepts"] and "accepted_but_kept" not in examples:
            examples["accepted_but_kept"] = example(seed, day, case, arms)

    return {
        "generated_villages": villages, "seed_namespace": SEED_NAMESPACE, "village_days": DAYS,
        "prize": 40, "invite": 1140, "observations_per_village": 1,
        "acceptance_rule": "The lender assigns the blocked-bridge explanation at least 0.5 credibility.",
        "branches": {arm: summarize(rows) for arm, rows in by_arm.items()},
        "paired_choices": dict(choices), "paired_blame": dict(comparisons),
        "different_incident_or_request": unmatched, "hidden_cause_control": dict(privacy),
        "visible_clear_bridge_control": dict(visible_control), "examples": examples,
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--villages", type=int, default=128)
    parser.add_argument("--out", type=Path, default=REPORT)
    args = parser.parse_args()
    if args.villages < 1:
        parser.error("Supply at least one village")
    report = study(args.villages)
    save_calibration(args.out, report)
    print(json.dumps(report, indent=2, ensure_ascii=False))
