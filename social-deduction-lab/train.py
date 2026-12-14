"""Fit role-aware decision weights through eight-seat population self-play."""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from statistics import mean, stdev

from game import play
from policy import baseline, decide, parameter_names


FACTIONS = ("town", "mafia")


def opponent(faction):
    return "mafia" if faction == "town" else "town"


def winner(seed, town, mafia):
    policies = {"town": town, "mafia": mafia}

    def seat_action(observation, rng):
        return decide(observation, rng, policies[observation["faction"]])

    return play(seed, seat_action)["winner"]


def payoff(faction, result):
    return 0.5 if result == "draw" else float(result == faction)


def fixture_score(faction, candidate, fixtures):
    if faction == "town":
        return mean(payoff(faction, winner(seed, candidate, rival)) for seed, rival in fixtures)
    return mean(payoff(faction, winner(seed, rival, candidate)) for seed, rival in fixtures)


def fixtures(first_seed, count, archive, variants, rng):
    """Use identical seeds and opponents to compare candidates in a batch."""
    opponents = []
    for index in range(count):
        group = index % 5
        if group < 2:
            rival = archive[0]
        elif group < 4:
            rival = rng.choice(variants)
        else:
            rival = rng.choice(archive)
        opponents.append(rival)
    rng.shuffle(opponents)
    return [(first_seed + index, rival) for index, rival in enumerate(opponents)]


def mutate(weights, sigma, rng):
    return tuple(max(-2.0, min(2.0, weight + rng.gauss(0.0, sigma))) for weight in weights)


def vary_one(weights, sigma, rng):
    index = rng.randrange(len(weights))
    varied = list(weights)
    varied[index] = max(-2.0, min(2.0, varied[index] + rng.gauss(0.0, sigma)))
    return tuple(varied)


def train(seed, generations, population, batch, validation_games):
    rng = random.Random(seed)
    initial = {faction: tuple(baseline(faction)) for faction in FACTIONS}
    archive = {faction: [weights] for faction, weights in initial.items()}
    variants = {faction: [mutate(weights, 0.85, rng) for _ in range(12)]
                for faction, weights in initial.items()}
    seed_base = seed * 1_000_000 + 2_000_000_000
    log = []
    for generation in range(generations):
        choices = {}
        for faction in FACTIONS:
            rival = opponent(faction)
            mine = archive[faction]
            matches = fixtures(seed_base + generation * batch, batch, archive[rival], variants[rival], rng)
            sigma = max(0.28, 0.75 * 0.88 ** generation)
            candidates = [mine[-1], mine[0]]
            for index in range(population - 2):
                parent = rng.choice(mine) if index % 4 == 3 else mine[-1]
                candidate = vary_one(parent, 1.65 * sigma, rng) if index % 2 else mutate(parent, sigma, rng)
                candidates.append(candidate)
            cached_scores = {candidate: fixture_score(faction, candidate, matches)
                             for candidate in dict.fromkeys(candidates)}
            scores = [cached_scores[candidate] for candidate in candidates]
            champion = max(range(len(scores)), key=scores.__getitem__)
            choices[faction] = candidates[champion]
            log.append({"generation": generation + 1, "faction": faction,
                        "previous_score": scores[0], "start_score": scores[1],
                        "selected_score": scores[champion], "weights": candidates[champion]})
            print(f"Generation {generation + 1:2}  {faction:5}  "
                  f"start {scores[1]:6.1%}  selected {scores[champion]:6.1%}", flush=True)
        for faction, weights in choices.items():
            archive[faction].append(weights)

    selected, validation = {}, {}
    for faction in FACTIONS:
        rival = opponent(faction)
        unseen_variants = [mutate(initial[rival], 0.85, rng) for _ in range(12)]
        matches = fixtures(seed_base + 500_000, validation_games, archive[rival], unseen_variants, rng)
        candidates = list(dict.fromkeys(archive[faction]))
        scores = [fixture_score(faction, candidate, matches) for candidate in candidates]
        champion = max(range(len(scores)), key=scores.__getitem__)
        selected[faction] = candidates[champion]
        validation[faction] = {"start_score": scores[0], "selected_score": scores[champion],
                               "candidates": len(candidates)}
    return initial, selected, log, validation


def outcome_counts(outcomes):
    return {result: outcomes.count(result) for result in (*FACTIONS, "draw")}


def paired_gain(faction, start_outcomes, learned_outcomes):
    if len(start_outcomes) != len(learned_outcomes):
        raise ValueError("Paired evaluation requires the same number of games")
    changes = [payoff(faction, learned) - payoff(faction, start)
               for start, learned in zip(start_outcomes, learned_outcomes)]
    gain = mean(changes)
    margin = 1.96 * stdev(changes) / math.sqrt(len(changes))
    return {"start_score": mean(payoff(faction, result) for result in start_outcomes),
            "learned_score": mean(payoff(faction, result) for result in learned_outcomes),
            "gain": gain, "approx_95_interval": [max(-1.0, gain - margin), min(1.0, gain + margin)],
            "better_games": sum(change > 0 for change in changes),
            "worse_games": sum(change < 0 for change in changes)}


def evaluate(initial, weights, evaluation_seed, games):
    first_seed = 100_000_000_000 + evaluation_seed * 1_000_000
    seeds = range(first_seed, first_seed + games)
    outcomes = {
        "start_vs_start": [winner(s, initial["town"], initial["mafia"]) for s in seeds],
        "learned_town_vs_start": [winner(s, weights["town"], initial["mafia"]) for s in seeds],
        "start_vs_learned_mafia": [winner(s, initial["town"], weights["mafia"]) for s in seeds],
        "learned_vs_learned": [winner(s, weights["town"], weights["mafia"]) for s in seeds],
    }
    gains = {"town": paired_gain("town", outcomes["start_vs_start"], outcomes["learned_town_vs_start"]),
             "mafia": paired_gain("mafia", outcomes["start_vs_start"], outcomes["start_vs_learned_mafia"])}

    # These opponents and deals are generated independently of training and validation.
    rng = random.Random(evaluation_seed + 900_000_001)
    variant_gains = {}
    for faction in FACTIONS:
        rivals = [mutate(initial[opponent(faction)], 0.85, rng) for _ in range(12)]
        start_results, learned_results = [], []
        for index in range(games):
            s = first_seed + 500_000 + index
            rival = rivals[index % len(rivals)]
            if faction == "town":
                start_results.append(winner(s, initial[faction], rival))
                learned_results.append(winner(s, weights[faction], rival))
            else:
                start_results.append(winner(s, rival, initial[faction]))
                learned_results.append(winner(s, rival, weights[faction]))
        variant_gains[faction] = paired_gain(faction, start_results, learned_results)

    return {"games_per_matchup": games, "first_test_seed": first_seed,
            "matchups": {name: outcome_counts(results) for name, results in outcomes.items()},
            "versus_start": gains, "versus_unseen_variants": variant_gains}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=123, help="Training and validation seed")
    parser.add_argument("--evaluation-seed", type=int, default=351, help="Independent test seed")
    parser.add_argument("--generations", type=int, default=7)
    parser.add_argument("--population", type=int, default=14)
    parser.add_argument("--batch", type=int, default=120, help="Common games per candidate")
    parser.add_argument("--validation-games", type=int, default=500)
    parser.add_argument("--test-games", type=int, default=1200, help="Paired games per test comparison")
    parser.add_argument("--out", type=Path, default=Path("results/self-play.json"))
    args = parser.parse_args()
    if min(args.seed, args.evaluation_seed) < 0 or args.generations < 1 or args.population < 3:
        parser.error("Seeds must be nonnegative, with at least one generation and three candidates")
    if min(args.batch, args.validation_games, args.test_games) < 2:
        parser.error("Use at least two games in every batch, validation and test")
    if max(args.generations * args.batch, args.validation_games, args.test_games) >= 500_000:
        parser.error("Each seed range supports fewer than 500,000 games")

    initial, selected, training, validation = train(args.seed, args.generations, args.population,
                                                    args.batch, args.validation_games)
    test = evaluate(initial, selected, args.evaluation_seed, args.test_games)
    for label in ("versus_start", "versus_unseen_variants"):
        for faction, result in test[label].items():
            low, high = result["approx_95_interval"]
            print(f"{label:24} {faction:5}  {result['start_score']:6.1%} -> "
                  f"{result['learned_score']:6.1%}  ({result['gain']:+.1%}; "
                  f"approx. 95% interval {low:+.1%} to {high:+.1%})")
    configuration = vars(args).copy()
    configuration.pop("out")
    checkpoint = {"configuration": configuration, "weights": selected, "start_weights": initial,
                  "parameter_names": {faction: parameter_names(faction) for faction in FACTIONS},
                  "training": training, "validation": validation, "test": test}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(checkpoint, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
