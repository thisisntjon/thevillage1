"""Run a clocked meeting. Private actor inputs and the spectator review travel separately."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

from debate_listener import DebateListener
from debate_speaker import DebateSpeaker
from personality import SHARED_BELIEF, mood
from village_match import _Evening, BALLOT_MINUTES


MODES = ("interactive", "speeches", "muted")
FLOOR_MINUTES = 22
CHECKPOINT = Path(__file__).with_name("results") / "debate-policies.json"


class DebatePopulation:
    def __init__(self, identities, saved=None):
        rows = (saved or {}).get("residents", {})
        self.speakers = {}
        self.listeners = {}
        for identity in identities:
            row = rows.get(str(identity), {})
            self.speakers[identity] = DebateSpeaker(identity, row.get("speaker"))
            self.listeners[identity] = DebateListener(identity, row.get("listener"))

    @classmethod
    def load(cls, identities, roster=None):
        saved = json.loads(CHECKPOINT.read_bytes())
        if roster is not None:
            # Transfer the strategy prior. Familiarity with a specific voice must
            # come from evidence witnessed by this listener in this village.
            for resident in roster:
                row = saved["residents"][str(resident["id"])]
                row.pop("listener", None)
                row["speaker"]["matches"] = 0
                row["speaker"]["voice_key"] = json.dumps([resident["name"], resident["background"]])
        return cls(identities, saved)

    def snapshot(self):
        return {"residents": {str(i): {"speaker": who.snapshot(), "listener": self.listeners[i].snapshot()}
                              for i, who in self.speakers.items()}}


def majority(ballots):
    tally = Counter(choice for choice in ballots.values() if choice is not None)
    return next((choice for choice, n in tally.items() if 2 * n > len(ballots)), None)


class DebateEvening(_Evening):
    def configure(self, mode, population, contexts, use_tells, learn, audit_exchanges):
        if mode not in MODES:
            raise ValueError(f"Unknown discussion mode {mode!r}")
        if set(population.speakers) != set(self.roster) or set(population.listeners) != set(self.roster):
            raise ValueError("Assign one speaker and one listener to each resident")
        self.mode, self.debaters, self.contexts = mode, population, contexts
        self.use_tells, self.learn_debate, self.audit_exchanges = use_tells, learn, audit_exchanges
        self.seats = {identity: seat for seat, identity in enumerate(self.roster)}
        self.display_names = {i: self._name(s) for i, s in self.seats.items()}
        self.heard = {i: [] for i in self.roster}
        self.rounds, self.labels = [], []
        self.cast = {}
        self.contract["rules"] += ("A ballot uses your own intended vote after the last statement you heard.",)
        for listener in population.listeners.values():
            listener.new_match()

    def _history_for(self, seat):
        # All talk projections are public statements heard while this seat lived.
        # Only living players can be asked for a decision.
        return self.history

    def _check_reveal(self, event):
        self.reveals[event["seat"]] = dict(event)

    def _voting_record(self):
        return [{"day": e["day"], "votes": e["votes"]} for e in self.timeline if e["type"] == "votes"]

    def _revealed_roles(self):
        return {self._id(seat): e["role"] for seat, e in self.reveals.items()}

    def _public_history(self, start):
        super()._public_history(start)
        changes = self.history[start:]
        ballot = next((e for e in changes if e["type"] == "votes"), None)
        if ballot:
            self.rounds[-1].update(ballot_time=self.clock, ballots=dict(self.cast),
                                   eliminated=majority(self.cast))
        if not ballot and not any(e["type"] == "death" for e in changes):
            return
        # A player on the ballot heard the vote that removed them. An overnight
        # victim did not witness the following day's disclosures.
        witnesses = ballot["votes"] if ballot else self.alive
        votes, reveals = self._voting_record(), self._revealed_roles()
        for seat in witnesses:
            who = self._id(seat)
            for label in self.debaters.listeners[who].verify(votes, reveals):
                self.labels.append(label)
                peer = label["speaker"]
                before = self._trust(seat, self.seats[peer])
                adjustment = 0.045 if label["label"] else -0.12
                profile = self.contexts.get(who, {}).get("personality")
                if profile is not None and not label["label"]:
                    adjustment *= 1.6 - 1.2 * profile["forgiveness"] / 100
                self._adjust(seat, self.seats[peer], adjustment)
                source = next((u for u in reversed(self.heard[who]) if u["uid"] == label["uid"]), {})
                kind = "verified_statement"
                if label["kind"] == "promise":
                    kind = "promise_kept" if label["label"] else "promise_broken"
                self.memory_events.setdefault(who, []).append({
                    "kind": kind, "speaker": peer, "uid": label["uid"], "day": self.day,
                    "source": source.get("text"), "target": source.get("subject"), "verified": bool(label["label"]),
                    "fact": label["fact"], "change": round(self._trust(seat, self.seats[peer]) - before, 4),
                    **({"forgiveness": profile["forgiveness"]} if profile and not label["label"] else {})})

    def _actor_view(self, seat, living, legal, opening):
        private = self._observation(seat, "vote", legal[seat])
        who = self._id(seat)
        needs = self.contexts.get(who, {})
        profile = dict(needs.get("personality", {}))
        if profile and "effective_composure" in needs:
            profile["composure"] = needs["effective_composure"]
        return {"id": who, "day": self.day, "role": private["role"], "faction": private["faction"],
                **({"personality": profile, "shared_belief": SHARED_BELIEF} if profile else {}),
                **({"shared_baseline": needs["shared_baseline"]} if "shared_baseline" in needs else {}),
                "team": [self._id(s) for s in private["team"]],
                "checks": [(self._id(s), value) for s, value in private["checks"]],
                "living": [self._id(s) for s in living], "names": self.display_names,
                "votes": self._voting_record(), "reveals": self._revealed_roles(),
                "trust": {self._id(s): t for s, t in private["trust"].items()},
                "history": list(self.heard[who]), "intended_vote": opening, "mode": self.mode,
                "pressure": 0.0, "minutes_left": FLOOR_MINUTES,
                "energy": needs.get("energy", 65), "hunger": needs.get("hunger", 35),
                "prize_coins": needs.get("prize_coins", 0), "coins_short": needs.get("coins_short", 0),
                "fear": needs.get("fear", 0),
                "win_value": needs.get("win_value", 1), "loss_sensitivity": needs.get("loss_sensitivity", 1)}

    def _project_for_night(self, public):
        """Translate an audible claim into the existing night and voting policy's vocabulary."""
        statement = public.get("claim") or {}
        is_check = statement.get("kind") == "check"
        role = "detective" if is_check else statement.get("value") if statement.get("kind") == "role" else None
        subject = statement.get("subject") if is_check else public["subject"] if public["stance"] > 0 else None
        if not is_check and role is None and subject is None:
            return
        self.history.append({"type": "talk", "seat": self.seats[public["actor"]], "day": self.day,
                             "suspect": self.seats.get(subject), "claim": role,
                             "result": statement.get("value") if is_check else None})

    def _discussion(self, living, legal):
        self.cast = {}
        minutes = min(FLOOR_MINUTES, self._remaining() - BALLOT_MINUTES)
        end = self.clock + minutes
        views, beliefs, opening, saved = {}, {}, {}, {}
        for seat in living:
            who = self._id(seat)
            baseline = self._id(super()._target(seat, "vote", legal[seat]))
            views[who] = self._actor_view(seat, living, legal, baseline)
            listener = self.debaters.listeners[who]
            if self.audit_exchanges:
                saved[who] = listener.snapshot()
            beliefs[who] = listener.start_round(views[who], baseline, use_tells=self.use_tells)
            opening[who] = beliefs[who].intent
        turns = []
        review = {"day": self.day, "mode": self.mode, "opening": opening, "turns": turns,
                  "prior": [e for e in self.timeline if e["type"] in ("dawn", "death", "votes", "debate")]}
        self.rounds.append(review)
        agenda = list(opening)
        self._time_rng("debate-agenda").shuffle(agenda)
        floor_bids = {}
        if any("personality" in views[i] for i in agenda):
            for actor in agenda:
                view = views[actor]
                # Each villager bids from their own state. The clock arbitrates simultaneous requests.
                opportunity = self._time_rng("reach-floor", actor).random()
                profile = view.get("personality")
                assertion = profile["assertiveness"] / 100 if profile is not None else .5
                strain = mood(profile, view["hunger"], view["energy"])["strain"] if profile is not None else 0.
                bid = opportunity + 1.35 * assertion + .80 * strain * (assertion - .65)
                floor_bids[actor] = {"score": bid, "assertiveness": round(100 * assertion),
                                     "strain": strain, "opportunity": round(opportunity, 4)}
            agenda.sort(key=lambda i: floor_bids[i]["score"], reverse=True)
        prompt, next_actor, depth = None, None, 0
        rotation, reply_opportunities = list(agenda), {}
        while self.mode != "muted" and self.clock + 2 <= end:
            open_floor = next_actor is None
            if next_actor is None:
                if not agenda:
                    agenda = list(rotation)
                actor = agenda.pop(0)
                prompt, depth = reply_opportunities.pop(actor, None), 0
            else:
                actor = next_actor
            belief = beliefs[actor]
            recent = self.heard[actor]
            accusations = sum(e["day"] == self.day and e["subject"] == actor and e["stance"] > 0 for e in recent)
            uid = f"d{self.day}-{len(turns) + 1}"
            view = {**views[actor], "uid": uid, "intended_vote": belief.intent, "history": list(recent),
                    "pressure": min(1, 0.22 * accusations + (0.20 if prompt else 0)),
                    "minutes_left": end - self.clock, "prompt": prompt}
            public, private = self.debaters.speakers[actor].choose(view, self._time_rng("voice", actor, len(turns)))
            if actor in floor_bids and open_floor and prompt is None:
                private["floor_bid"] = floor_bids[actor]
            duration = 1 if public["move"] == "silence" else 2 + public["latency"]
            duration = min(duration, end - self.clock)
            self.clock += duration
            public = {**public, "start": self.clock - duration, "duration": duration,
                      "time": self.clock, "minutes_left": end - self.clock}
            self._event("debate", **{k: v for k, v in public.items() if k not in ("type", "day", "time")})
            receipts = []
            for listener_id, ear in beliefs.items():
                receipts.append(ear.hear(public))
                self.heard[listener_id].append(public)
                if listener_id != actor and public["move"] in ("accuse", "defend", "promise", "retract", "challenge"):
                    self.memory_events.setdefault(listener_id, []).append({
                        "kind": "heard_" + public["move"], "speaker": actor, "target": public["subject"],
                        "day": self.day, "uid": uid, "source": public["text"], "ref": public["ref"]})
            self._project_for_night(public)
            turns.append({"public": public, "private": private, "listeners": receipts})
            next_actor = None
            if self.mode == "interactive" and depth < 4 and public["move"] != "silence":
                target = public["to"]
                if public["move"] in ("question", "challenge"):
                    next_actor = target
                elif depth == 0 and target in beliefs:
                    next_actor = target
                elif prompt and prompt["move"] in ("question", "challenge") and depth < 3:
                    next_actor = prompt["actor"]
                if next_actor not in beliefs or next_actor == actor:
                    next_actor = None
                subject = public.get("subject")
                if (public["stance"] > 0 and not depth and subject in beliefs
                        and subject != actor and subject != next_actor):
                    if subject in agenda:
                        agenda.remove(subject)
                    agenda.insert(0, subject)
                    reply_opportunities[subject] = public
                prompt, depth = public, depth + 1
        # The posted ballot has the same time in the speeches and silence controls.
        self.clock = end
        self.cast = {i: b.intent for i, b in beliefs.items()}
        if self.audit_exchanges and turns:
            review["without_exchange"] = self._replay_without_exchange(views, saved, turns)

    def _replay_without_exchange(self, views, saved, turns):
        """Hold unrelated utterances fixed, removing a claim plus its linked replies."""
        chains = {}
        for turn in turns:
            line = turn["public"]
            chains[line["uid"]] = chains.get(line["ref"], line["uid"])
        result = {}
        for root in dict.fromkeys(chains.values()):
            alternatives = {}
            for who, view in views.items():
                listener = DebateListener(who, saved[who])
                belief = listener.start_round(view, view["intended_vote"], use_tells=self.use_tells)
                for turn in turns:
                    line = turn["public"]
                    if chains[line["uid"]] != root:
                        belief.hear(line)
                alternatives[who] = belief.intent
            result[root] = {"votes": alternatives, "eliminated": majority(alternatives)}
        return result

    def _target(self, seat, phase, legal, *, advice=None):
        if phase == "vote" and self.cast:
            target = self.cast[self._id(seat)]
            if target is not None and self.seats[target] not in legal:
                raise ValueError("Debate produced an illegal ballot")
            actual = self.seats.get(target)
            if seat in self.tactical:
                decision = self.tactical[seat].choices[-1]
                decision["opening_ballot"] = self._id(decision["action"])
                decision["action"] = actual
            return actual
        return super()._target(seat, phase, legal, advice=advice)

    def run(self, max_days):
        result = super().run(max_days)
        for who, outcome in result["rewards"].items():
            self.debaters.speakers[who].finish(outcome, learn=self.learn_debate)
        result.update(debate_rounds=self.rounds, debate_verifications=self.labels)
        return result
