"""Evaluate eight frozen individual policies on matched deals and rotating seats."""

import argparse
import json
import math
from pathlib import Path
from random import Random
from statistics import mean, stdev

from game import play_individual
from individuals import Individual
from policy import baseline, parameter_names


def read_roster(path):
    agents = json.loads(path.read_text(encoding="utf-8"))["agents"]
    if [agent["id"] for agent in agents] != list(range(8)):
        raise ValueError("Expected eight individual policies in identity order")
    for agent in agents:
        for faction in ("town", "mafia"):
            values = agent["weights"][faction]
            if len(values) != len(parameter_names(faction)) or not all(math.isfinite(v) for v in values):
                raise ValueError(f"Invalid {faction} weights for individual {agent['id']}")
    return [agent["weights"] for agent in agents]


def game(deal, action_seed, order, weights, *, audit=False):
    seats = [Individual(identity, weights[identity]) for identity in order]
    return play_individual(deal, seats, decision_seed=action_seed, trace=audit)


def evaluate(trained, blocks, seed):
    # The referee owns these streams. A policy receives only its seat's decision RNG.
    dealers = Random(f"league-deals-{seed}")
    actions = Random(f"league-decisions-{seed}")
    seating = Random(f"league-seating-{seed}")
    start = [{faction: baseline(faction) for faction in ("town", "mafia")} for _ in trained]
    individual_gains = [[] for _ in trained]
    point_totals = [0.0] * 8
    town_points, mafia_points = [0.0] * 8, [0.0] * 8
    start_points = 0.0
    league_outcomes = {"town": 0, "mafia": 0, "draw": 0}

    for _ in range(blocks):
        deal, action_seed = dealers.getrandbits(128), actions.getrandbits(128)
        order = seating.sample(range(8), 8)
        # Starting policies are identical for every identity. For this fixed
        # deal their rewards by seat are identical under all eight rotations.
        reference = game(deal, action_seed, order, start, audit=True)
        start_points += sum(reference["rewards"])
        block_delta = [0.0] * 8
        for turn in range(8):
            seats = order[turn:] + order[:turn]
            league = game(deal, action_seed, seats, trained)
            league_outcomes[league["winner"]] += 1
            for seat, identity in enumerate(seats):
                reward = league["rewards"][seat]
                point_totals[identity] += reward
                if reference["initial_roles"][seat] in ("mafioso", "godfather"):
                    mafia_points[identity] += reward
                else:
                    town_points[identity] += reward
                # Change one player with the other seven and their random
                # streams fixed. Rotate so every identity sees identical deals.
                challenge = start.copy()
                challenge[identity] = trained[identity]
                result = game(deal, action_seed, seats, challenge)
                block_delta[identity] += result["rewards"][seat] - reference["rewards"][seat]
        for identity in range(8):
            individual_gains[identity].append(block_delta[identity] / 8)

    entries = []
    baseline_score = start_points / (8 * blocks)
    for identity, gains in enumerate(individual_gains):
        gain = mean(gains)
        radius = 1.96 * stdev(gains) / math.sqrt(blocks)
        entries.append({"id": identity, "league_points": point_totals[identity],
                        "league_score": point_totals[identity] / (8 * blocks),
                        "league_town_score": town_points[identity] / (6 * blocks),
                        "league_mafia_score": mafia_points[identity] / (2 * blocks),
                        "score_vs_starting_peers": baseline_score + gain,
                        "gain_vs_own_start": gain, "approx_95_gain_interval": [gain - radius, gain + radius]})
    standings = sorted(entries, key=lambda item: (-item["league_points"], item["id"]))
    for entry in standings:
        entry["rank"] = 1 + sum(other["league_points"] > entry["league_points"] for other in entries)
    return {"seed": seed, "independent_deals": blocks, "games_per_individual": 8 * blocks,
            "town_games_per_individual": 6 * blocks, "mafia_games_per_individual": 2 * blocks,
            "reference_score_vs_starting_peers": baseline_score, "league_outcomes": league_outcomes,
            "standings": standings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=Path("results/individuals.json"))
    parser.add_argument("--blocks", type=int, default=128)
    parser.add_argument("--seed", type=int, default=41231)
    parser.add_argument("--out", type=Path, default=Path("results/individual-league.json"))
    args = parser.parse_args()
    if args.blocks < 2:
        parser.error("At least two independent deals are required for an interval")
    result = evaluate(read_roster(args.checkpoint), args.blocks, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for item in result["standings"]:
        print(f"{item['rank']:2}. NPC {item['id'] + 1}: {item['league_points']:6.1f} league points, "
              f"individual gain against starting peers {item['gain_vs_own_start']:+.1%}")
    print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
