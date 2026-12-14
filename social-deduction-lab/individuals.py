"""Fit eight independently owned policies from their own terminal returns."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from dataclasses import dataclass
import json
from math import isfinite, sqrt
from numbers import Integral
from pathlib import Path
from random import Random
from statistics import fmean
from time import perf_counter

from game import deal_roles, play_individual
from policy import baseline, decide, parameter_names


FACTIONS = ("town", "mafia")
IDENTITIES = tuple(range(8))
ROLE_CYCLE = {"town": ("citizen", "citizen", "citizen", "citizen", "detective", "doctor"),
              "mafia": ("godfather", "mafioso")}
REGULARIZATION = 0.012


class Individual:
    """A callable owning two immutable vectors, selected by the actor's role."""

    def __init__(self, identity: int, weights: Mapping[str, Sequence[float]]):
        if isinstance(identity, bool) or not isinstance(identity, Integral) or identity not in IDENTITIES:
            raise ValueError("Identity must be an integer from 0 through 7")
        self.identity = int(identity)
        self.opening_view: dict | None = None
        self.last_reward: float | None = None
        self.weights = {}
        for faction in FACTIONS:
            vector = tuple(float(value) for value in weights[faction])
            if len(vector) != len(parameter_names(faction)) or not all(isfinite(value) for value in vector):
                raise ValueError(f"Invalid {faction} weights for identity {identity}")
            self.weights[faction] = vector

    def __call__(self, obs: dict, rng: Random):
        return decide(obs, rng, self.weights[obs["faction"]])

    def on_deal(self, view: dict) -> None:
        """Keep a private opening brief, replacing the previous match's record."""
        self.opening_view = deepcopy(view)
        self.last_reward = None

    def on_result(self, reward: float) -> None:
        """Receive this identity's terminal payoff, even if eliminated."""
        self.last_reward = float(reward)


@dataclass(frozen=True)
class _Fixture:
    deal: int
    decision: int
    identity_seat: int
    roster: tuple[int, ...]
    dealt_role: str


@dataclass(frozen=True)
class _Settings:
    seed: int
    generations: int
    screening_games: int
    confirmation_games: int
    workers: int


def _fixtures(seed, generation, identity, faction, stage, count):
    namespace = f"individual-development:{seed}:{generation}:{identity}:{faction}:{stage}"
    deal_rng = Random(namespace + ":hidden-deal-entropy")
    decision_rng = Random(namespace + ":decision-entropy")
    seating_rng = Random(namespace + ":seating")
    roles = list(ROLE_CYCLE[faction] * (count // len(ROLE_CYCLE[faction])))
    seating_rng.shuffle(roles)
    fixtures = []
    for role in roles:
        deal = deal_rng.getrandbits(96)
        decision = decision_rng.getrandbits(96)
        assignment = deal_roles(deal)
        seat = seating_rng.choice([index for index, dealt in enumerate(assignment) if dealt == role])
        roster = [other for other in IDENTITIES if other != identity]
        seating_rng.shuffle(roster)
        roster.insert(seat, identity)
        fixtures.append(_Fixture(deal, decision, seat, tuple(roster), role))
    return fixtures


def _perturbations(center, seed, generation, identity, faction):
    dimensions = len(center)
    agenda = list(range(dimensions))
    Random(f"coordinates:{seed}:{identity}:{faction}").shuffle(agenda)
    rng = Random(f"directions:{seed}:{generation}:{identity}:{faction}")
    scale = (0.92, 0.77, 0.66)[min(generation, 2)]
    directions = []
    for offset in range(3):
        coordinate = agenda[(3 * generation + offset) % dimensions]
        directions.append(tuple(float(index == coordinate) for index in range(dimensions)))
    for _ in range(3):
        raw = [rng.gauss(0, 1) for _ in range(dimensions)]
        norm = sqrt(sum(value * value for value in raw))
        directions.append(tuple(1.75 * value / norm for value in raw))
    return [center] + [tuple(max(-3.0, min(3.0, old + sign * scale * change))
                             for old, change in zip(center, direction, strict=True))
                       for direction in directions for sign in (-1, 1)]


def _returns(identity, faction, vector, frozen, fixtures):
    candidate = Individual(identity, dict(frozen[identity].weights, **{faction: vector}))
    payoff = []
    for fixture in fixtures:
        players = [frozen[other] for other in fixture.roster]
        players[fixture.identity_seat] = candidate
        play_individual(fixture.deal, players, decision_seed=fixture.decision)
        if candidate.last_reward is None:
            raise RuntimeError(f"Identity {identity} did not receive a terminal payoff")
        payoff.append(candidate.last_reward)
    return payoff


def _merit(payoffs, vector):
    return fmean(payoffs) - REGULARIZATION * fmean(value * value for value in vector)


def _comparison(candidate, incumbent):
    delta = [new - old for new, old in zip(candidate, incumbent, strict=True)]
    return {"mean_return": fmean(candidate), "paired_change": fmean(delta),
            "better_matches": sum(change > 0 for change in delta),
            "worse_matches": sum(change < 0 for change in delta)}


def _panel_description(fixtures):
    return {"matches": len(fixtures), "roles": dict(Counter(fixture.dealt_role for fixture in fixtures)),
            "seat_counts": [sum(fixture.identity_seat == seat for fixture in fixtures) for seat in IDENTITIES]}


def _fit_faction(identity, faction, frozen, settings, generation):
    center = frozen[identity].weights[faction]
    proposals = _perturbations(center, settings.seed, generation, identity, faction)
    screen = _fixtures(settings.seed, generation, identity, faction, "screen", settings.screening_games)
    scores = [_returns(identity, faction, proposal, frozen, screen) for proposal in proposals]
    screened = [_merit(result, proposal) for result, proposal in zip(scores, proposals, strict=True)]
    shortlist = [0, *sorted(range(1, len(proposals)), key=screened.__getitem__, reverse=True)[:2]]

    confirm = _fixtures(settings.seed, generation, identity, faction, "confirm", settings.confirmation_games)
    results = [_returns(identity, faction, proposals[index], frozen, confirm) for index in shortlist]
    validated = [_merit(result, proposals[index]) for index, result in zip(shortlist, results, strict=True)]
    improved = [i for i in range(1, len(results)) if fmean(results[i]) > fmean(results[0])]
    winner = max((0, *improved), key=validated.__getitem__)
    selected = shortlist[winner]
    trials = [{"proposal": i, "weights": proposal, "screen": _comparison(result, scores[0])}
              for i, (proposal, result) in enumerate(zip(proposals, scores, strict=True))]
    for index, result in zip(shortlist, results, strict=True):
        trials[index]["confirmation"] = _comparison(result, results[0])
    return proposals[selected], {"faction": faction, "selected_proposal": selected,
                                 "screening_panel": _panel_description(screen),
                                 "confirmation_panel": _panel_description(confirm),
                                 "incumbent_confirmation_return": fmean(results[0]),
                                 "selected_confirmation": _comparison(results[winner], results[0]),
                                 "simulated_games": len(screen) * len(proposals) + len(confirm) * len(shortlist),
                                 "trials": trials}


def _fit_agent(task):
    identity, population, settings, generation = task
    frozen = tuple(Individual(other, population[other]) for other in IDENTITIES)
    weights = {}
    details = []
    for faction in FACTIONS:
        weights[faction], report = _fit_faction(identity, faction, frozen, settings, generation)
        details.append(report)
    return identity, weights, details


def train(settings: _Settings):
    """Advance agents together, with all rivals frozen during each search."""
    began = perf_counter()
    population = tuple({faction: baseline(faction) for faction in FACTIONS} for _ in IDENTITIES)
    ledger = []
    with ProcessPoolExecutor(max_workers=settings.workers) as pool:
        for generation in range(settings.generations):
            tasks = [(identity, population, settings, generation) for identity in IDENTITIES]
            fitted = list(pool.map(_fit_agent, tasks))
            population = tuple(weights for _, weights, _ in fitted)
            round_receipt = [{"id": identity, "factions": rows} for identity, _, rows in fitted]
            ledger.append({"generation": generation + 1, "agents": round_receipt})
            for faction in FACTIONS:
                rows = [row for record in round_receipt for row in record["factions"] if row["faction"] == faction]
                changed = sum(row["selected_proposal"] != 0 for row in rows)
                delta = fmean(row["selected_confirmation"]["paired_change"] for row in rows)
                print(f"Generation {generation + 1} {faction}: accepted {changed}/8, "
                      f"mean confirmation change {delta:+.2%}", flush=True)
    games = sum(row["simulated_games"] for step in ledger for agent in step["agents"] for row in agent["factions"])
    budget = len(FACTIONS) * len(IDENTITIES) * settings.generations * (13 * settings.screening_games
                                                                      + 3 * settings.confirmation_games)
    if games != budget:
        raise RuntimeError(f"Training played {games} matches against a planned budget of {budget}")
    return {"schema": "social-deduction-individuals-v1",
            "agents": [{"id": identity, "weights": population[identity]} for identity in IDENTITIES],
            "config": {"training_seed": settings.seed, "generations": settings.generations,
                       "screening_games_per_proposal": settings.screening_games,
                       "confirmation_games_per_finalist": settings.confirmation_games,
                       "challengers_per_faction": 12, "challengers_confirmed": 2,
                       "regularization": REGULARIZATION, "workers": settings.workers,
                       "parameter_names": {faction: parameter_names(faction) for faction in FACTIONS}},
            "training": {"budget": budget, "simulated_games": games, "seconds": perf_counter() - began,
                         "objective": "each own terminal faction payoff from the same paired deals",
                         "opponents": "the other seven independently owned policies frozen at generation start",
                         "ledger": ledger}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=86207)
    parser.add_argument("--generations", type=int, default=3)
    parser.add_argument("--screening-games", type=int, default=120)
    parser.add_argument("--confirmation-games", type=int, default=240)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("results") / "individuals.json")
    args = parser.parse_args()
    if min(args.generations, args.screening_games, args.confirmation_games, args.workers) <= 0:
        parser.error("games, generations and worker count must be positive")
    if args.screening_games % 6 or args.confirmation_games % 6:
        parser.error("each development batch must be a multiple of six for role balance")
    if args.output.exists():
        parser.error("choose a fresh output path")
    settings = _Settings(args.seed, args.generations, args.screening_games, args.confirmation_games, args.workers)
    result = train(settings)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")
    print(f"Saved {args.output} after {result['training']['simulated_games']:,} matches "
          f"in {result['training']['seconds']:.1f}s", flush=True)


if __name__ == "__main__":
    main()
