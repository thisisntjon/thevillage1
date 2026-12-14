"""Measure matched opening choices, then describe what workers do on actual rematches."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from random import Random

from mill_replay import MILL_CALL, mill_workers
from mill_shift import run_mill_experiment
from object_calibration import save_calibration
from village_cast import generate_cast


REPORT = Path(__file__).with_name("results") / "mill-shift.json"


def study(villages=64):
    seeds = Random("Night Ledger / mill shift / evaluation v1")
    opening = Counter(decisions=0, clean_final=0, clean_repeat=0, skip_to_clean=0, clean_to_skip=0,
                      both_clean_final=0, both_clean_repeat=0, pairs=0)
    rematches = Counter(rounds=0, after_unreciprocated_clean=0, switched_to_skip=0,
                        after_mutual_skip=0, resumed_mutual_cleanup=0)
    humor = Counter(opening_choices=0, different_opening_choices=0, later_choices=0,
                    different_later_choices=0, clean_only_with_quips=0, skip_only_with_quips=0)
    examples = []
    quip_examples = {}
    for index in range(villages):
        seed = seeds.getrandbits(96)
        day = 2 + index % 4
        workers = mill_workers(seed, day, None, roster=generate_cast(seed))
        replay = run_mill_experiment(seed, day, workers, start_minute=MILL_CALL)
        quiet = run_mill_experiment(seed, day, workers, start_minute=MILL_CALL, emit_quips=False)
        for station, (pair, quiet_pair) in enumerate(zip(replay["pairs"], quiet["pairs"], strict=True)):
            single = pair["final"]["rounds"][0]["decisions"]
            rounds = pair["repeat"]["rounds"]
            repeated = rounds[0]["decisions"]
            opening["pairs"] += 1
            opening["both_clean_final"] += all(d["action"] == "clean" for d in single)
            opening["both_clean_repeat"] += all(d["action"] == "clean" for d in repeated)
            same_history = True
            for batch, (spoken, silent) in enumerate(zip(rounds, quiet_pair["repeat"]["rounds"], strict=True)):
                period = "opening" if batch == 0 else "later"
                same_actions = True
                for speaker, control in zip(spoken["decisions"], silent["decisions"], strict=True):
                    if speaker["id"] != control["id"]:
                        raise ValueError("A remark must not change the pairing")
                    humor[f"{period}_choices"] += 1
                    if speaker["action"] != control["action"]:
                        same_actions = False
                        humor[f"different_{period}_choices"] += 1
                        humor[f"{speaker['action']}_only_with_quips"] += 1
                        heard = speaker["previous_quip"]
                        if same_history and heard and heard["response"] not in quip_examples:
                            quip_examples[heard["response"]] = {
                                "seed": str(seed), "day": day, "pair_index": station, "batch": batch + 1,
                                "heard_from": heard["speaker_name"], "line": heard["text"],
                                "listener": speaker["name"], "reaction": heard["reason"],
                                "with_quip": speaker["action"], "without_quip": control["action"],
                            }
                same_history = same_history and same_actions
            for first, second in zip(single, repeated, strict=True):
                if (first["id"], first["wallet_before"]) != (second["id"], second["wallet_before"]):
                    raise ValueError("Paired openings must start from the same worker and wallet")
                left, right = first["action"], second["action"]
                opening["decisions"] += 1
                opening["clean_final"] += left == "clean"
                opening["clean_repeat"] += right == "clean"
                if left != right:
                    opening[f"{left}_to_{right}"] += 1
                    if len(examples) < 2:
                        examples.append({"seed": str(seed), "day": day, "name": first["name"],
                                         "partner": next(d["name"] for d in single if d["id"] != first["id"]),
                                         "final": left, "repeat": right, "final_pay": first["payoff"],
                                         "repeat_pay": second["payoff"], "final_reason": first["reason"],
                                         "repeat_reason": second["reason"]})
            for before, after in zip(rounds, rounds[1:]):
                rematches["rounds"] += 1
                prior = before["decisions"]
                following = {d["id"]: d["action"] for d in after["decisions"]}
                if all(d["action"] == "skip" for d in prior):
                    rematches["after_mutual_skip"] += 1
                    rematches["resumed_mutual_cleanup"] += all(a == "clean" for a in following.values())
                for worker, peer in ((prior[0], prior[1]), (prior[1], prior[0])):
                    if worker["action"] == "clean" and peer["action"] == "skip":
                        rematches["after_unreciprocated_clean"] += 1
                        rematches["switched_to_skip"] += following[worker["id"]] == "skip"
    return {"generated_villages": villages, "village_days": [2, 3, 4, 5], "prize": 40, "invite": 1140,
            "opening": dict(opening), "observed_rematches": dict(rematches),
            "with_vs_without_quips_on_repeat_arm": dict(humor), "examples": examples,
            "first_choice_divergences_after_a_quip": quip_examples}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--villages", type=int, default=64)
    parser.add_argument("--out", type=Path, default=REPORT)
    args = parser.parse_args()
    if args.villages < 1:
        parser.error("Supply at least one village")
    report = study(args.villages)
    save_calibration(args.out, report)
    print(json.dumps(report, indent=2))
