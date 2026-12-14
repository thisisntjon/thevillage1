"""Serve the saved training study and replay held-out cases with frozen policies."""

from dilemma_arrangements import NAMES
from study_dilemma import TRAITS
from train_dilemma import read_study, training_replay


def training_overview():
    report = read_study()
    training, summary = report["training"], report["summary"]
    individuals = []
    for row in summary["individual"]:
        individuals.append({"id": row["id"], "baseline": row["untrained_coins"] / row["games"],
                            "trained": row["trained_coins"] / row["games"], "delta": row["delta_per_game"],
                            "ci95": row["ci95"], "better": row["improved"], "tied": row["tied"], "worse": row["worse"]})
    group = summary["group"]
    return {
        "people": [{"id": i, "name": name} for i, name in enumerate(NAMES)], "traits": list(TRAITS),
        "training": {"arrangements": training["arrangements"], "games": training["learning_pair_games"],
                     "per_villager": training["per_villager"], "objective": "Own coins"},
        "heldout_count": len(report["cases"]),
        "cases": [{"id": row["id"], "name": row["family"], "profiles": row["profiles"]} for row in report["cases"]],
        "individuals": individuals,
        "group": {"untrained": group["untrained"], "trained": group["trained"],
                  "pair_rounds": group["untrained"]["pair_rounds"]},
    }


def view_training_case(case_id, focal):
    if type(case_id) is not int or case_id < 1:
        raise ValueError("Choose a numbered held-out arrangement")
    if focal is not None and (type(focal) is not int or focal not in range(4)):
        raise ValueError("Choose one of the four villagers or compare the whole group")
    replay = training_replay(case_id, trained="all" if focal is None else focal)
    return {**replay, "focal": focal}
