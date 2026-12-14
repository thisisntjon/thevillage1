"""Calibrate the size of a gift's social effect on matched, autonomous villages."""

import argparse
from collections import Counter, defaultdict
import json
from math import ceil
from pathlib import Path
from random import Random
from statistics import median

from object_calibration import SETTING, save_calibration
from object_world import COMPOSURE_LIMIT
from personality import default_profiles
from village import simulate


RESULTS = Path(__file__).resolve().parent / "results"
GAINS = (0., .5, 1., 1.5, 2.)
TARGET = 3.0
OFFERS = ((12, 1080), (40, 1140))


def cases(group, count):
    seeds = Random("Night Ledger objects v1/" + group)
    return [(seeds.getrandbits(96), *OFFERS[i % len(OFFERS)]) for i in range(count)]


def audit_objects(objects):
    """Check custody and use independently from the public movements."""
    trails = defaultdict(list)
    issues = []
    diners = defaultdict(set)
    previous = -1
    for event in objects["interactions"]:
        if event["minute"] < previous:
            issues.append("public movements are out of order")
        previous = event["minute"]
        trails[event["object_id"]].append(event)
        if event["action"] == "serve":
            diners[event["day"], event["place"]].add(event["actor"])
    if set(trails) != set(objects["items"]):
        issues.append("registry and public movements disagree")
    gift_ids = Counter()
    for oid, item in objects["items"].items():
        if item["kind"] == "bicycle":
            trips = trails[oid]
            if (not trips or trips[0]["action"] != "purchase"
                    or any(e["action"] != "use" for e in trips[1:])
                    or any(e["actor"] != item["origin"] or e["holder"] != item["holder"] for e in trips)
                    or item["state"] != "owned" or item["holder"] != item["origin"]
                    or any(e["riding_minutes"] >= e["walking_minutes"] for e in trips[1:] if e["action"] == "use")):
                issues.append(f"{oid}: invalid ownership or ride")
            continue
        if item["kind"] != "roll":
            issues.append(f"{oid}: no custody check for {item['kind']}")
            continue
        owner, phase, minute = None, "unserved", -1
        for e in trails[oid]:
            action, actor = e["action"], e["actor"]
            if e["minute"] < minute:
                issues.append(f"{oid}: village clock went backwards")
            minute = e["minute"]
            if action == "serve" and phase == "unserved" and actor == item["origin"]:
                phase, owner = "served", actor
            elif action in ("share", "keep") and phase == "served" and actor == owner:
                phase = "given" if action == "share" else "kept"
                if action == "share":
                    owner = e["recipient"]
                    if owner == actor or owner not in diners[e["day"], e["place"]]:
                        issues.append(f"{oid}: invalid diner receiving gift")
                    gift_ids[(oid, actor, owner, minute)] += 1
            elif action in ("consume", "leave", "drop") and owner is not None and actor == owner:
                phase, owner = {"consume": "consumed", "leave": "left", "drop": "dropped"}[action], None
            else:
                issues.append(f"{oid}: unexpected {action} while {phase}")
            if (phase, owner) != (e["state"], e["holder"]):
                issues.append(f"{oid}: recorded state or holder disagrees after {action}")
        if (phase, owner) != (item["state"], item["holder"]):
            issues.append(f"{oid}: terminal inventory disagrees")
    impacts = Counter((i["object_id"], i["actor"], i["recipient"], i["minute"]) for i in objects["impacts"])
    if gift_ids != impacts:
        issues.append("gift and impact receipts disagree")
    return issues


def observe(case, days, gain, policies):
    seed, prize, invite = case
    profiles = default_profiles()
    run = simulate(seed, days, prize=prize, invite=invite, policies=policies, fear=True,
                   personalities=profiles, debate_mode="interactive", object_influence=gain)
    objects = run["objects"]
    issues = audit_objects(objects)
    impacts = objects["impacts"]
    for e in impacts:
        if not (0 <= e["trust_before"] <= e["trust_after"] <= 1
                and 0 <= e["composure_before"] <= e["composure_after"] <= 100
                and e["composure_after"] <= e["base_composure"] + COMPOSURE_LIMIT + 1e-9):
            issues.append(f'{e["object_id"]}: response outside its bounds')
    if any(p["personality"] != profiles[p["id"]] for p in run["final"]):
        issues.append("authored sliders drifted")
    public = objects["interactions"]
    meals = {(e["day"], e["actor"]): (e["action"], e["recipient"])
             for e in public if e["kind"] == "roll" and e["action"] in ("keep", "share")}
    intent = {e["object_id"]: e for e in objects["actor_intentions"] if "hunger_at_choice" in e}
    appetite = Counter()
    for e in public:
        if e["action"] in ("keep", "share"):
            band = "high_hunger" if intent[e["object_id"]]["hunger_at_choice"] >= 66 else "lower_hunger"
            appetite[f"{band}_{e['action']}"] += 1
    return {"seed": str(seed), "issues": issues, "meals": meals,
            "appetite": appetite,
            "rolls": sum(item["kind"] == "roll" for item in objects["items"].values()),
            "bicycle_departures": sum(e["kind"] == "bicycle" and e["action"] == "use" for e in public),
            "composure": [e["composure_delta"] for e in impacts],
            "trust": [e["trust_delta"] for e in impacts],
            "close_to_trust_ceiling": sum(e["trust_after"] >= .95 for e in impacts),
            "recipients": Counter(e["recipient"] for e in impacts),
            "outcomes": [e["game"]["winner"] if e["started"] else "no_game" for e in run["evenings"]],
            "attendance": [e["accepted"] for e in run["evenings"]]}


def summarize(runs):
    steps = sorted(n for r in runs for n in r["composure"])
    trust = [n for r in runs for n in r["trust"]]
    receipts = sum((r["recipients"] for r in runs), Counter())
    appetite = sum((r["appetite"] for r in runs), Counter())
    rolls = sum(r["rolls"] for r in runs)
    flags = []
    if rolls and len(steps) / rolls >= .9:
        flags.append("Over 9 in 10 portions were shared. Inspect the appetite groups and zero-response control.")
    at_ceiling = sum(r["close_to_trust_ceiling"] for r in runs)
    if steps and at_ceiling / len(steps) >= .1:
        flags.append("At least 1 in 10 gifts ended with practical trust at 0.95 or above.")
    issues = [(r["seed"], issue) for r in runs for issue in r["issues"]]
    return {"villages": len(runs), "evenings": sum(len(r["outcomes"]) for r in runs),
            "rolls": rolls, "gifts": len(steps),
            "choices_by_hunger_threshold_66": dict(appetite), "behavior_flags": flags,
            "bicycle_departures": sum(r["bicycle_departures"] for r in runs),
            "gifts_received_by_seat": [receipts[i] for i in range(8)],
            "median_composure_step": round(median(steps), 4) if steps else None,
            "p95_composure_step": round(steps[ceil(.95 * len(steps)) - 1], 4) if steps else None,
            "median_trust_step": round(median(trust), 5) if trust else None,
            "gift_receipts_at_trust_0.95_or_above": at_ceiling,
            "outcomes": dict(Counter(outcome for r in runs for outcome in r["outcomes"])),
            "violations": len(issues), "first_violations": issues[:5]}


def passes(summary):
    return (summary["violations"] == 0 and summary["gifts"] > 0
            and 1.5 <= summary["median_composure_step"] <= 4.5 and summary["p95_composure_step"] <= 6)


def paired(control, candidate):
    changed_meals = changed_outcomes = changed_attendance = different_visits = total = 0
    for left, right in zip(control, candidate, strict=True):
        if left["seed"] != right["seed"]:
            raise ValueError("Mismatched village seeds")
        both = left["meals"].keys() & right["meals"].keys()
        total += len(both)
        changed_meals += sum(left["meals"][seat] != right["meals"][seat] for seat in both)
        different_visits += len(left["meals"].keys() ^ right["meals"].keys())
        changed_outcomes += sum(a != b for a, b in zip(left["outcomes"], right["outcomes"], strict=True))
        changed_attendance += sum(a != b for a, b in zip(left["attendance"], right["attendance"], strict=True))
    return {"matching_breakfast_seats": total, "different_roll_choices_at_those_seats": changed_meals,
            "breakfast_seats_present_in_only_one_path": different_visits,
            "evenings_with_different_invitation_answers": changed_attendance,
            "evenings_with_different_outcome_including_no_game": changed_outcomes}


def study(train_count=24, test_count=24, days=6, long_count=4, long_days=28):
    for n in (train_count, test_count, days, long_count, long_days):
        if type(n) is not int or n < 1:
            raise ValueError("Every cohort size and duration must be a positive integer")
    policies = json.loads((RESULTS / "fear-policies.json").read_bytes())["weights"]
    train = cases("calibration", train_count)
    grid = {gain: summarize([observe(c, days, gain, policies) for c in train]) for gain in GAINS}
    candidates = [g for g in grid if passes(grid[g])]
    report = {"version": 1, "target_median_composure_step": TARGET,
              "selection_rule": "Pass custody and response bounds. Require a median gift step of 1.5–4.5 and p95 at most 6. Choose the median nearest 3, breaking ties toward smaller gain.",
              "control": "Zero numerical gift response. The physical food, voluntary choices and memories remain active.",
              "offers": [{"prize": p, "invitation_minute": t} for p, t in OFFERS],
              "days_per_history": days, "long_history_days": long_days, "training": grid,
              "selected_gain": None, "passed": False}
    if not candidates or any(info["violations"] for info in grid.values()):
        return report
    chosen = min(candidates, key=lambda g: (abs(grid[g]["median_composure_step"] - TARGET), g))
    report["selected_gain"] = chosen
    for group, count, length in (("holdout", test_count, days), ("long_holdout", long_count, long_days)):
        unseen = cases(group, count)
        control = [observe(c, length, 0., policies) for c in unseen]
        treatment = [observe(c, length, chosen, policies) for c in unseen]
        report[group] = {"control": summarize(control), "selected": summarize(treatment),
                         "matched_changes": paired(control, treatment)}
    report["passed"] = all(
        passes(report[g]["selected"]) and report[g]["control"]["violations"] == 0
        and report[g]["control"]["p95_composure_step"] == 0
        and report[g]["control"]["median_trust_step"] == 0 for g in ("holdout", "long_holdout"))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=int, default=24)
    parser.add_argument("--holdout", type=int, default=24)
    parser.add_argument("--days", type=int, default=6)
    parser.add_argument("--long-count", type=int, default=4)
    parser.add_argument("--long-days", type=int, default=28)
    parser.add_argument("--out", type=Path, default=RESULTS / "object-balance.json")
    parser.add_argument("--apply", action="store_true", help="Use the validated strength for new villages")
    args = parser.parse_args()
    report = study(args.train, args.holdout, args.days, args.long_count, args.long_days)
    save_calibration(args.out, report)
    if not report["passed"]:
        raise SystemExit(f"Calibration did not pass. Inspect {args.out}")
    if args.apply:
        save_calibration(SETTING, {"version": 1, "gain": report["selected_gain"]})
    print(f"Validated gift response {report['selected_gain']}. Report at {args.out}.")


if __name__ == "__main__":
    main()
