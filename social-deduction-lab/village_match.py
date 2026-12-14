"""Play an evening of Night Ledger against a shared village clock."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from functools import lru_cache
import json
from math import isfinite
from numbers import Integral, Real
from pathlib import Path
from random import Random, SystemRandom

from game import MAFIA_ROLES, SEATS, _Game, _contract, _validate_max_days
from individuals import Individual
from match_mind import VillageMind

DEFAULT_CHECKPOINT = Path(__file__).with_name("results") / "individuals.json"
NIGHT_MINUTES = 6
BALLOT_MINUTES = 2
DISCUSSION_MINUTES = 12
ACTION_MINUTES = {"listen": 1, "wait": 1, "speak": 2, "accuse": 3}


@lru_cache(maxsize=8)
def _read_checkpoint(path, version):
    return json.loads(path.read_text(encoding="utf-8"))


def _weights(checkpoint):
    if not isinstance(checkpoint, Mapping):
        path = DEFAULT_CHECKPOINT if checkpoint is None else Path(checkpoint)
        checkpoint = _read_checkpoint(path.resolve(), path.stat().st_mtime_ns)
    agents = checkpoint.get("agents", ())
    if len(agents) != len(SEATS):
        raise ValueError("Expected a checkpoint with eight learned individuals")
    ordered = sorted(agents, key=lambda agent: agent["id"])
    if tuple(row["id"] for row in ordered) != SEATS:
        raise ValueError("Checkpoint agents must have distinct IDs 0 through 7")
    return tuple(row["weights"] for row in ordered)


def _memory(source):
    result = {}
    for observer, entries in (source or {}).items():
        if not isinstance(entries, Mapping):
            raise ValueError("Memory must map each observer to their peer trust values")
        result[int(observer)] = {int(peer): float(max(-1.5, min(1.5, trust))) for peer, trust in entries.items()
                                 if isinstance(trust, Real) and not isinstance(trust, bool) and isfinite(trust)}
    return result


class _Evening(_Game):
    def __init__(self, deal, decision, roster, players, memory, max_minutes, max_days, names):
        super().__init__(deal, lambda obs, rng: players[obs["seat"]](obs, rng), False,
                         decision_seed=decision, contract=_contract(max_days))
        self.contract["evening_minutes"] = max_minutes
        self.contract["rules"] += ("Discussion uses a limited village clock. Players learn from speeches they hear.",
                                   "When the evening ends before a faction wins, the game is a draw.")
        self.decision = decision
        self.roster = roster
        self.players = players
        self.tactical = {seat: player for seat, player in enumerate(players) if hasattr(player, "spend_floor")}
        self.names = names or {}
        self.memory = memory
        self.max_minutes = max_minutes
        self.clock = 0
        self.timeline = []
        self.forecasts = []
        self.witnessed = {}
        self.talk_sources = {}
        self.memory_events = {}
        self.attention = {}
        self.interrupted = False
        self.reveals = {}
        self.promises = {}
        self._event("start", participants=list(roster), minutes=max_minutes)

    def _name(self, seat):
        identity = self.roster[seat]
        return str(self.names.get(identity, self.names.get(str(identity), f"#{identity}")))

    def _id(self, seat):
        return self.roster[seat] if seat is not None else None

    def _event(self, kind, **values):
        self.timeline.append({"type": kind, "day": self.day, "time": self.clock, **values})

    def _remaining(self):
        return self.max_minutes - self.clock

    def _history_for(self, seat):
        return [event for event in self.history if event["type"] != "talk"
                or seat in self.witnessed.get((event["day"], event["seat"]), ())]

    def _trust(self, observer, peer):
        return self.memory.get(self._id(observer), {}).get(self._id(peer), 0.0)

    def _adjust(self, observer, peer, amount):
        if observer == peer:
            return
        values = self.memory.setdefault(self._id(observer), {})
        values[self._id(peer)] = round(max(-1.5, min(1.5, self._trust(observer, peer) + amount)), 4)

    def _remember(self, listener, speaker, kind, source, fact, change=0.0):
        if listener == speaker:
            return
        baseline = self._trust(listener, speaker)
        if change:
            self._adjust(listener, speaker, change)
        observer = self._id(listener)
        self.memory_events.setdefault(observer, []).append({
            "kind": kind, "observer": observer, "speaker": self._id(speaker),
            "target": source["suspect"], "day": self.day, "time": self.clock,
            "change": round(self._trust(listener, speaker) - baseline, 4),
            "source": dict(source), "fact": dict(fact),
        })

    def _observation(self, seat, phase, legal, *, advice=None):
        view = super()._observation(seat, phase, legal, advice=advice)
        view["trust"] = {peer: self._trust(seat, peer) for peer in self.alive if peer != seat and self._trust(seat, peer)}
        view["minutes_left"] = self._remaining()
        view["interrupted_discussion"] = self.interrupted and phase == "vote"
        return view

    def _time_rng(self, *parts):
        return Random(":".join(map(str, ("village-clock", self.decision, self.day, *parts))))

    def _public_history(self, start):
        for event in self.history[start:]:
            kind = event["type"]
            if kind == "dawn":
                self._event(kind, victim=self._id(event["victim"]))
            elif kind == "votes":
                self._event(kind, votes={self._id(seat): self._id(target) for seat, target in event["votes"].items()},
                            majority=event["majority"])
                self._check_promises(event["votes"])
            elif kind == "death":
                self._event(kind, seat=self._id(event["seat"]), role=event["role"], cause=event["cause"])
                learner = self.tactical.get(event["seat"])
                if learner is not None:
                    learner.finish_clock(self.clock)
                self._check_reveal(event)

    def _check_promises(self, votes):
        for (day, actor), target in self.promises.items():
            if day != self.day or actor not in votes:
                continue
            kept = votes[actor] == target
            change = 0.13 if kept else -0.32
            kind = "promise_kept" if kept else "promise_broken"
            fact = {"type": "votes", "seat": self._id(actor), "day": self.day,
                    "vote": self._id(votes[actor])}
            for listener in self.witnessed[day, actor].intersection(votes):
                self._remember(listener, actor, kind, self.talk_sources[day, actor], fact, change)

    def _check_reveal(self, event):
        revealed, role = event["seat"], event["role"]
        fact = dict(event, seat=self._id(revealed))
        for talk in self.history:
            if talk["type"] != "talk":
                continue
            speaker, target = talk["seat"], talk["suspect"]
            listeners = self.witnessed.get((talk["day"], speaker), frozenset()).intersection(self.alive)
            if not listeners:
                continue
            source = self.talk_sources[talk["day"], speaker]
            if target == revealed:
                result = talk["result"]
                if result is None:
                    corroborated = role in MAFIA_ROLES
                    change = 0.24 if corroborated else -0.21
                    kind = "accusation_corroborated" if corroborated else "accusation_contradicted"
                else:
                    original_godfather = next((row for row in self.reveals.values() if row["role"] == "godfather"), None)
                    promoted = (role == "mafioso" and original_godfather is not None
                                and original_godfather["day"] < talk["day"])
                    expected = "mafia" if role == "mafioso" and not promoted else "clear"
                    corroborated = expected == result
                    change = 0.27 if corroborated else -0.38
                    kind = "report_corroborated" if corroborated else "report_contradicted"
                for listener in listeners:
                    self._remember(listener, speaker, kind, source, fact, change)
            if speaker == revealed and role in MAFIA_ROLES and talk["claim"] in ("detective", "doctor"):
                for listener in listeners:
                    self._remember(listener, speaker, "claimant_revealed_mafia", source, fact, -0.36)
        self.reveals[revealed] = dict(event)

    def _text(self, action, promise):
        claim, target, result = (action[name] for name in ("claim", "suspect", "result"))
        words = []
        if claim:
            words.append(f"I am the {claim.title()}.")
        if target is not None:
            name = self._name(target)
            if result == "clear":
                words.append(f"My check of {name} came back clear.")
            elif result == "mafia":
                words.append(f"My check of {name} came back Mafia.")
            else:
                words.append(f"I suspect {name}.")
        if promise is not None:
            words.append(f"I intend to vote for {self._name(promise)}.")
        return " ".join(words)

    def _focus_cost(self, actor, action, remaining):
        if action.get("suspect") is not None and action.get("result") != "clear":
            mode = "accuse"
        elif action.get("claim") is not None or action.get("result") is not None:
            mode = "speak"
        else:
            mode = None
        rng = self._time_rng("floor", actor)
        heard = [event for event in self._history_for(actor)
                 if event["type"] == "talk" and event["day"] == self.day and event["seat"] != actor]
        reports = {event["result"] for event in heard if event["result"] is not None}
        mean_trust = sum(self._trust(actor, event["seat"]) for event in heard) / max(1, len(heard))
        learner = self.tactical.get(actor)
        tactic = learner.floor_preference() if learner is not None else None
        if mode is not None and ACTION_MINUTES[mode] <= remaining:
            new_evidence = not any(event["suspect"] == action.get("suspect") for event in heard)
            priority = 0.76 + 0.13 * new_evidence + 0.08 * (remaining <= 5) - 0.08 * max(0, mean_trust)
            priority += 0.12 * (tactic == "press") - 0.06 * (tactic == "deliberate")
            if action.get("result") is not None or rng.random() < priority:
                return mode
        # A quiet actor balances the information still needed against a
        # likely repeat of testimony they already heard and trust.
        information_need = 0.25 / (1 + len(heard)) + 0.13 * (len(reports) > 1)
        time_to_hear = 0.12 if remaining >= 3 else -0.13
        listen_score = 0.38 + information_need + time_to_hear - 0.12 * mean_trust
        listen_score += 0.13 * (tactic == "deliberate") - 0.04 * (tactic == "press")
        return "listen" if rng.random() < max(0.06, min(0.97, listen_score)) else "wait"

    def _hear(self, speaker):
        heard = {speaker}
        for seat in sorted(self.alive - heard):
            trust = self._trust(seat, speaker)
            probability = 0.79 + 0.14 * self.attention.get(seat, 0) + 0.12 * trust
            if self._time_rng("hear", speaker, seat).random() < max(0.08, min(0.98, probability)):
                heard.add(seat)
        return frozenset(heard)

    def _discussion(self, living, legal):
        allowance = min(DISCUSSION_MINUTES, self._remaining() - BALLOT_MINUTES)
        agenda = list(living)
        self._time_rng("agenda").shuffle(agenda)
        self.attention = dict.fromkeys(living, 0)
        self.interrupted = allowance < DISCUSSION_MINUTES
        for actor in agenda:
            if allowance <= 0:
                self.interrupted = True
                break
            action = self._ask(actor, "talk", legal[actor])
            mode = self._focus_cost(actor, action, allowance)
            start, duration = self.clock, ACTION_MINUTES[mode]
            if actor in self.tactical:
                self.tactical[actor].spend_floor(mode, duration)
            if (action.get("claim") or action.get("suspect") is not None) and mode in ("listen", "wait") and allowance <= 2:
                self.interrupted = True
            self.clock += duration
            allowance -= duration
            identity = self._id(actor)
            if mode in ("listen", "wait"):
                self.attention[actor] = 1 if mode == "listen" else -1
                self._event(mode, seat=identity, start=start, duration=duration)
                continue

            self._record_talk(actor, legal[actor], action)
            heard = self._hear(actor)
            self.witnessed[self.day, actor] = heard
            target = action.get("suspect")
            promise = target if mode == "accuse" and self._time_rng("promise", actor).random() < 0.84 else None
            if promise is not None:
                self.promises[self.day, actor] = promise
            self._event("talk", seat=identity, choice=mode, start=start, duration=duration,
                        suspect=self._id(target), claim=action.get("claim"), result=action.get("result"),
                        promise=self._id(promise), text=self._text(action, promise))
            source = {key: self.timeline[-1][key] for key in
                      ("type", "day", "time", "seat", "suspect", "claim", "result", "promise")}
            self.talk_sources[self.day, actor] = source
            for listener in sorted(heard):
                if mode == "accuse":
                    change = -0.08 if listener == target else 0.0
                    self._remember(listener, actor, "heard_accusation", source, source, change)
                if action.get("result") is not None:
                    self._remember(listener, actor, "heard_report", source, source)
                if promise is not None:
                    self._remember(listener, actor, "heard_promise", source, source)

    def _forecast(self, stage):
        living = [self._id(seat) for seat in sorted(self.alive)]
        row = {"stage": stage, "day": self.day, "time": self.clock,
               "public": {"participants": list(self.roster), "alive": living, "day": self.day,
                          "time": self.clock, "minutes_left": self._remaining(),
                          "majority": len(living) // 2 + 1, "history": deepcopy(self.timeline)},
               "target": -1}
        self.forecasts.append(row)
        return row

    def run(self, max_days):
        for seat, player in enumerate(self.players):
            player.on_deal(self.deal_view(seat))
        winner, first_dawn = None, None
        last_ballot_day = 0
        for day in range(1, max_days + 1):
            if self._remaining() < NIGHT_MINUTES:
                break
            self.day = day
            previous = len(self.history)
            self._night()
            self.clock += NIGHT_MINUTES
            self._public_history(previous)
            if day == 1:
                first_dawn = self._forecast("dawn")
            winner = self._winner()
            if winner or self._remaining() < BALLOT_MINUTES:
                break

            living = tuple(sorted(self.alive))
            legal = {seat: tuple(target for target in living if target != seat) for seat in living}
            self._discussion(living, legal)
            self._event("pre_vote", alive=[self._id(seat) for seat in living])
            pre_vote = self._forecast("vote")
            previous = len(self.history)
            victim = self._ballot(living, legal)
            last_ballot_day = day
            self.clock += BALLOT_MINUTES
            self._public_history(previous)
            pre_vote["target"] = -1 if victim is None else self._id(victim)
            if first_dawn is not None:
                first_dawn["target"] = pre_vote["target"]
                first_dawn = None
            winner = self._winner()
            if winner:
                break

        reason = "faction victory" if winner else "day limit" if last_ballot_day >= max_days else "time limit"
        winner = winner or "draw"
        rewards = {}
        for seat, player in enumerate(self.players):
            reward = 0.5 if winner == "draw" else float(winner == ("mafia" if seat in self.team else "town"))
            if seat in self.tactical:
                self.tactical[seat].finish_clock(self.clock)
            player.on_result(reward)
            rewards[self._id(seat)] = reward
        self._event("result", winner=winner, reason=reason)
        for row in self.forecasts:
            row["winner"] = winner
        result = {"winner": winner, "rewards": rewards, "duration": self.clock,
                  "days": self.day, "timeline": self.timeline, "forecasts": self.forecasts,
                  "memory": self.memory, "memory_events": self.memory_events}
        if self.tactical:
            receipts = {}
            for seat, learner in self.tactical.items():
                receipt = deepcopy(learner.result)
                for choice in receipt["choices"]:
                    action = choice["action"]
                    if isinstance(action, dict):
                        action["suspect"] = self._id(action.get("suspect"))
                    else:
                        choice["action"] = self._id(action)
                receipts[self._id(seat)] = receipt
            result["tactics"] = receipts
        return result


def play_evening(seed: int, participants: Sequence[int], *, decision_seed: int | None = None,
                 checkpoint=None, memory=None, max_minutes: int = 110, max_days: int = 12,
                 names: Mapping | None = None, minds: Mapping | None = None,
                 private_context: Mapping | None = None, learn_tactics: bool | None = None,
                 debate_mode=None, debaters=None, use_tells=True, learn_debate=True,
                 audit_exchanges=False) -> dict:
    """Run eight learned seats, exposing only witnessed speech and public facts.

    Participants are village identities in seating order. Resident IDs outside
    the original eight reuse a learned strategy by identity modulo eight, with
    independent private observations and memory. Memory maps each observer's
    identity to their own trust values for peers. It is returned to the caller
    separately from the public timeline and prediction prefixes, alongside
    private per-observer memory events. Supply a separate decision seed when
    the caller needs deterministic replay.

    If provided, each resident's own VillageMind learns from their terminal
    payoff. Set learn_tactics=False for a matched control with the same needs
    and tactic choices available, using fixed priors and no updates. Tactic
    receipts contain private information and never enter spectator output.
    """
    roster = tuple(participants)
    if (len(roster) != len(SEATS) or len(set(roster)) != len(SEATS)
            or any(isinstance(identity, bool) or not isinstance(identity, Integral) or identity < 0 for identity in roster)):
        raise ValueError("An evening needs eight different nonnegative village IDs")
    if isinstance(max_minutes, bool) or not isinstance(max_minutes, Integral) or max_minutes < 0:
        raise ValueError("max_minutes must be a nonnegative integer")
    if decision_seed is not None and (isinstance(decision_seed, bool) or not isinstance(decision_seed, Integral)):
        raise ValueError("decision_seed must be an integer")
    if learn_tactics is not None and not isinstance(learn_tactics, bool):
        raise ValueError("learn_tactics must be a boolean")
    _validate_max_days(max_days)
    roster = tuple(map(int, roster))
    weights = _weights(checkpoint)
    players = []
    for identity in roster:
        strategy = identity % len(SEATS)
        player = Individual(strategy, weights[strategy])
        mind = (minds or {}).get(identity)
        if mind is not None:
            if not isinstance(mind, VillageMind) or mind.identity != identity:
                raise ValueError("Each resident must have their own VillageMind")
            context = (private_context or {}).get(identity, {})
            player = mind.episode(player, context, learning=learn_tactics is not False)
        players.append(player)
    entropy = decision_seed if decision_seed is not None else SystemRandom().getrandbits(96)
    if debate_mode is not None:
        from debate_meeting import DebateEvening, DebatePopulation

        evening = DebateEvening(seed, entropy, roster, players, _memory(memory), int(max_minutes), max_days, names)
        evening.configure(debate_mode, debaters if debaters is not None else DebatePopulation.load(roster),
                          private_context or {}, use_tells, learn_debate, audit_exchanges)
        return evening.run(max_days)
    evening = _Evening(seed, entropy, roster, players, _memory(memory), int(max_minutes), max_days, names)
    return evening.run(max_days)
