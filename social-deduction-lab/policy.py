"""Policies for the eight-seat deduction game, using only seat observations."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from math import exp
from random import Random
from typing import Sequence


_TW = ("vote_report", "vote_flip_record", "vote_consensus", "vote_abstain", "check_counterclaim",
       "check_suspicion", "claim_disclose", "protect_detective", "protect_self")
_MW = ("kill_claimant", "kill_accuser", "kill_public_clear", "vote_consensus", "vote_betray",
       "bluff_detective", "bluff_accuse", "talk_consensus")
_MAFIA = frozenset(("godfather", "mafioso"))


def parameter_names(faction: str) -> tuple[str, ...]:
    if faction == "town":
        return _TW
    if faction == "mafia":
        return _MW
    raise ValueError(f"Unknown faction: {faction}")


def baseline(faction: str) -> tuple[float, ...]:
    return (0.0,) * len(parameter_names(faction))


@dataclass
class _Signals:
    claims: dict[int, str]
    reports: dict[tuple[int, int], str]
    report: Counter
    record: Counter
    crowd: Counter
    last_suspects: dict[int, int]


def _signals(obs: dict) -> _Signals:
    """Read one public transcript and discount uncorroborated accusations."""
    dead = {}
    claims = {}
    reports = {}
    suspects = {}
    ballots = []
    local_trust = obs.get("trust", {})
    for event in obs["history"]:
        kind = event["type"]
        if kind == "death":
            dead[event["seat"]] = event["role"]
        elif kind == "talk":
            actor, target = event["seat"], event.get("suspect")
            claim, result = event.get("claim"), event.get("result")
            if claim in ("detective", "doctor"):
                claims[actor] = claim
            if claim == "detective" and target is not None and result in ("mafia", "clear"):
                reports[actor, target] = result
            if target is not None and result != "clear":
                suspects[actor] = (event["day"], target)
            else:
                suspects.pop(actor, None)
        elif kind == "votes":
            ballots.append((event["votes"], event.get("majority", 0)))

    claims = {seat: claim for seat, claim in claims.items() if seat not in dead}
    credibility: Counter = Counter()
    for (actor, target), result in reports.items():
        if target in dead:
            # A Godfather legitimately reads clear to an investigation.
            verified = "mafia" if dead[target] == "mafioso" else "clear"
            credibility[actor] += 0.40 if result == verified else -0.68

    report: Counter = Counter()
    for (actor, target), result in reports.items():
        if target in dead:
            continue
        if dead.get(actor) in _MAFIA:
            report[target] += 0.24 if result == "clear" else -0.15
            continue
        trust = 1.40 if dead.get(actor) == "detective" else 0.69
        trust += credibility[actor] + 0.40 * local_trust.get(actor, 0.0)
        trust = min(1.65, max(0.10, trust))
        report[target] += trust if result == "mafia" else -0.53 * trust

    record: Counter = Counter()
    for votes, majority in ballots:
        support = Counter(votes.values())
        for actor, target in votes.items():
            if target in dead:
                if dead[target] in _MAFIA:
                    record[actor] -= 0.56 if support[target] >= majority else 0.29
                else:
                    record[actor] += 0.31 if support[target] >= majority else 0.08
    for seat, trust in local_trust.items():
        record[seat] -= 0.45 * trust

    last_suspects = {actor: target for actor, (_, target) in suspects.items() if actor not in dead}
    crowd: Counter = Counter()
    for actor, (day, target) in suspects.items():
        if actor != obs["seat"] and actor not in dead:
            crowd[target] += (1.0 if day == obs["day"] else 0.24) * (1 + 0.28 * local_trust.get(actor, 0.0))
    return _Signals(claims, reports, report, record, crowd, last_suspects)


def _choose(scores, rng, *, noise=0.26):
    return max(scores, key=lambda seat: scores[seat] + rng.uniform(-noise, noise)) if scores else None


def _chance(logit, rng):
    return rng.random() < 1 / (1 + exp(-max(-20.0, min(20.0, logit))))


def _talk(suspect=None, *, claim=None, result=None):
    return {"claim": claim, "suspect": suspect, "result": result}


def _town(obs: dict, legal: tuple, signals: _Signals, rng: Random, w: Sequence[float]):
    report, record, consensus, abstain, counterclaim, uncertainty, disclose, shield, self_shield = w
    phase, actor, role = obs["phase"], obs["seat"], obs["role"]
    late = len(obs["alive"]) <= 4 or obs["day"] >= 3
    checks = dict(obs["checks"]) if role == "detective" else {}

    if phase == "investigate":
        return _choose({seat: 1.35 * (seat not in checks)
                        + (0.65 + counterclaim) * (signals.claims.get(seat) == "detective")
                        + (0.34 + uncertainty) * (signals.record[seat] + 0.35 * signals.crowd[seat])
                        + 0.20 * (seat == signals.last_suspects.get(actor))
                        - 0.32 * max(0, signals.report[seat])
                        for seat in legal}, rng, noise=0.44)

    if phase == "protect":
        return _choose({seat: (1.05 + shield) * (signals.claims.get(seat) == "detective")
                        + (0.18 + self_shield) * (seat == actor)
                        - 0.31 * signals.report[seat] + 0.21 * (signals.claims.get(seat) == "doctor")
                        + 0.28 * (actor == signals.last_suspects.get(seat))
                        + 0.20 * sum(result == "mafia" for (speaker, _), result in signals.reports.items() if speaker == seat)
                        for seat in legal}, rng, noise=0.50)

    scores = {seat: (1.15 + report) * signals.report[seat]
              + (0.91 + record) * signals.record[seat] + (0.29 + consensus) * signals.crowd[seat]
              + (1.95 if checks.get(seat) == "mafia" else -0.72 if checks.get(seat) == "clear" else 0.0)
              for seat in legal}
    if phase != "talk":
        scores[None] = (0.03 if late else 0.33 if obs["day"] == 1 else 0.13) + abstain
        scores[None] += obs.get("interrupted_discussion", False) * 0.12
        return _choose(scores, rng)

    if role == "detective":
        suspects = {seat: scores[seat] for seat in legal if checks.get(seat) == "mafia"}
        if suspects:
            urgent = signals.claims.get(actor) == "detective" or late
            if urgent or _chance(2.7 + disclose, rng):
                return _talk(_choose(suspects, rng), claim="detective", result="mafia")
        cleared = {seat: -scores[seat] + 0.28 * signals.crowd[seat] for seat in legal if checks.get(seat) == "clear"}
        risk = 1.25 * (signals.claims.get(actor) == "detective") + 0.70 * late
        risk += 0.80 * any(claim == "detective" and speaker != actor for speaker, claim in signals.claims.items())
        if cleared and _chance(-2.0 + risk + disclose, rng):
            return _talk(_choose(cleared, rng), claim="detective", result="clear")
    if role == "doctor" and late and signals.crowd[actor] >= 1.0 and _chance(-1.6 + disclose, rng):
        return _talk(_choose(scores, rng), claim="doctor")

    # Early citizens are allowed to pass instead of filling the room with guesses.
    scores[None] = (0.15 if late else 0.36) + abstain * 0.40
    return _talk(_choose(scores, rng, noise=0.36))


def _mafia(obs: dict, legal: tuple, signals: _Signals, rng: Random, w: Sequence[float]):
    claimant, accuser, clear, consensus, betrayal, bluff, accuse, speech = w
    phase, actor = obs["phase"], obs["seat"]
    team = frozenset(obs["team"])
    late = len(obs["alive"]) <= 4 or obs["day"] >= 3

    if phase in ("kill", "advise"):
        return _choose({seat: (1.32 + claimant) * (signals.claims.get(seat) == "detective")
                        + (0.58 + 0.50 * claimant) * (signals.claims.get(seat) == "doctor")
                        + (0.59 + accuser) * (signals.last_suspects.get(seat) in team)
                        - (0.42 + clear) * signals.report[seat]
                        - 0.18 * signals.crowd[seat]
                        + 0.17 * (seat == obs.get("mafia_advice"))
                        for seat in legal}, rng, noise=0.42)

    pressure = {seat: signals.crowd[seat] + 0.65 * signals.report[seat] for seat in legal}
    town = {seat: (0.58 + (speech if phase == "talk" else consensus)) * pressure[seat]
            + 0.30 * (signals.claims.get(seat) == "detective") + 0.15 * signals.record[seat]
            for seat in legal if seat not in team}
    if phase == "vote":
        scores = dict(town)
        scores.update({seat: -2.05 + (0.80 + betrayal) * max(0, pressure[seat]) for seat in legal if seat in team})
        scores[None] = -0.43 - 0.32 * late
        return _choose(scores, rng)

    following_claim = signals.claims.get(actor) == "detective"
    other_bluffer = any(seat != actor and signals.claims.get(seat) == "detective" for seat in team)
    risk = 1.1 * late + min(1.35, signals.crowd[actor] * 0.66) - 2.15 * other_bluffer
    if following_claim or _chance(-2.38 + bluff + risk, rng):
        prior = {seat: result for (speaker, seat), result in signals.reports.items() if speaker == actor}
        allies = {seat: 0.50 * pressure[seat] for seat in legal if seat in team and prior.get(seat) != "mafia"}
        victims = {seat: score + 0.36 * (signals.claims.get(seat) == "detective")
                   for seat, score in town.items() if prior.get(seat) != "clear"}
        if victims and (not allies or _chance(0.22 + accuse + 0.60 * late, rng)):
            return _talk(_choose(victims, rng), claim="detective", result="mafia")
        if allies:
            return _talk(_choose(allies, rng), claim="detective", result="clear")
    town[None] = -0.09 if late else 0.07
    return _talk(_choose(town, rng, noise=0.35))


def decide(obs: dict, rng: Random, weights: Sequence[float]) -> int | None | dict:
    """Choose a seat, abstain, or make one structured public statement."""
    faction = obs["faction"]
    if len(weights) != len(parameter_names(faction)):
        raise ValueError(f"Wrong parameter count for {faction}")
    legal = tuple(seat for seat in obs["legal"] if seat is not None)
    if not legal:
        return _talk() if obs["phase"] == "talk" else None
    signals = _signals(obs)
    policy = _mafia if faction == "mafia" else _town
    return policy(obs, legal, signals, rng, weights)
