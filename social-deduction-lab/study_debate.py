"""Train the eight debaters, evaluate matched meetings, and export actual exchanges."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from heapq import heappop
import json
from pathlib import Path
from random import Random

from debate_meeting import CHECKPOINT, DebatePopulation, majority
from game import deal_roles, MAFIA_ROLES
from match_mind import VillageMind
from village import _Village
from village_match import play_evening


RESULTS = CHECKPOINT.parent
IDS = tuple(range(8))
ARMS = ("interactive", "speeches", "muted", "without_tells", "untrained_speakers")


def first_meeting(seed, attendance):
    """Stop the real clock immediately before its first eight-person deal."""
    village = _Village(seed, 10, 40, 1140, attendance, False, True, True, True)
    while village.queue:
        village.now, _, _, kind, payload = heappop(village.queue)
        if kind == "deadline" and all(village.meeting_arrivals(payload)):
            return payload, village.match_inputs(payload)
        village.handle(kind, payload)
    return None, None


def play(fixture, arm, population, *, learn=False, audit=False):
    return play_evening(**fixture, minds={i: VillageMind(i) for i in IDS}, debate_mode=(
        "interactive" if arm in ("without_tells", "untrained_speakers") else arm), debaters=population,
        use_tells=arm != "without_tells", learn_debate=learn, audit_exchanges=audit)


def train(count, attendance):
    streams = Random("night-ledger-debate-training-v1")
    roster = DebatePopulation(IDS)
    games = 0
    for _ in range(count):
        _, fixture = first_meeting(streams.getrandbits(64), attendance)
        if fixture is not None:
            play(fixture, "interactive", roster, learn=True)
            games += 1
    checkpoint = roster.snapshot()
    checkpoint.update(training_villages=count, training_games=games, seed_namespace="night-ledger-debate-training-v1")
    CHECKPOINT.write_text(json.dumps(checkpoint, indent=2) + "\n", encoding="utf-8")
    return checkpoint


def toward(choice, target, direction):
    return choice == target if direction > 0 else choice != target


def classify(meeting):
    """Measure invented investigative or vote claims; exclude subjective accusations."""
    counts, examples = Counter(), []
    turns = meeting["turns"]
    for k, turn in enumerate(turns):
        line, goal = turn["public"], turn["private"]
        if not goal["lie"] or (line.get("claim") or {}).get("kind") not in ("check", "vote") or line["move"] == "answer":
            continue
        counts["bluffs"] += 1
        counts[f"actor_{line['actor']}_bluffs"] += 1
        witness = goal["listener"]
        heard = next(r for r in turn["listeners"] if r["listener"] == witness)
        target, direction = goal["objective"]["target"], goal["objective"]["direction"]
        uptake = heard["believed"] and direction * heard["deltas"].get(target, 0) > 0
        counts["bluffs_credited"] += bool(uptake)
        counts[f"actor_{line['actor']}_credited"] += bool(uptake)
        changes_vote = (uptake and not toward(heard["before"], target, direction)
                        and toward(heard["after"], target, direction))
        counts["bluffs_flipped_intended_vote"] += bool(changes_vote)
        replies = {line["uid"]}
        thread = []
        for later in turns[k + 1:]:
            if later["public"]["ref"] in replies:
                replies.add(later["public"]["uid"])
                thread.append(later)
        question = next((t for t in thread if t["public"]["move"] in ("question", "challenge")
                         and t["public"]["to"] == line["actor"]), None)
        if question is None:
            continue
        counts["questioned_bluffs"] += 1
        response = next((t for t in thread if t["public"]["actor"] == line["actor"]
                         and t["public"]["ref"] == question["public"]["uid"]), None)
        proof = next((t for t in thread if t["private"].get("falsified_ref") == line["uid"]), None)
        if proof is not None:
            counts["exposed_bluffs"] += 1
            if (proof["public"].get("evidence") or {}).get("kind") == "vote":
                counts["exposed_by_ballot_record"] += 1
            examples.append(("exposed", turn, question, proof))
        elif (response is not None and response["public"]["move"] == "answer" and response["private"]["lie"]
              and response["public"].get("claim") == line["claim"] and uptake
              and toward(meeting["ballots"][witness], target, direction)):
            counts["survived_bluffs"] += 1
            examples.append(("survived", turn, question, response))
    return counts, examples


def measure(game, mafia):
    c = Counter(games=1)
    c[game["winner"]] += 1
    candidates = []
    for meeting in game["debate_rounds"]:
        opening, ballot = meeting["opening"], meeting["ballots"]
        c["meetings"] += 1
        c["ballots_cast_or_abstained"] += len(ballot)
        c["changed_ballots"] += sum(opening[i] != vote for i, vote in ballot.items())
        c["changed_majorities"] += majority(opening) != majority(ballot)
        for omitted in meeting.get("without_exchange", {}).values():
            c["exchanges_omitted"] += 1
            c["exchanges_changing_any_final_vote"] += omitted["votes"] != ballot
            c["exchanges_changing_elimination"] += omitted["eliminated"] != meeting["eliminated"]
        for i, vote in ballot.items():
            if i not in mafia:
                c["town_ballots"] += 1
                c["town_ballots_for_mafia"] += vote in mafia
        for turn in meeting["turns"]:
            line = turn["public"]
            c["turns"] += 1
            c["move_" + line["move"]] += 1
            c["turns_flipping_any_vote"] += any(r["changed"] for r in turn["listeners"])
        counts, hits = classify(meeting)
        c.update(counts)
        for category, first, challenge, reply in hits:
            witness = first["private"]["listener"]
            subject = first["private"]["objective"]["target"]
            flipped = sum(r["changed"] for r in reply["listeners"])
            target = meeting["eliminated"]
            impact = (target == first["public"]["actor"] if category == "exposed"
                      else target == subject and target not in mafia)
            strength = 4 * impact + flipped + (ballot[witness] != opening[witness])
            proof = (reply["public"].get("evidence") or {}).get("kind") == "vote"
            candidates.append({"category": category, "day": meeting["day"], "strength": strength,
                               "public_ballot_proof": proof,
                               "claim_uid": first["public"]["uid"], "question_uid": challenge["public"]["uid"],
                               "response_uid": reply["public"]["uid"], "listener": witness})
    for row in game["debate_verifications"]:
        if row["known_at_speech"]:
            continue
        c["verified_predictions"] += 1
        for key in ("voting", "plain", "tells"):
            p = row["p_" + key]
            c[key + "_squared_error"] += (p - row["label"]) ** 2
            c[key + "_correct"] += (p >= .5) == row["label"]
        c["tell_better"] += (row["p_tells"] - row["label"])**2 < (row["p_plain"] - row["label"])**2
        c["tell_worse"] += (row["p_tells"] - row["label"])**2 > (row["p_plain"] - row["label"])**2
    return c, candidates


def comparison(task):
    seed, attendance, checkpoint = task
    day, fixture = first_meeting(seed, attendance)
    if fixture is None:
        return None
    roles = dict(zip(fixture["participants"], deal_roles(fixture["seed"]), strict=True))
    mafia = {i for i, role in roles.items() if role in MAFIA_ROLES}
    totals, samples, ballots, outcomes, first_lines = {}, [], {}, {}, {}
    opening = None
    for arm in ARMS:
        population = DebatePopulation(IDS, checkpoint)
        if arm == "untrained_speakers":
            population.speakers = DebatePopulation(IDS).speakers
        match = play(fixture, arm, population, audit=(arm == "interactive"))
        first = match["debate_rounds"][0]
        if opening is not None and first["opening"] != opening:
            raise ValueError("Matched meetings started with different intentions")
        opening = first["opening"]
        ballots[arm] = first["ballots"]
        first_lines[arm] = first["turns"][0]["public"] if first["turns"] else None
        outcomes[arm] = (first["eliminated"], match["winner"])
        totals[arm], hits = measure(match, mafia)
        if arm == "interactive":
            samples = [{**hit, "village_seed": seed, "village_day": day} for hit in hits]
    paired = {arm: {"first_ballots_changed": sum(v != ballots[arm][i] for i, v in ballots["interactive"].items()),
                    "eligible_first_ballots": len(opening),
                    "different_first_elimination": outcomes[arm][0] != outcomes["interactive"][0],
                    "different_opening_line": first_lines[arm] != first_lines["interactive"],
                    "different_winner": outcomes[arm][1] != outcomes["interactive"][1]} for arm in ARMS[1:]}
    return day, totals, samples, paired


def export_examples(samples, checkpoint, attendance):
    from debate_view import export_clip
    saved = {}
    for category in ("survived", "exposed"):
        candidates = sorted((s for s in samples if s["category"] == category),
                            key=lambda s: (not s["public_ballot_proof"], -s["strength"]))
        best = None
        for sample in candidates[:32]:
            _, fixture = first_meeting(sample["village_seed"], attendance)
            match = play(fixture, "interactive", DebatePopulation(IDS, checkpoint), audit=True)
            meeting = next(r for r in match["debate_rounds"] if r["day"] == sample["day"])
            lines = {t["public"]["uid"]: t["public"] for t in meeting["turns"]}
            root = sample["claim_uid"]
            while lines[root]["ref"] in lines:
                root = lines[root]["ref"]
            omitted = meeting["without_exchange"][root]
            changes = {i for i, v in meeting["ballots"].items() if omitted["votes"][i] != v}
            quality = (omitted["eliminated"] != meeting["eliminated"], sample["public_ballot_proof"],
                       sample["listener"] in changes, len(changes), sample["strength"])
            if best is None or quality > best[0]:
                best = (quality, sample, meeting, fixture, omitted)
            if quality[0] and quality[2] and (category == "survived" or quality[1]):
                break
        if not best:
            raise RuntimeError(f"No measured {category} case")
        _, s, meeting, fixture, omitted = best
        terms = {t["public"]["uid"]: t for t in meeting["turns"]}
        claim = terms[s["claim_uid"]]
        response = terms[s["response_uid"]]
        names = fixture["names"]
        actors = [names[i] for i, v in meeting["ballots"].items() if omitted["votes"][i] != v]
        def name(i):
            return names[i] if i is not None else "no elimination"
        speaker, listener = names[claim["public"]["actor"]], names[s["listener"]]
        testimony = next(r for r in claim["listeners"] if r["listener"] == s["listener"])
        explanation = (f"{speaker} made up the claim. "
                       + (f"{listener} credited the original statement, and {speaker} maintained it under questioning."
                          if category == "survived" else f"The follow-up exposed it. “{response['public']['text']}”"))
        explanation += f" {listener}'s reasoning when the claim was made was “{testimony['reason']}”"
        actual = meeting["eliminated"]
        explanation += f" The room voted out {name(actual)}." if actual is not None else " Nobody reached a majority."
        other = omitted["eliminated"]
        explanation += (f" Keeping the other remarks alone would have eliminated {name(other)}." if other is not None
                        else " Keeping the other remarks alone left the room without a majority.")
        if actors:
            explanation += " The changed ballots belonged to " + ", ".join(actors) + "."
        focus = {k: s[k] for k in ("claim_uid", "question_uid", "response_uid", "listener")}
        focus["summary"] = explanation
        payload = {"title": "Night Ledger · Meeting replay", "names": names, "round": meeting,
                   "prior": meeting["prior"], "focus": focus, "source": {
                       "village_seed": s["village_seed"], "village_day": s["village_day"], "match_day": s["day"]}}
        out = RESULTS / f"debate-{category}"
        export_clip(payload, out.with_suffix(".html"))
        saved[category] = {**payload["source"], **focus}
    return saved


def study(count, workers, checkpoint, attendance):
    rng = Random("night-ledger-debate-unseen-v1")
    tasks = [(rng.getrandbits(64), attendance, checkpoint) for _ in range(count)]
    groups, pairs, samples = {arm: Counter() for arm in ARMS}, {arm: Counter() for arm in ARMS[1:]}, []
    started, skipped_evenings = 0, 0
    paired_error = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(comparison, tasks, chunksize=4):
            if result is None:
                skipped_evenings += 10
                continue
            day, totals, hits, paired = result
            started += 1
            skipped_evenings += day - 1
            for arm, row in totals.items():
                groups[arm].update(row)
            for arm, row in paired.items():
                pairs[arm].update(row)
            samples.extend(hits)
            obs = totals["interactive"]
            paired_error.append((obs["tells_squared_error"] - obs["plain_squared_error"], obs["verified_predictions"]))
    intervals = Random("night-ledger-debate-forecast-bootstrap")
    diffs = []
    for _ in range(1000):
        draw = intervals.choices(paired_error, k=len(paired_error))
        n = sum(v[1] for v in draw)
        if n:
            diffs.append(sum(v[0] for v in draw) / n)
    diffs.sort()
    ci = [diffs[int(q * (len(diffs)-1))] for q in (.025, .975)] if diffs else None
    return {"villages": count, "games_per_arm": started, "cancelled_evenings_before_sampling_stopped": skipped_evenings,
            "no_game_within_ten_days": count - started, "seed_namespace": "night-ledger-debate-unseen-v1",
            "groups": groups, "paired_to_interactive": pairs, "paired_tell_minus_plain_brier_95": ci,
            "clips": export_examples(samples, checkpoint, attendance)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=int, default=240)
    parser.add_argument("--villages", type=int, default=240)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--checkpoint-only", action="store_true")
    args = parser.parse_args()
    if args.train < 0 or min(args.villages, args.workers) < 1:
        parser.error("Use positive village/worker counts and a nonnegative training count")
    weights = json.loads((RESULTS / "fear-policies.json").read_bytes())["weights"]
    checkpoint = train(args.train, weights) if args.train else json.loads(CHECKPOINT.read_bytes())
    print(f"Checkpoint learned from {checkpoint['training_games']} games.", flush=True)
    if not args.checkpoint_only:
        result = study(args.villages, args.workers, checkpoint, weights)
        (RESULTS / "debate-study.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Measured {result['games_per_arm']} matched games per arm and exported both replays.")
