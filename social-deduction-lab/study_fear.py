"""Matched village histories for fear of declining and personal match learning."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import mean

from village import PEOPLE, simulate


def observe(task):
    seed, days, prize, timing, weights, response, tactics = task
    world = simulate(seed, days, prize=prize, invite=timing, policies=weights, fear=True,
                     fear_response=response, learn_tactics=tactics)
    people = [Counter() for _ in range(8)]
    totals = Counter(nights=days, purchases=len(world["purchases"]))
    games = []
    for evening in world["evenings"]:
        totals["games"] += int(evening["started"])
        totals["missed_suppers"] += len(evening["missed_supper"])
        game = evening["game"]
        if game:
            totals[game["winner"] + "_wins" if game["winner"] != "draw" else "draws"] += 1
            games.append((evening["day"], game["winner"]))
            for identity, receipt in game["tactics"].items():
                i = int(identity)
                updates = len(receipt["updates"])
                people[i]["tactical_updates"] += updates
                totals["tactical_updates"] += updates
                for choice in receipt["choices"]:
                    people[i][choice["tactic"]] += 1
        for i, outcome in enumerate(evening["household_outcomes"]):
            status = outcome["status"]
            totals[status] += 1
            pivotal = int(evening["decision_terms"][i].get("fear_pivotal", False))
            totals["fear_pivotal_acceptances"] += pivotal
            people[i]["fear_pivotal_acceptances"] += pivotal
            totals[status + "_with_setback"] += int(outcome["setback"])
            totals["household_cost"] += outcome["cost"]
            people[i][status] += 1
            people[i]["arrivals"] += int(evening["arrived"][i])
            result = evening["personal_game"][i]
            if result["outcome"]:
                people[i][result["outcome"]] += 1
                people[i]["game_utility"] += result["utility"]
    for i, resident in enumerate(world["final"]):
        people[i]["welfare"] = world["utility"][i]
        people[i]["discomfort"] = resident["discomfort"]
        people[i]["prize_coins"] = resident["prize_coins"]
        for action, count in resident["afternoon_choices"].items():
            people[i]["afternoon_" + action] = count
            totals["afternoon_" + action] += count
    return {"totals": totals, "people": people, "names": [p["name"] for p in world["people"]],
            "first": world["evenings"][0]["accepted"], "games": games}


def summarize(histories):
    counts = Counter()
    for h in histories:
        counts.update(h["totals"])
    result = dict(counts)
    result["cancellations"] = result["nights"] - result["games"]
    result["seasons_without_a_game"] = sum(not h["games"] for h in histories)
    result["seasons_with_multiple_games"] = sum(len(h["games"]) >= 2 for h in histories)
    result["individuals"] = []
    for i, name in enumerate(histories[0]["names"]):
        person = Counter()
        for h in histories:
            person.update(h["people"][i])
        person["mean_welfare"] = person.pop("welfare") / len(histories)
        result["individuals"].append({"name": name, **person})
    return result


def paired(base, changed):
    flips = Counter()
    per_person = []
    for i in range(8):
        for left, right in zip(base, changed, strict=True):
            old, new = left["first"][i], right["first"][i]
            if old != new:
                flips["decline_to_accept" if new else "accept_to_decline"] += 1
        per_person.append(mean(right["people"][i]["welfare"] - left["people"][i]["welfare"]
                               for left, right in zip(base, changed, strict=True)))
    return {"first_evening_switches": dict(flips),
            "histories_with_different_match_days_or_winners": sum(
                a["games"] != b["games"] for a, b in zip(base, changed, strict=True)),
            "mean_individual_welfare_changes": per_person}


def study(weights, count, days, workers, prize=8, invites=(1020, 1140)):
    gen = Random("night-ledger-fear-unseen-villages-v1")
    histories = [(gen.getrandbits(96), invites[i % len(invites)]) for i in range(count)]
    groups = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for mode, response, tactics in (("fear_and_learning", True, True),
                                        ("ignore_refusal_risk", False, True),
                                        ("frozen_match_tactics", True, False)):
            jobs = [(seed, days, prize, invite, weights, response, tactics) for seed, invite in histories]
            groups[mode] = list(pool.map(observe, jobs, chunksize=2))
    combined = groups["fear_and_learning"]
    return {"histories": count, "days_per_history": days, "prize": prize, "invites": list(invites),
            "groups": {k: summarize(v) for k, v in groups.items()},
            "effect_of_refusal_belief": paired(groups["ignore_refusal_risk"], combined),
            "effect_of_live_tactical_learning": paired(groups["frozen_match_tactics"], combined)}


def export_replay(path, seed, days, weights, focus, prize, invite):
    world = simulate(seed, days, prize=prize, invite=invite, policies=weights, fear=True, trace=True)
    world.update(seed=seed, days=days, prize=prize, invite=invite, policy_source="Trained fear policies",
                 example_person=next(p["id"] for p in world["people"] if p["name"] == focus))
    data = json.dumps(world, separators=(",", ":"), allow_nan=False).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(data, compresslevel=6, mtime=0) if path.suffix == ".gz" else data)


if __name__ == "__main__":
    root = Path(__file__).parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=root / "results/fear-policies.json")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--replay-seed", type=int, help="Export a watchable season for this seed")
    parser.add_argument("--focus", choices=[p[0] for p in PEOPLE], default="Hugo")
    parser.add_argument("--prize", type=int, default=8)
    parser.add_argument("--invites", nargs="+", type=int, default=[1020, 1140],
                        help="Invitation minutes after midnight, rotated across study villages. Replay uses the first.")
    parser.add_argument("--histories", type=int, default=80)
    parser.add_argument("--days", type=int, default=12)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    if min(args.histories, args.days, args.workers) < 1 or args.prize < 0 or any(t not in range(1440) for t in args.invites):
        parser.error("Provide positive study sizes, a nonnegative prize and invitation times in minutes 0–1439")
    weights = json.loads(args.checkpoint.read_text(encoding="utf-8"))["weights"]
    if args.replay_seed is not None:
        path = args.out or root / "results/fear-replay.json.gz"
        export_replay(path, args.replay_seed, args.days, weights, args.focus, args.prize, args.invites[0])
        print(f"Saved {args.days}-day replay to {path}")
        raise SystemExit(0)
    result = study(weights, args.histories, args.days, args.workers, args.prize, args.invites)
    result["checkpoint_sha256"] = sha256(args.checkpoint.read_bytes()).hexdigest()
    args.out = args.out or root / "results/fear-study.json"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for key, group in result["groups"].items():
        print(f"{key}: {group['games']}/{group['nights']} games, {group.get('declined', 0)} voluntary refusals")
