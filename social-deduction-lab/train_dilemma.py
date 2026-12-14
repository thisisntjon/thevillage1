"""Train four private mill policies and freeze them for a matched transfer test."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from dilemma_arrangements import ACTIVE_TRAITS, NAMES
from dilemma_policy import DilemmaPolicy
from dilemma_rounds import run_arrangement
from object_calibration import save_calibration
from study_dilemma import DAY, OUTCOMES, SEED, experiment_inputs, score


RESULTS = Path(__file__).with_name("results")
REPORT = RESULTS / "dilemma-training.json"
CHECKPOINT = RESULTS / "dilemma-trained-policies.json"
EPOCHS = 20
PER_FAMILY = 25
FAMILIES = ("Independent sliders", "Shared settings", "Two pairs", "Near original")
TRAIN_STREAM = "Night Ledger / dilemma training / v1"
HOLDOUT_STREAM = "Night Ledger / dilemma held-out / v1"
BOOTSTRAP_DRAWS = 2000


def digest(value):
    wire = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return sha256(wire).hexdigest()


def profile_key(profile):
    return tuple(profile[t] for t in ACTIVE_TRAITS)


def matrix_key(profiles):
    return tuple(profile_key(profiles[i]) for i in range(4))


def heldout_cases(presets, per_family=PER_FAMILY):
    """Build the test manifest without playing a game or inspecting any reward."""
    rng = Random(HOLDOUT_STREAM)
    original = presets[0]["profiles"]
    known = {matrix_key(row["profiles"]) for row in presets}
    seen_people = {profile for matrix in known for profile in matrix}
    cases = []

    def novel_profile(near=None):
        while True:
            candidate = {}
            for trait in ACTIVE_TRAITS:
                low, high = (56, 68) if trait == "humor" else (0, 100)
                if near is not None:
                    spread = 3 if trait == "humor" else 18
                    low, high = max(low, near[trait] - spread), min(high, near[trait] + spread)
                candidate[trait] = rng.randint(low, high)
            if profile_key(candidate) not in seen_people:
                return candidate

    for family in FAMILIES:
        accepted = 0
        while accepted < per_family:
            if family == "Shared settings":
                uniform = novel_profile()
                profiles = {i: dict(uniform) for i in range(4)}
            elif family == "Two pairs":
                seats = list(range(4))
                rng.shuffle(seats)
                first, second = novel_profile(), novel_profile()
                if first == second:
                    continue
                profiles = {seat: dict(first if seat in seats[:2] else second) for seat in range(4)}
            else:
                profiles = {i: novel_profile(original[i] if family == "Near original" else None) for i in range(4)}
            key = matrix_key(profiles)
            if key in known:
                continue
            known.add(key)
            accepted += 1
            # Distinct from the nonnegative training stream, exact in JavaScript.
            cases.append({"id": len(cases) + 1, "family": family, "profiles": profiles,
                          "play_seed": -1 - rng.getrandbits(51)})
    return cases


def train(workers, presets, epochs=EPOCHS):
    policies = {i: DilemmaPolicy(i) for i in range(4)}
    rng = Random(TRAIN_STREAM)
    baseline_only = 0
    learner_counts = Counter()
    for epoch in range(epochs):
        order = list(presets)
        rng.shuffle(order)
        for row in order:
            # Every five passes through this preset, each resident has one
            # solo pass against unchanged neighbors and one mutual-learning pass.
            roster = (epoch + row["id"] - 1) % 5
            active = policies if roster == 4 else {roster: policies[roster]}
            for identity in active:
                learner_counts[identity] += 3
            if len(active) == 1:
                baseline_only += 3
            episode_seed = rng.getrandbits(51)
            run_arrangement(episode_seed, DAY, workers, row["profiles"], policies=active,
                            training=True, episode_seed=episode_seed)
    played = 6 * len(presets) * epochs
    info = {"arrangements": len(presets), "epochs": epochs, "played_pair_games": played,
            "learning_pair_games": played - baseline_only, "joint_learning_pair_games": played - 2 * baseline_only,
            "baseline_only_pair_games": baseline_only,
            "per_villager": [{"id": i, "episodes": learner_counts[i], "decisions": 4 * learner_counts[i]}
                             for i in range(4)],
            "objective": "Maximize the villager's own coins over each four-round pairing.",
            "schedule": "For each preset, one all-learning pass and four single-learner passes per five epochs.",
            "training_stream": TRAIN_STREAM}
    return policies, info


def model_snapshot(policies):
    return [policies[i].snapshot() for i in range(4)]


def compact_outcome(run):
    result = score(run["pairs"])
    return {key: result[key] for key in ("coins", *OUTCOMES, "by_worker", "by_round")}


def play_case(workers, case, policies):
    profiles = {int(i): p for i, p in case["profiles"].items()}
    return run_arrangement(case["play_seed"], DAY, workers, profiles, policies=policies,
                           training=False, episode_seed=case["play_seed"])


def paired_stats(rows, deltas, divisor):
    """Stratified paired bootstrap; each draw retains an entire slider arrangement."""
    rng = Random("Night Ledger / dilemma arrangement bootstrap / v1")
    strata = [[delta for row, delta in zip(rows, deltas, strict=True) if row["family"] == family]
              for family in FAMILIES]
    denom = divisor * len(rows)
    draws = sorted(sum(sum(rng.choices(group, k=len(group))) for group in strata) / denom
                   for _ in range(BOOTSTRAP_DRAWS))
    return {"delta_per_game": sum(deltas) / denom,
            "ci95": [draws[int(.025 * BOOTSTRAP_DRAWS)], draws[int(.975 * BOOTSTRAP_DRAWS) - 1]],
            "improved": sum(d > 0 for d in deltas), "tied": deltas.count(0), "worse": sum(d < 0 for d in deltas)}


def group_totals(rows, arm):
    by_round = [{key: sum(r[arm]["by_round"][n][key] for r in rows) for key in OUTCOMES}
                for n in range(4)]
    return {"games": 6 * len(rows), "pair_rounds": 24 * len(rows), "by_round": by_round,
            **{key: sum(r[arm][key] for r in rows) for key in ("coins", *OUTCOMES)}}


def evaluate(workers, cases, policies):
    frozen = digest(model_snapshot(policies))
    rows = []
    for case in cases:
        untrained = compact_outcome(play_case(workers, case, {}))
        trained = compact_outcome(play_case(workers, case, policies))
        individual_coins = []
        for i in range(4):
            individual = compact_outcome(play_case(workers, case, {i: policies[i]}))
            individual_coins.append(individual["by_worker"][i]["coins"])
        rows.append({**case, "untrained": untrained, "trained": trained, "individual_coins": individual_coins})
    if frozen != digest(model_snapshot(policies)):
        raise RuntimeError("Evaluation modified a trained policy")
    individual = []
    for i, name in enumerate(NAMES):
        base = [r["untrained"]["by_worker"][i]["coins"] for r in rows]
        gains = [r["individual_coins"][i] - before for r, before in zip(rows, base, strict=True)]
        individual.append({"id": i, "name": name, "games": 3 * len(rows), "untrained_coins": sum(base),
                           "trained_coins": sum(base) + sum(gains), **paired_stats(rows, gains, 3)})
    group_gains = [r["trained"]["coins"] - r["untrained"]["coins"] for r in rows]
    differences = paired_stats(rows, group_gains, 6)
    differences["delta_coins_per_game"] = differences.pop("delta_per_game")
    group = {arm: group_totals(rows, arm) for arm in ("untrained", "trained")}
    return rows, {"individual": individual, "group": group | differences}


def study(epochs=EPOCHS, per_family=PER_FAMILY):
    workers, presets = experiment_inputs()
    cases = heldout_cases(presets, per_family)
    train_keys = {matrix_key(p["profiles"]) for p in presets}
    test_keys = {matrix_key(p["profiles"]) for p in cases}
    train_people = {profile for matrix in train_keys for profile in matrix}
    test_people = {profile for matrix in test_keys for profile in matrix}
    split = {"heldout_arrangements": len(cases), "strata": dict(Counter(c["family"] for c in cases)),
             "train_digest": digest(presets), "holdout_digest": digest(cases),
             "overlapping_matrices": len(train_keys & test_keys),
             "overlapping_individual_profiles": len(train_people & test_people),
             "holdout_stream": HOLDOUT_STREAM}
    if split["overlapping_matrices"] or split["overlapping_individual_profiles"]:
        raise ValueError("Training and held-out settings overlap")
    policies, info = train(workers, presets, epochs)
    checkpoint = {"version": 1, "training": info, "train_digest": split["train_digest"],
                  "policies": model_snapshot(policies)}
    rows, summary = evaluate(workers, cases, policies)
    return checkpoint, {"version": 1, "village_seed": SEED, "village_day": DAY,
                        "checkpoint_digest": digest(checkpoint), "split": split, "training": info,
                        "summary": summary, "cases": rows}


def read_bundle():
    report = json.loads(REPORT.read_bytes())
    checkpoint = json.loads(CHECKPOINT.read_bytes())
    if report["checkpoint_digest"] != digest(checkpoint):
        raise ValueError("The dilemma study and checkpoint were produced by different training runs")
    return report, checkpoint


def read_study():
    return read_bundle()[0]


def training_replay(case_id, trained="all"):
    report, checkpoint = read_bundle()
    if type(case_id) is not int or not 1 <= case_id <= len(report["cases"]):
        raise ValueError("Select a held-out arrangement in this study")
    if trained != "all" and (type(trained) is not int or not 0 <= trained < 4):
        raise ValueError("Select all villagers or one of the four seats")
    case = report["cases"][case_id - 1]
    workers, _ = experiment_inputs()
    chosen = range(4) if trained == "all" else [trained]
    policies = {i: DilemmaPolicy.from_snapshot(checkpoint["policies"][i]) for i in chosen}
    return {"case": case_id, "family": case["family"], "profiles": case["profiles"],
            "untrained": play_case(workers, case, {}), "trained": play_case(workers, case, policies)}


if __name__ == "__main__":
    checkpoint, report = study()
    save_calibration(CHECKPOINT, checkpoint)
    save_calibration(REPORT, report)
    print(json.dumps({"training": report["training"], "summary": report["summary"]}, indent=2))
