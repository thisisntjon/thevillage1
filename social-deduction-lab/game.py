"""Run an eight-seat social-deduction match with private role observations."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from copy import deepcopy
from numbers import Integral
from random import Random

ROLES = ("godfather", "mafioso", "detective", "doctor", *("citizen",) * 4)
SEATS = tuple(range(len(ROLES)))
MAFIA_ROLES = frozenset(("godfather", "mafioso"))
CLAIMS = ("detective", "doctor", None)
RESULTS = ("mafia", "clear", None)


def deal_roles(seed: int) -> tuple[str, ...]:
    """Return the role deal for a trusted tournament scheduler or test."""
    roles = list(ROLES)
    Random(f"social-deduction:deal:{seed}").shuffle(roles)
    return tuple(roles)


def _contract(max_days: int) -> dict:
    return {
        "version": "night-ledger-individual-v1",
        "objective": "Maximize your own terminal payoff by helping your dealt faction win.",
        "scoreboard": {
            "entry": "Each player is ranked individually across matches.",
            "ranking": "Rank players by mean terminal payoff over their matches.",
            "alliances": "Your faction and allies can change on each new deal.",
        },
        "payoff": {"win": 1.0, "draw": 0.5, "loss": 0.0, "applies_if_dead": True},
        "role_counts": dict(Counter(ROLES)),
        "max_days": int(max_days),
        "rules": (
            "Night comes first. The Mafioso advises privately and the Godfather decides the Mafia hit.",
            "The surviving Mafioso acts as Godfather after promotion. A Godfather reads clear to the Detective.",
            "The Doctor cannot protect the same target on consecutive nights and may protect themself once.",
            "A Doctor's matched protection prevents the hit. The Detective receives private results.",
            "Living seats speak in turn. Anyone may claim a role and a purported Detective result.",
            "Living seats submit simultaneous votes or abstain. Eliminating a seat requires a strict majority of all living seats.",
            "Elimination reveals the originally dealt role. An eliminated player takes no further turns.",
            "Town wins when no Mafia remain. Mafia wins at living-team parity. The day cap yields a draw if unresolved.",
        ),
    }


class _Game:
    def __init__(self, seed: int, decide: Callable, trace: bool, *, decision_seed=None, contract=None) -> None:
        self.decide = decide
        self.trace = trace
        self.contract = contract
        self.decision_key = (f"social-deduction:decision:{seed}" if contract is None
                             else f"social-deduction:individual-decision:{decision_seed}")
        self.initial_roles = deal_roles(seed)
        self.roles = list(self.initial_roles)
        self.team = tuple(seat for seat in SEATS if self.initial_roles[seat] in MAFIA_ROLES)
        self.alive = set(SEATS)
        self.history: list[dict] = []
        self.night_actions: list[dict] = []
        self.checks: list[tuple[int, str]] = []
        self.last_protected = None
        self.self_protected = False
        self.day = 0

    def _identity(self, seat: int) -> dict:
        faction = "mafia" if seat in self.team else "town"
        return {"seat": seat, "role": self.roles[seat], "faction": faction,
                "team": self.team if faction == "mafia" else ()}

    def deal_view(self, seat: int) -> dict:
        return dict(self._identity(seat), contract=deepcopy(self.contract))

    def _history_for(self, seat: int):
        return self.history

    def _observation(self, seat: int, phase: str, legal: tuple[int, ...], *, advice=None):
        observation = {
            **self._identity(seat),
            "phase": phase,
            "day": self.day,
            "alive": tuple(sorted(self.alive)),
            "legal": legal,
            "history": tuple(deepcopy(self._history_for(seat))),
            "checks": tuple(self.checks) if self.roles[seat] == "detective" else (),
            "mafia_advice": advice,
        }
        if self.contract is not None:
            observation["contract"] = deepcopy(self.contract)
        return observation

    def _ask(self, seat: int, phase: str, legal: tuple[int, ...], *, advice=None):
        observation = self._observation(seat, phase, legal, advice=advice)
        # Variable random consumption in one decision cannot change the deal
        # or any other seat, phase, or day's decision stream.
        rng = Random(f"{self.decision_key}:{self.day}:{phase}:{seat}")
        return self.decide(observation, rng)

    def _target(self, seat: int, phase: str, legal: tuple[int, ...], *, advice=None):
        action = self._ask(seat, phase, legal, advice=advice)
        if action is None and (phase == "vote" or not legal):
            return None
        if isinstance(action, bool) or not isinstance(action, Integral) or action not in legal:
            raise ValueError(f"Illegal {phase} target for seat {seat}: {action!r}; legal seats {legal}")
        return int(action)

    def _role_seat(self, role: str):
        return next((seat for seat in sorted(self.alive) if self.roles[seat] == role), None)

    def _eliminate(self, seat: int, cause: str) -> None:
        self.alive.remove(seat)
        self.history.append({"type": "death", "day": self.day, "seat": seat,
                             "role": self.initial_roles[seat], "cause": cause})
        if self.roles[seat] == "godfather":
            successor = self._role_seat("mafioso")
            if successor is not None:
                self.roles[successor] = "godfather"

    def _night(self) -> None:
        living = tuple(sorted(self.alive))
        godfather, mafioso = self._role_seat("godfather"), self._role_seat("mafioso")
        doctor, detective = self._role_seat("doctor"), self._role_seat("detective")
        killable = tuple(seat for seat in living if seat not in self.team)
        advice = self._target(mafioso, "advise", killable) if mafioso is not None else None
        kill = self._target(godfather, "kill", killable, advice=advice) if godfather is not None else None

        protect = None
        if doctor is not None:
            patients = tuple(seat for seat in living
                             if seat != self.last_protected and (seat != doctor or not self.self_protected))
            protect = self._target(doctor, "protect", patients)
            self.last_protected = protect
            self.self_protected |= protect == doctor

        investigate = result = None
        if detective is not None:
            subjects = tuple(seat for seat in living if seat != detective)
            investigate = self._target(detective, "investigate", subjects)
            if investigate is not None:
                result = "mafia" if self.roles[investigate] == "mafioso" else "clear"
                self.checks.append((investigate, result))

        if self.trace:
            self.night_actions.append({
                "day": self.day,
                "advice": {"actor": mafioso, "target": advice},
                "kill": {"actor": godfather, "target": kill,
                         "executor": (mafioso if mafioso is not None else godfather) if kill is not None else None},
                "protect": {"actor": doctor, "target": protect},
                "investigate": {"actor": detective, "target": investigate, "result": result},
            })

        victim = kill if kill != protect else None
        self.history.append({"type": "dawn", "day": self.day, "victim": victim})
        if victim is not None:
            self._eliminate(victim, "night")

    def _talk(self, seat: int, legal: tuple[int, ...]) -> None:
        self._record_talk(seat, legal, self._ask(seat, "talk", legal))

    def _record_talk(self, seat: int, legal: tuple[int, ...], action) -> None:
        if not isinstance(action, dict):
            raise ValueError(f"Talk action for seat {seat} must be a dict")
        claim = action.get("claim")
        suspect = action.get("suspect")
        result = action.get("result")
        valid_suspect = (suspect is None or (isinstance(suspect, Integral)
                                            and not isinstance(suspect, bool) and suspect in legal))
        if (claim not in CLAIMS or not valid_suspect or result not in RESULTS
                or (result is not None and (claim != "detective" or suspect is None))):
            raise ValueError(f"Illegal talk action for seat {seat}: {action!r}")
        self.history.append({"type": "talk", "day": self.day, "seat": seat, "claim": claim,
                             "suspect": None if suspect is None else int(suspect), "result": result})

    def _day(self) -> None:
        living = tuple(sorted(self.alive))
        alternatives = {seat: tuple(target for target in living if target != seat) for seat in living}
        for seat in living:
            self._talk(seat, alternatives[seat])
        self._ballot(living, alternatives)

    def _ballot(self, living: tuple[int, ...], alternatives: dict[int, tuple[int, ...]]):
        votes = {seat: self._target(seat, "vote", alternatives[seat]) for seat in living}
        majority = len(living) // 2 + 1
        self.history.append({"type": "votes", "day": self.day, "votes": votes, "majority": majority})
        tally = Counter(target for target in votes.values() if target is not None)
        victim = next((seat for seat, count in tally.items() if count >= majority), None)
        if victim is not None:
            self._eliminate(victim, "vote")
        return victim

    def _winner(self):
        mafia = len(self.alive.intersection(self.team))
        if not mafia:
            return "town"
        if mafia >= len(self.alive) - mafia:
            return "mafia"
        return None

    def run(self, max_days: int) -> dict:
        winner = None
        for self.day in range(1, max_days + 1):
            self._night()
            winner = self._winner()
            if winner:
                break
            self._day()
            winner = self._winner()
            if winner:
                break
        winner = winner or "draw"
        result = {"winner": winner, "days": self.day,
                  "history": tuple(self.history) if self.trace else (),
                  "initial_roles": self.initial_roles if self.trace else (),
                  "night_actions": tuple(self.night_actions) if self.trace else ()}
        if self.contract is not None:
            result["rewards"] = tuple(0.5 if winner == "draw" else float(winner == ("mafia" if seat in self.team else "town"))
                                      for seat in SEATS)
        return result


def _validate_max_days(max_days: int) -> None:
    if isinstance(max_days, bool) or not isinstance(max_days, Integral) or max_days < 1:
        raise ValueError("max_days must be a positive integer")


def play(seed: int, decide: Callable, *, trace: bool = False, max_days: int = 12) -> dict:
    """Play a match starting with night one.

    ``decide(obs, rng)`` receives one seat's view. Night actions name a legal
    target whenever one exists. Voters may abstain with ``None``. Talk names
    optional ``claim``, ``suspect`` and ``result``. A result requires a detective
    claim and concerns the same suspect. A claim need not match the real role.
    The Godfather's kill decision and the Mafioso's advice remain private.

    A promoted Mafioso acts as Godfather and reads as clear to the Detective.
    Elimination reveals the dealt role. Trace mode exposes the full audit after it
    ends. Opponents do not receive the audit in their live observations.
    """
    _validate_max_days(max_days)
    return _Game(seed, decide, trace).run(max_days)


def play_individual(seed: int, players: Sequence[Callable], *, decision_seed: int,
                    trace: bool = False, max_days: int = 12) -> dict:
    """Dispatch privately to one callable per seat and return terminal rewards.

    Supply a decision seed independently of the hidden deal seed. Reusing a
    decision seed across counterfactual deals pairs the same seat/phase/day RNG.
    Observations include the public competition contract and that seat's view.
    The returned ``rewards`` are in seat order and also cover eliminated seats.
    Optional ``on_deal(view)`` and ``on_result(reward)`` hooks receive that
    player's role briefing before night one and scalar payoff after the match.
    Callbacks run in a trusted local Python process and may keep private state.
    """
    _validate_max_days(max_days)
    if isinstance(decision_seed, bool) or not isinstance(decision_seed, Integral):
        raise ValueError("decision_seed must be an integer")
    slots = tuple(players)
    if len(slots) != len(SEATS) or not all(callable(player) for player in slots):
        raise ValueError("players must contain eight private callables in seat order")
    participants = tuple(getattr(player, "__self__", None) for player in slots)
    participants = tuple(player if owner is None else owner for player, owner in zip(slots, participants))
    if len({id(participant) for participant in participants}) != len(SEATS):
        raise ValueError("players must be distinct callable instances")

    def dispatch(observation, rng):
        return slots[observation["seat"]](observation, rng)

    game = _Game(seed, dispatch, trace, decision_seed=decision_seed, contract=_contract(max_days))
    for seat, participant in enumerate(participants):
        on_deal = getattr(participant, "on_deal", None)
        if on_deal is not None:
            on_deal(game.deal_view(seat))

    result = game.run(max_days)
    for participant, reward in zip(participants, result["rewards"]):
        on_result = getattr(participant, "on_result", None)
        if on_result is not None:
            on_result(reward)
    return result
