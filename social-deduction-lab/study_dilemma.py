"""Run 100 personality arrangements from one four-villager mill checkpoint."""

from collections import Counter
from functools import cache
from itertools import combinations
import json
from pathlib import Path

from dilemma_arrangements import arrangements
from dilemma_rounds import run_arrangement
from mill_replay import mill_workers
from object_calibration import save_calibration
from personality import default_profiles
from villager_humor import humor_style


SEED, DAY = 27, 2
TRAITS = ("tact", "attention", "forgiveness", "humor")
OUTCOMES = ("both_clean", "split", "both_skip")
PAIR_OUTCOME = {"CC": "both_clean", "CS": "split", "SC": "split", "SS": "both_skip"}
REPORT = Path(__file__).with_name("results") / "dilemma-arrangements.json"


@cache
def experiment_inputs():
    workers = mill_workers(SEED, DAY, default_profiles(), object_influence=1.)
    base = {w["id"]: w["profile"] for w in workers if w["id"] < 4}
    return workers, arrangements(base)


def score(pairs):
    rounds = [dict.fromkeys(OUTCOMES, 0) for _ in pairs[0]["rounds"]]
    workers = [{"id": i, "coins": 0, "cleans": 0} for i in range(4)]
    moves = []
    for pair in pairs:
        history = []
        for tally, batch in zip(rounds, pair["rounds"], strict=True):
            moves_in_batch = ""
            for decision in batch["decisions"]:
                cleaned = decision["action"] == "clean"
                moves_in_batch += "C" if cleaned else "S"
                worker = workers[decision["id"]]
                worker["cleans"] += cleaned
                worker["coins"] += decision["payoff"]
            tally[PAIR_OUTCOME[moves_in_batch]] += 1
            history.append(moves_in_batch)
        moves.append(history)
    return {**{k: sum(r[k] for r in rounds) for k in OUTCOMES},
            "clean_choices": sum(w["cleans"] for w in workers), "coins": sum(w["coins"] for w in workers),
            "by_worker": workers, "by_round": rounds, "moves": moves}


def normalized_edits(profiles):
    if not isinstance(profiles, dict) or {str(k) for k in profiles} != {"0", "1", "2", "3"} or len(profiles) != 4:
        raise ValueError("Supply slider settings for all four villagers")
    return {int(key): values for key, values in profiles.items()}


def replay_dilemma(arrangement_id, profiles=None):
    workers, presets = experiment_inputs()
    if type(arrangement_id) is not int or not 1 <= arrangement_id <= len(presets):
        raise ValueError("Choose an arrangement number from 1 to 100")
    preset = presets[arrangement_id - 1]
    settings = preset["profiles"] if profiles is None else normalized_edits(profiles)
    game = run_arrangement(SEED, DAY, workers, settings)
    return {**game, **preset, "profiles": settings, "outcome": score(game["pairs"])}


def slider_contrasts(rows):
    individual = {t: {"comparisons": 0, "changed_histories": 0} for t in TRAITS}
    shared = {t: {"comparisons": 0, "changed_histories": 0} for t in TRAITS}
    for a, b in combinations(rows, 2):
        changes = [(i, t) for i in range(4) for t in TRAITS if a["profiles"][i][t] != b["profiles"][i][t]]
        if len(changes) == 1:
            record = individual[changes[0][1]]
        elif a["family"] == b["family"] == "Shared sliders" and len({t for _, t in changes}) == 1:
            record = shared[changes[0][1]]
        else:
            continue
        record["comparisons"] += 1
        record["changed_histories"] += a["history_group"] != b["history_group"]
    return individual, shared


@cache
def catalog():
    workers, presets = experiment_inputs()
    names = {w["id"]: w["name"] for w in workers}
    people = [{"id": i, "name": names[i], "humor_style": humor_style(i, names)} for i in range(4)]
    rows, histories, tallies = [], {}, set()
    patterns = Counter(all_mutual_clean=0, all_mutual_skip=0, same_person_cleaned_alone_all_four=0,
                       mutual_clean_to_mutual_skip=0, mutual_skip_then_mutual_clean=0)
    for preset in presets:
        pairs = run_arrangement(SEED, DAY, workers, preset["profiles"])["pairs"]
        result = score(pairs)
        key = tuple(tuple(pair) for pair in result["moves"])
        group = histories.setdefault(key, len(histories) + 1)
        tallies.add(tuple(result[k] for k in OUTCOMES))
        rows.append({**preset, "outcome": result, "history_group": group})
        for pair in key:
            patterns["all_mutual_clean"] += all(move == "CC" for move in pair)
            patterns["all_mutual_skip"] += all(move == "SS" for move in pair)
            patterns["same_person_cleaned_alone_all_four"] += len(set(pair)) == 1 and pair[0] in ("CS", "SC")
            patterns["mutual_clean_to_mutual_skip"] += pair[0] == "CC" and pair[-1] == "SS"
            patterns["mutual_skip_then_mutual_clean"] += any(move == "SS" and "CC" in pair[i+1:]
                                                              for i, move in enumerate(pair))
    totals = {k: sum(r["outcome"][k] for r in rows) for k in (*OUTCOMES, "coins", "clean_choices")}
    by_round = [{k: sum(r["outcome"]["by_round"][i][k] for r in rows) for k in OUTCOMES} for i in range(4)]
    individual, shared = slider_contrasts(rows)
    summary = {**totals, "pair_rounds": sum(totals[k] for k in OUTCOMES), "arrangement_count": len(rows),
               "distinct_histories": len(histories), "distinct_tallies": len(tallies), "by_round": by_round,
               "pair_patterns": dict(patterns), "trait_contrasts": individual, "shared_trait_contrasts": shared}
    return {"seed": str(SEED), "day": DAY, "people": people, "traits": list(TRAITS),
            "pair_order": [list(pair) for pair in combinations(range(4), 2)], "summary": summary, "arrangements": rows}


if __name__ == "__main__":
    data = catalog()
    save_calibration(REPORT, data)
    print(json.dumps(data["summary"], indent=2))
