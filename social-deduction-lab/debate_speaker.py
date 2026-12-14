"""Private, goal-directed speakers for the village meeting."""

from __future__ import annotations

from copy import deepcopy
from math import exp
from random import Random

from personality import SHARED_BELIEF, mood
from villager_humor import humor_style, meeting_quip


ROLES = ("citizen", "detective", "doctor", "mafioso", "godfather")


def _bound(value, lower=0.0, upper=1.0):
    return max(lower, min(upper, value))


class DebateSpeaker:
    """One person's voice, role comfort and learned move values across deals."""

    def __init__(self, identity, state=None):
        self.identity = identity
        self.voice_key = (state or {}).get("voice_key")
        personal = Random(f"night-ledger:voice:{identity if self.voice_key is None else self.voice_key}")
        self.comfort = {role: personal.uniform(0.08, 0.93) for role in ROLES}
        self.improv = personal.uniform(0.11, 0.9)
        self.outspoken = personal.uniform(0.12, 0.92)
        self.pace = personal.uniform(0.16, 0.71)
        self.matches = 0
        self.values = {}
        if state:
            if state["id"] != identity:
                raise ValueError("A speaker can only load its own experience")
            self.matches = int(state["matches"])
            self.values = deepcopy(state["values"])
        self._used = set()
        self._own_lines = {}

    def snapshot(self):
        state = {"id": self.identity, "matches": self.matches, "values": deepcopy(self.values)}
        if self.voice_key is not None:
            state["voice_key"] = self.voice_key
        return state

    def choose(self, obs, rng):
        if obs["id"] != self.identity:
            raise ValueError("The observation belongs to a different resident")
        return _Turn(self, obs, rng).choose()

    def finish(self, reward, learn=True):
        """Credit a used strategy once per context from this resident's own payoff."""
        updates = []
        if learn:
            self.matches += 1
            for context, strategy in sorted(self._used):
                row = self.values.setdefault(context, {})
                count, before = row.get(strategy, [0, 0.5])
                after = before + (reward - before) / (count + 1)
                row[strategy] = [count + 1, after]
                updates.append({"context": context, "strategy": strategy, "count": count + 1,
                                "before": before, "after": after, "reward": reward})
        self._used.clear()
        self._own_lines.clear()
        return updates


class _Turn:
    def __init__(self, speaker, obs, rng):
        self.voice, self.o, self.rng = speaker, obs, rng
        self.me = obs["id"]
        self.day = obs["day"]
        self.mafia = obs["faction"] == "mafia"
        self.team = set(obs["team"])
        self.living = [i for i in obs["living"] if i != self.me]
        self.history = obs["history"]
        self.by_id = {line["uid"]: line for line in self.history}
        self.prompt = obs.get("prompt") if obs["mode"] == "interactive" else None
        self.options = []
        self.votes = obs.get("votes", ())
        self.checks = list(obs.get("checks", ()))
        self.trust = obs.get("trust", {})
        self.comfort = speaker.comfort[obs["role"]]
        self.pressure = _bound(float(obs.get("pressure", 0)) + 0.16 * bool(self.prompt)
                               + 0.09 * (obs.get("minutes_left", 12) <= 4))
        self.profile = obs.get("personality")
        self.improv, self.outspoken = speaker.improv, speaker.outspoken
        self.lookback = 3
        if self.profile is not None:
            self.improv = self.profile["improvisation"] / 100
            self.outspoken = self.profile["assertiveness"] / 100
            self.mood = mood(self.profile, obs.get("hunger", 35), obs.get("energy", 65), self.pressure)
            self.lookback = max(1, 1 + round(5 * self.profile["attention"] / 100 - self.mood["strain"]))
        self.context = f"{obs['faction']}/{'reply' if self.prompt else 'floor'}"

    def name(self, identity):
        if identity is None:
            return "nobody"
        names = self.o["names"]
        return names.get(identity, names.get(str(identity), str(identity)))

    def select_peer(self, group):
        # Talk to a neighbor the speaker trusts, with room for other choices.
        return max(group, key=lambda who: self.trust.get(who, 0) + self.rng.uniform(-0.75, 0.75))

    def add(self, strategy, weight, move, line, subject, stance, intent, *,
            to=None, ref=None, claim=None, lie=False, evidence=None, known=(),
            objective=None, falsified=None):
        target, direction = objective or (subject, stance or 1)
        listener = to
        if listener is None or listener == self.me or (target == listener and direction == 1):
            peers = [i for i in self.living if i != target and i not in self.team]
            listener = self.select_peer(peers or self.living)
        recipient = to if to is not None else listener
        tone = None
        if self.profile is not None and strategy in ("press", "question_first", "ask_for_case", "evade"):
            tone = "blunt" if self.profile["tact"] / 100 - .55 * self.mood["strain"] < .43 else "considerate"
            name = self.name(subject)
            if strategy == "press":
                line = (f"{name} looks Mafia to me. Who's willing to put their name to a defense?"
                        if tone == "blunt" else f"I suspect {name}. Can someone who sees it differently give them a hearing?")
            elif strategy == "question_first":
                line = (f"{name}, give us a name before the room gives you one."
                        if tone == "blunt" else f"{name}, whose name is on your ballot right now? I'm listening.")
            elif strategy == "ask_for_case":
                line = (f"{name}, you put me up. One vote or one thing I said. Which was it?"
                        if tone == "blunt" else f"{name}, could you point to the vote or the remark that made you suspect me?")
            elif tone == "blunt":
                line = f"{self.name(recipient)}, you've had my turn and yours. Ask someone else."
            else:
                line = f"{self.name(recipient)}, could we hear another voice before I commit to that?"
        public = {"uid": self.o["uid"], "day": self.day, "actor": self.me,
                  "to": recipient, "subject": subject, "move": move, "text": line,
                  "ref": ref, "stance": stance, "claim": claim}
        if evidence:
            public["evidence"] = evidence
        private = {"lie": lie, "intent": intent, "listener": listener,
                   "objective": {"target": target, "direction": direction},
                   "knowledge": list(known), "strategy": strategy}
        if falsified is not None:
            private["falsified_ref"] = falsified
        played = [r for r in self.history if r["actor"] == self.me and r["day"] == self.day]
        repeat = sum(r["move"] == move and r["subject"] == subject and r.get("claim") == claim for r in played)
        verbatim = any(r["day"] == self.day and r["text"].removesuffix(" " + r.get("quip", "")) == line
                       for r in self.history)
        if self.profile is not None:
            # These terms are actor preferences. Keep them out of the public testimony.
            terms = {}
            force = self.outspoken - .5
            tact = self.profile["tact"] / 100
            strain = self.mood["strain"]
            if move == "silence":
                terms["wait for someone else"] = -1.9 * force + strain * (1 - self.outspoken)
            if move in ("accuse", "challenge"):
                terms["press the point"] = 1.15 * force + strain * (.25 + .85 * self.outspoken)
            if move in ("defend", "question", "retract"):
                terms["give a neighbor a hearing"] = .24 + (tact - .5) * .82 - .50 * strain
            if strategy in ("invent_check", "cover", "change_story", "cover_motive"):
                terms["confidence improvising"] = 1.2 * (self.improv - .5)
            if move == "dodge":
                terms["avoid the question"] = .57 * strain - .38 * tact
            weight += sum(terms.values())
            private["temperament"] = {
                "personality": dict(self.profile), "mood": dict(self.mood),
                "hunger": self.o.get("hunger", 35), "energy": self.o.get("energy", 65),
                "shared_belief": SHARED_BELIEF, "claims_considered_limit": self.lookback,
                "preference_terms": {k: round(v, 4) for k, v in terms.items()}}
            if tone is not None:
                private["temperament"]["tone"] = tone
        self.options.append((weight - 1.4 * repeat - 2.2 * verbatim, strategy, public, private))

    def vote_record(self, day, actor):
        for row in self.votes:
            if row["day"] == day:
                votes = row["votes"]
                if actor in votes or str(actor) in votes:
                    return True, votes.get(actor, votes.get(str(actor)))
        return False, None

    def checked(self, subject):
        return next((v for i, v in reversed(self.checks) if i == subject), None)

    def add_case(self):
        enemies = [i for i in self.living if i not in self.team]
        preferred = self.o.get("intended_vote")
        subject = preferred if preferred in (enemies if self.mafia else self.living) else self.rng.choice(enemies or self.living)
        name = self.name(subject)
        ally = next((i for i in self.living if i in self.team), None)
        self.add("commit", 1.12, "promise", f"I'll put my vote on {name}. Check the count against my word.",
                 subject, 1, f"Get another voter to join a public commitment against {name}.",
                 claim={"kind": "promise", "subject": self.me, "value": subject, "day": self.day},
                 known=[f"My current preferred ballot is {self.name(preferred)}."])
        self.add("press", 0.92, "accuse",
                 self.rng.choice([f"I think {name} is Mafia. Who has a reason to keep them?",
                                  f"My suspicion is that {name} drew Mafia. I'd like to hear someone make the other case."]),
                 subject, 1, f"Put {name} under public scrutiny.",
                 claim={"kind": "suspicion", "subject": subject, "value": "suspect"},
                 lie=self.mafia and subject not in self.team,
                 known=[f"My own current ballot preference is {self.name(preferred)}."]
                 + ([f"I know {name} is outside my Mafia team."] if self.mafia else []))
        if ally is not None:
            self.add("distance", 0.62 + 0.34 * self.pressure, "accuse",
                     f"{self.name(ally)} shouldn't get a pass from me. I'd hear the case against them.",
                     ally, 1, "Buy credibility by publicly distancing myself from my partner.",
                     claim={"kind": "suspicion", "subject": ally, "value": "suspect"},
                     known=[f"{self.name(ally)} is my teammate."])

        under_fire = [r for r in self.history if r.get("stance") == 1 and r.get("subject") in self.living
                      and r["actor"] != self.me and r["day"] == self.day]
        if under_fire and self.o["mode"] == "interactive":
            accusation = under_fire[-1]
            target = accusation["subject"]
            speaker = accusation["actor"]
            if self.mafia or self.checked(target) == "clear" or self.trust.get(target, 0) > 0:
                self.add("defend", 1.60, "defend",
                         f"{self.name(speaker)}, you named {self.name(target)}. Naming someone doesn't make a case. I'm keeping my vote off them.",
                         target, -1, f"Get a listener to withhold their vote against {self.name(target)}.",
                         to=speaker, ref=accusation["uid"],
                         known=[f"I heard {self.name(speaker)} put {self.name(target)} forward."],
                         claim={"kind": "suspicion", "subject": target, "value": "defend"})
        if self.o["role"] == "detective" and self.checks:
            for idx, (target, value) in enumerate(self.checks):
                if target not in self.living:
                    continue
                night = idx + 1 if len(self.checks) == self.day else None
                when = f"on night {night}" if night else "in one of my checks"
                statement = (f"I'm the Detective. {self.name(target)} read Mafia {when}."
                             if value == "mafia" else f"I checked {self.name(target)}. They read clear {when}. The Godfather could still read clear.")
                self.add("disclose", 2.48 if value == "mafia" else 1.49, "accuse" if value == "mafia" else "defend",
                         statement, target, 1 if value == "mafia" else -1,
                         f"Share my result so the listener reconsiders {self.name(target)}.",
                         claim={"kind": "check", "subject": target, "value": value, "day": night, "night": night},
                         known=[f"My own investigation of {self.name(target)} returned {value}."])
            self.add("conceal", 1.34 + 0.32 * self.pressure, "defend",
                     "I'd rather use what's on the record than ask anyone to show their role. Leave me off the ballot.",
                     self.me, -1, "Protect my identity as Detective and keep my investigation private.",
                     known=["I know my own Detective role and the results I have received."])
        if self.mafia:
            # Committing to a single check makes a story easier to defend later.
            target = subject
            fabricated = {"kind": "check", "subject": target, "value": "mafia", "day": self.day, "night": self.day}
            self.add("invent_check", 1.99 + 0.30 * self.improv, "accuse",
                     self.rng.choice([f"I'll take the risk and claim Detective. Night {self.day}, I checked {name}. The result was Mafia.",
                                      f"Put my name next to this. I checked {name} on night {self.day} and got Mafia."]),
                     target, 1, f"Have the listener treat an invented investigation of {name} as private evidence.",
                     claim=fabricated, lie=True, known=[f"I am the {self.o['role']}. I have no investigative ability.",
                                                        f"{name} is outside my Mafia team."])
            if ally is not None:
                self.add("cover", 1.01, "defend", f"I checked {self.name(ally)} on night {self.day}. Clear. Pick someone else.",
                         ally, -1, f"Draw a vote away from my teammate {self.name(ally)} with an invented check.",
                         claim={"kind": "check", "subject": ally, "value": "clear", "day": self.day, "night": self.day},
                         lie=True, known=[f"{self.name(ally)} is my Mafia partner. I cannot investigate."])
        return subject

    def add_ballot(self, target):
        if not self.votes:
            return
        day = self.votes[-1]["day"]
        exists, actual = self.vote_record(day, self.me)
        if not exists:
            return
        history = {"kind": "vote", "subject": self.me, "value": actual, "ballot_day": day, "day": day}
        fact = f"On day {day}, I voted for {self.name(actual)}." if actual is not None else f"I abstained on day {day}."
        self.add("cite_ballot", 1.20, "defend",
                 f"{fact} That's my vote on the record. Ask me about it before you put my name up.",
                 self.me, -1, "Build credibility by volunteering my own verifiable ballot.", claim=history, known=[fact])
        if self.mafia:
            self.add("cover_motive", 1.58, "defend",
                     f"{fact} I did it to get Town one vote closer to winning. I'd do it again.",
                     self.me, -1, "Use my real ballot to sell a false explanation of my allegiance.",
                     claim={"kind": "motive", "subject": self.me, "value": "help_town", "ballot_day": day},
                     evidence=history, lie=True, known=[fact, "My actual incentive is a Mafia victory."])
            claimed = target if target != actual else next((k for k in self.living if k != actual), None)
            if claimed is not None:
                self.add("revise_ballot", 1.77, "accuse",
                         f"My vote on day {day} was for {self.name(claimed)}. I've had my doubts about them since then.",
                         claimed, 1, f"Make my accusation of {self.name(claimed)} look consistent with yesterday.",
                         claim={**history, "value": claimed}, lie=True, known=[fact])

    def add_scrutiny(self, cited):
        if not cited or cited["actor"] == self.me or cited["actor"] not in self.living:
            return
        actor = cited["actor"]
        name = self.name(actor)
        c = cited.get("claim") or {}
        replies = {r["uid"]: r for r in self.history if r["ref"] == cited["uid"]}
        if any(r["move"] == "challenge" for r in replies.values()):
            return
        if any(r["actor"] == actor and r["move"] == "retract" and r["ref"] in replies for r in self.history):
            return
        if c.get("kind") == "vote":
            day = c["ballot_day"]
            exists, actual = self.vote_record(day, c["subject"])
            if exists and actual != c["value"]:
                actual_words = f"voted for {self.name(actual)}" if actual is not None else "abstained"
                self.add("fact_check", 4.55, "challenge",
                         f"{name}, the day {day} tally says {self.name(c['subject'])} {actual_words}. You just said {self.name(c['value'])}. Which part are you taking back?",
                         actor, 1, "Make the listener weigh this discrepancy against the speaker.",
                         to=actor, ref=cited["uid"],
                         evidence={"kind": "vote", "subject": c["subject"], "value": actual, "ballot_day": day, "day": day},
                         falsified=cited["uid"], known=[f"I saw the day {day} tally and heard the conflicting claim."])
                return
        if c.get("kind") == "check" and c.get("night") is not None:
            earlier = next((r for r in self.history if r["actor"] == actor and r["uid"] != cited["uid"]
                            and (r.get("claim") or {}).get("kind") == "check"
                            and r["claim"].get("night") == c["night"]
                            and (r["claim"]["subject"], r["claim"]["value"]) != (c["subject"], c["value"])), None)
            if earlier:
                first = earlier["claim"]
                self.add("compare_checks", 4.3, "challenge",
                         f"One check on night {c['night']}, {name}. First you gave {self.name(first['subject'])} as {first['value']}. Now it's {self.name(c['subject'])}, {c['value']}. Which account survives?",
                         actor, 1, "Flag two incompatible claims about the same night.",
                         to=actor, ref=cited["uid"], evidence={"kind": "conflicting_checks", "first": earlier["uid"], "second": cited["uid"]},
                         known=["I heard both reports. I do not know which is false."])
                return
        if any(row["ref"] == cited["uid"] and row["move"] in ("question", "challenge") for row in self.history):
            return
        target = self.name(cited.get("subject"))
        if cited["move"] == "answer":
            # A direct answer ends this thread unless it created a fresh discrepancy.
            # A corroborated answer is still the same witness, not an independent check.
            q = self.by_id.get(cited.get("ref"), {})
            original = self.by_id.get(q.get("ref"), {})
            if self.prompt and q.get("actor") == self.me and c.get("kind") == "check" and c == original.get("claim"):
                value = "Mafia" if c["value"] == "mafia" else "clear"
                self.add("acknowledge", 2.33, "answer",
                         f"Same night, same name, same result. I'll put {name}'s report of {target} reading {value} on the record once.",
                         actor, -1, "Acknowledge the consistent answer without counting it as a second witness.",
                         to=actor, ref=cited["uid"], known=["I heard the original report and its repetition under questioning."])
            elif self.prompt and q.get("actor") == self.me and c.get("kind") == "suspicion":
                self.add("acknowledge", 2.18, "answer",
                         f"I'll give you that, {name}. You've called it a hunch. Nobody should turn it into a Detective report.",
                         c["subject"], -1, "Keep a tentative suspicion from acquiring the weight of a private check.",
                         to=actor, ref=cited["uid"], known=[f"I heard {name} describe their suspicion as a read."])
            return
        if cited["move"] in ("retract", "silence"):
            return
        if c.get("kind") == "check":
            line = self.rng.choice([f"{name}, before we vote on that check, tell me the night, the name, and what came back.",
                                    f"{name}, did you check {target} yourself? Which night and which result?"])
        elif c.get("kind") == "vote":
            line = f"{name}, I can look up a ballot. Why did you make that vote?"
        elif cited["move"] == "dodge":
            original_question = self.by_id.get(cited.get("ref"), {})
            source = self.by_id.get(original_question.get("ref"), {})
            if not self.prompt or not source or not source.get("claim"):
                return
            if source["claim"]["kind"] == "check":
                line = f"{name}, I asked about the check on {self.name(source['claim']['subject'])}. Did you actually investigate that person?"
            else:
                line = f"{name}, we're still talking about your statement on {self.name(source['subject'])}. Will you stand by it on the ballot?"
        elif cited["subject"] == actor or cited["move"] == "defend":
            if c.get("kind") == "motive":
                line = f"{name}, I can see who you voted for on day {c['ballot_day']}. How does that tell us whose side you're on?"
            else:
                return
        else:
            line = self.rng.choice([f"{name}, you singled out {target}. What actually put that name on your list?",
                                    f"{name}, what did you see yourself that makes you say that about {target}?"])
        self.add("ask_basis", 2.44, "question", line, actor, 0,
                 "Ask the speaker to put a checkable reason on the record.", to=actor, ref=cited["uid"],
                 known=[f"I heard {name} say: {cited['text']}"])

    def add_reply(self):
        p = self.prompt
        questioner = p["actor"]
        source = self.by_id.get(p.get("ref"))
        if source and source["actor"] != self.me:
            source = None
        origin = (self.voice._own_lines.get(source["uid"]) if source else None) or {}
        prior = (source.get("claim") or {}) if source else {}
        source_lie = bool(origin.get("lie")) or (self.mafia and prior.get("kind") == "check")
        reference = p["uid"]
        if p["move"] == "challenge" and source and p.get("evidence", {}).get("kind") == "vote":
            evidence = p["evidence"]
            exists, actual = self.vote_record(evidence["ballot_day"], self.me)
            if exists and prior.get("kind") == "vote" and actual != prior["value"]:
                day = evidence["ballot_day"]
                words = f"I voted for {self.name(actual)}" if actual is not None else "I abstained"
                self.add("concede", 3.44, "retract",
                         f"You're right. {words} on day {day}. I take back what I said about my ballot.",
                         self.me, -1, "Concede the checkable error to salvage my credibility.",
                         to=questioner, ref=reference, falsified=source["uid"], evidence=evidence,
                         known=[f"I can see my own ballot in the public day {day} tally."])
        if prior.get("kind") == "check":
            subject, value, night = prior["subject"], prior["value"], prior.get("night")
            when = f"Night {night}." if night is not None else "I won't guess the date."
            report = "Mafia" if value == "mafia" else "clear"
            self.add("stand_by", 2.8 + (0.7 * self.improv if source_lie else 0.45), "answer",
                     f"{when} {self.name(subject)} was the name. The result I got was {report}. Write that down before we vote.",
                     subject, 1 if value == "mafia" else -1, "Hold the listener to the same named result under questioning.",
                     to=questioner, ref=reference, claim=dict(prior), lie=source_lie,
                     known=[f"My earlier statement was: {source['text']}",
                            "I invented that investigation." if source_lie else "I have that result in my own checks."])
            if source_lie and night is not None:
                self.add("change_story", 1.65 + (1 - self.comfort) * self.pressure, "answer",
                         f"Night {night}. {self.name(subject)}, yes. I said the result backwards. It was {'clear' if value == 'mafia' else 'mafia'}.",
                         subject, -1 if value == "mafia" else 1, "Change my invented account to escape the current line of questioning.",
                         to=questioner, ref=reference, claim={**prior, "value": "clear" if value == "mafia" else "mafia"},
                         lie=True, known=["I cannot investigate. The earlier claim was invented."])
                self.add("own_bluff", 1.68 + 1.1 * self.pressure * (1 - self.comfort), "retract",
                         f"No. I didn't check {self.name(subject)}. I wanted to see who would pile on. Strike the check from the record.",
                         self.me, 1, "Abandon the invented check before a listener commits to it.",
                         to=questioner, ref=reference, falsified=source["uid"],
                         objective=(subject, -1 if value == "mafia" else 1),
                         known=["I did not perform the investigation I claimed."])
        elif prior.get("kind") == "vote":
            self.add("stand_by", 2.52 if not p.get("evidence") else 1.28, "answer",
                     f"I said {self.name(prior['value'])} on day {prior['ballot_day']}. That's the ballot I remember.",
                     source["subject"], source["stance"], "Stand by the ballot I described.",
                     to=questioner, ref=reference, claim=dict(prior), lie=source_lie,
                     known=[f"I previously said: {source['text']}"])
        else:
            accused = (source or p).get("subject")
            if not source:
                accused = self.o.get("intended_vote")
            if accused is not None and accused != self.me and accused in self.living:
                ballot = self.votes[-1] if self.votes else None
                exists, name_on_ballot = self.vote_record(ballot["day"], accused) if ballot else (False, None)
                claimed_role = self.o.get("reveals", {}).get(name_on_ballot)
                basis = f"I suspect {self.name(accused)} of being Mafia. Treat it as my hunch."
                facts = [f"My current vote preference is {self.name(self.o.get('intended_vote'))}."]
                if exists and name_on_ballot is not None and claimed_role:
                    basis = (f"Day {ballot['day']}, {self.name(accused)} voted for {self.name(name_on_ballot)}. "
                             f"We saw {self.name(name_on_ballot)} turn over {claimed_role}. That's a ballot everyone here can check.")
                    facts.append(basis)
                self.add("separate_read", 2.68, "answer",
                         basis,
                         accused, 1, "Ask the listener to consider my read without giving it an investigator's authority.",
                         to=questioner, ref=reference, claim={"kind": "suspicion", "subject": accused, "value": "suspect"},
                         lie=self.mafia and accused not in self.team and not claimed_role, known=facts)
            self.add("answer_plainly", 2.40, "answer",
                     "I'm playing for Town. You can hold me to what I vote when this meeting closes.",
                     self.me, -1, "Keep the listener from treating pressure on me as evidence of guilt.",
                     to=questioner, ref=reference, lie=self.mafia,
                     known=[f"My own faction is {self.o['faction']}."])
            if source and source["stance"] == 1:
                self.add("reconsider", 1.58, "retract",
                         f"I'll take back my accusation of {self.name(source['subject'])}. What I heard isn't enough for my vote.",
                         source["subject"], -1, "Withdraw my earlier accusation before it hardens into a majority.",
                         to=questioner, ref=reference, known=[f"I previously said: {source['text']}"])
        self.add("evade", 1.65 + 0.85 * self.pressure * (1 - self.comfort), "dodge",
                 self.rng.choice(["You can keep asking me. I'd like to hear somebody else commit before I say more.",
                                  "I'm not giving you another name while everyone else gets to sit quietly."]),
                 self.me, -1, "Avoid committing to a detail that can be used against me.",
                 to=questioner, ref=reference, known=[f"{self.name(questioner)} addressed me directly."])

    def choose(self):
        if self.prompt and self.prompt["to"] == self.me and self.prompt["move"] in ("question", "challenge"):
            self.add_reply()
        else:
            target = self.add_case()
            self.add_ballot(target)
            if self.o["mode"] == "interactive":
                heard = [r for r in self.history if r["actor"] != self.me and r["actor"] in self.living
                         and r["move"] not in ("silence", "question", "challenge")]
                cited = self.prompt if self.prompt and self.prompt["actor"] != self.me else None
                if cited:
                    self.add_scrutiny(cited)
                    if cited["subject"] == self.me and cited["stance"] > 0:
                        actor = cited["actor"]
                        claim = cited.get("claim") or {}
                        if claim.get("kind") == "check":
                            self.add("counterclaim", 3.05, "defend",
                                     f"{self.name(actor)}, you say I read Mafia. I drew a town role. One of us is staking this ballot on a false claim.",
                                     self.me, -1, "Make the other voters weigh the report against my account of my role.",
                                     to=actor, ref=cited["uid"], lie=self.mafia, known=[f"I heard {self.name(actor)} report my result as Mafia."])
                        else:
                            self.add("ask_for_case", 2.78, "question",
                                     f"{self.name(actor)}, you're putting me up. Name one vote or one thing I said that made it me.",
                                     actor, 0, "Make my accuser provide a reason others can verify.",
                                     to=actor, ref=cited["uid"], objective=(self.me, -1))
                else:
                    for remark in heard[-self.lookback:]:
                        self.add_scrutiny(remark)
                if not heard and not cited:
                    self.add("question_first", 1.16, "question",
                             f"{self.name(target)}, before everyone starts agreeing with each other, whose name would you put on the ballot?",
                             target, 0, "Elicit a commitment before the room settles on a name.", to=target)
        exhaustion = 1 - self.o.get("energy", 65) / 100
        stakes = min(1, (self.o.get("prize_coins", 0) + min(self.o.get("coins_short", 0), 12)) / 44)
        reserve = 0.74 * exhaustion + 0.24 * self.o.get("hunger", 40) / 100 - 0.53 * stakes
        reserve -= 0.20 * self.o.get("fear", 0) * self.pressure
        self.add("hold", 0.65 - 0.56 * self.outspoken + reserve, "silence", "Lets the floor pass.",
                 self.me, 0, "Avoid exposing my position while I listen for stronger evidence.",
                 ref=self.prompt["uid"] if self.prompt else None, objective=(self.me, -1))
        values = self.voice.values.get(self.context, {})
        scores = []
        for priority, strategy, public, private in self.options:
            count, mean = values.get(strategy, (0, 0.5))
            learned = (mean - 0.5) * count / (count + 3)
            scores.append(priority + 1.32 * learned + 0.15 / (1 + count)**0.5)
        maximum = max(scores)
        selected = self.rng.choices(range(len(scores)), [exp((v - maximum) / 0.58) for v in scores], k=1)[0]
        _, strategy, public, private = self.options[selected]
        self.voice._used.add((self.context, strategy))
        self.voice._own_lines[public["uid"]] = {"lie": private["lie"]}
        # Public speaking style varies even for an honest, unchallenged person.
        strain = 0.50 * self.pressure + 0.32 * (1 - self.comfort)
        strain += 0.12 * (1 - self.o.get("energy", 65) / 100)
        strain += 0.34 * private["lie"] * (1 - self.improv)
        if self.profile is not None:
            strain += .42 * self.mood["strain"]
            private["temperament"]["choice_probability"] = round(
                1 / sum(exp((s - scores[selected]) / .58) for s in scores), 4)
            style = humor_style(self.me, self.o["names"])
            private["temperament"]["humor_style"] = style
            quip = meeting_quip(style, self.profile.get("humor", 62), public, self.history,
                                self.mood["strain"], self.o.get("minutes_left", 12))
            if quip:
                public["quip"] = quip
                public["text"] += " " + quip
        beats = self.voice.pace + strain + self.rng.uniform(-0.9, 0.85)
        public["latency"] = min(2, max(0, round(beats)))
        concrete = 0.77 if (public.get("claim") or {}).get("kind") in ("vote", "check") or public.get("evidence") else 0.58
        public["specificity"] = round(_bound(concrete - 0.27 * strain + self.rng.uniform(-0.39, 0.39)), 3)
        private["role_comfort"] = round(self.comfort, 3)
        private["pressure"] = round(self.pressure, 3)
        private["knowledge"] = [f"My role is {self.o['role']}.", *private["knowledge"]]
        return public, private
