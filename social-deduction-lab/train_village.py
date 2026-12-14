"""Fit personal invitation policies using each villager's realized welfare."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from random import Random
from statistics import mean

from village import BASE_POLICY, POLICY_NAMES, simulate


def schedule(seed, stage, count):
    rng = Random(f"village-training-{seed}-{stage}")
    offers = [(p, t) for p in (4, 8, 12) for t in (1020, 1140)]
    return [(rng.getrandbits(64), *offers[i % len(offers)]) for i in range(count)]


def personal_returns(identity, candidate, peers, histories, fear=False):
    roster = list(peers)
    roster[identity] = candidate
    return [simulate(seed, 5 if fear else 3, prize=prize, invite=invite, policies=roster, fear=fear)["utility"][identity]
            for seed, prize, invite in histories]


def fit_one(args):
    identity, peers, seed, generation, batch, fear = args
    current = peers[identity]
    rng = Random(f"personal-proposals-{seed}-{generation}-{identity}")
    proposals = [current]
    for _ in range(4):
        direction = [rng.uniform(-0.75, 0.75) for _ in current]
        for sign in (-1, 1):
            proposals.append(tuple(max(-1.5 if name == "minimum" else -0.85, min(1.5, w + sign * d))
                                   for name, w, d in zip(POLICY_NAMES, current, direction)))
    screen = schedule(seed, (generation, identity, "fit"), batch)
    scores = [mean(personal_returns(identity, p, peers, screen, fear)) for p in proposals]
    finalists = [0, *sorted(range(1, len(scores)), key=scores.__getitem__, reverse=True)[:2]]
    confirm = schedule(seed, (generation, identity, "select"), batch * 2)
    comparison = [personal_returns(identity, proposals[i], peers, confirm, fear) for i in finalists]
    selected = max(range(len(finalists)), key=lambda i: mean(comparison[i]))
    gain = mean(new - old for new, old in zip(comparison[selected], comparison[0]))
    return proposals[finalists[selected]], {"npc": identity, "generation": generation + 1,
            "screen_scores": scores, "selected": finalists[selected], "validation_gain": gain}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=71021)
    parser.add_argument("--generations", type=int, default=3)
    parser.add_argument("--batch", type=int, default=24)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--fear", action="store_true", help="Train with private risk beliefs and personal match stakes")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if min(args.generations, args.batch, args.workers) <= 0:
        parser.error("Training budgets must be positive")
    results = Path(__file__).parent / "results"
    if args.out is None:
        args.out = results / ("fear-policies.json" if args.fear else "village-policies.json")
    if args.fear:
        population = json.loads((results / "village-policies.json").read_text(encoding="utf-8"))["weights"]
    else:
        population = [tuple(BASE_POLICY) for _ in range(8)]
    receipts = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for g in range(args.generations):
            tasks = [(i, population, args.seed, g, args.batch, args.fear) for i in range(8)]
            fitted = list(pool.map(fit_one, tasks))
            population = [weights for weights, _ in fitted]
            rows = [row for _, row in fitted]
            receipts.extend(rows)
            changed = sum(row["selected"] != 0 for row in rows)
            print(f"Generation {g+1}: {changed}/8 selected an update", flush=True)
    out = {"seed": args.seed, "generations": args.generations, "batch": args.batch,
           "days_per_history": 5 if args.fear else 3, "simulated_histories": args.generations * 8 * 15 * args.batch,
           "parameters": POLICY_NAMES, "weights": population, "receipts": receipts}
    if args.fear:
        out["initial_checkpoint"] = "village-policies.json"
        out["fear"] = True
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
