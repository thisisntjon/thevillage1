"""An individual listener's ballot, evidence and learned reading of familiar speakers."""

from collections import Counter
from copy import deepcopy
from math import exp, log
from random import Random


_MAFIA = {"mafioso", "godfather"}
_PRIOR = {"vote": .77, "promise": .65, "check": .54, "role": .56,
          "accuse": .30, "defend": .70}


def _get(mapping, key, default=None):
    return mapping.get(key, mapping.get(str(key), default))


def _record_score(target, votes, reveals):
    """Only the published ballots against identities whose role was revealed."""
    score = 0.0
    for ballot in votes:
        choice = _get(ballot["votes"], target)
        role = _get(reveals, choice) if choice is not None else None
        if role:
            score += -.46 if role in _MAFIA else .24
    return max(-1.4, min(1.4, score))


def _fact_kind(claim):
    kind = claim.get("kind")
    if kind == "suspicion":
        return {"suspect": "accuse", "defend": "defend"}.get(claim.get("value"))
    return kind if kind in _PRIOR else None


def _verified(claim, speaker, votes, reveals):
    """Return a public, objective proposition. An untested claim stays unknown."""
    kind = _fact_kind(claim)
    target = claim.get("subject")
    value = claim.get("value")
    if kind in ("vote", "promise"):
        day = claim.get("ballot_day", claim.get("day"))
        for ballot in votes:
            cast = ballot["votes"]
            if ballot["day"] == day and (target in cast or str(target) in cast):
                return _get(cast, target) == value, "the published ballot matches the stated vote"
    elif kind == "check":
        role = _get(reveals, speaker)
        if role is not None:
            return role == "detective", "the speaker held the Detective role"
    elif kind in ("accuse", "defend", "role"):
        role = _get(reveals, target)
        if role is not None:
            if kind == "role":
                if value in _MAFIA and role in _MAFIA:
                    return None  # A promoted Mafia role can differ from the revealed original.
                return role == value, "the claimed role matches the revealed role"
            return (role in _MAFIA) == (kind == "accuse"), "the stated suspicion matches the revealed faction"
    return None


def _clip_probability(p):
    return max(.025, min(.975, p))


def _odds_update(p, shift):
    return _clip_probability(1 / (1 + exp(-(log(p / (1 - p)) + shift))))


class DebateListener:
    """Persist one observer's publicly checked claims, indexed by familiar speaker."""

    def __init__(self, identity, state=None):
        self.identity = int(identity)
        profile = {} if state is None else deepcopy(state)
        if int(profile.get("identity", identity)) != self.identity:
            raise ValueError("A listener needs its own profile")
        self.peers = profile.get("peers", {})
        self.new_match()

    def new_match(self):
        # An old role or ballot never verifies a new claim in another match.
        self.pending = {}
        self.heard = set()

    def snapshot(self):
        return {"identity": self.identity, "peers": deepcopy(self.peers)}

    def start_round(self, obs, opening_vote, *, use_tells=True):
        if obs["id"] != self.identity:
            raise ValueError("A listener needs its own observation")
        return BallotBelief(self, obs, opening_vote, use_tells)

    def _peer(self, speaker):
        return self.peers.setdefault(str(speaker), {"heard": 0, "lag": 0., "specificity": 0., "kinds": {}})

    def predict(self, event, obs, use_tells):
        speaker, claim = event["actor"], event.get("claim") or {}
        kind = _fact_kind(claim)
        peer = self._peer(speaker)
        lag, specificity = event.get("latency", 0), event.get("specificity", .6)
        # Compare delivery to this neighbor's own past utterances, including those
        # that were never verifiable. Derive bins BEFORE adding today's utterance.
        mean_lag = (2 + peer["lag"]) / (4 + peer["heard"])
        mean_specific = (2.5 + peer["specificity"]) / (4 + peer["heard"])
        cue = f"{int(lag > mean_lag + .35)}{int(specificity < mean_specific - .10)}"
        prior = _PRIOR.get(kind, .55)
        stats = peer["kinds"].get(kind, {})
        hits, total = stats.get("hits", 0), stats.get("n", 0)
        accuracy = (4 * prior + hits) / (4 + total)
        trusted = _get(obs.get("trust", {}), speaker, 0.)
        record = _record_score(speaker, obs["votes"], obs["reveals"])
        voting = _odds_update(prior, -.48 * record)
        plain = _odds_update(accuracy, .51 * trusted - .48 * record)
        # Dirichlet smoothing over four possible cue patterns. With no labels
        # these likelihoods are identical. Either direction can be learned.
        cue_hits, cue_n = stats.get("cues", {}).get(cue, (0, 0))
        lr = ((cue_hits + 1) / (hits + 4)) / ((cue_n - cue_hits + 1) / (total - hits + 4))
        shift = min(1.5, max(-1.5, log(lr))) * total / (total + 9)
        augmented = _odds_update(plain, shift) if total else plain
        known = _verified(claim, speaker, obs["votes"], obs["reveals"])
        if known is not None:
            # A publicly checkable vote has priority over interpreting delivery.
            voting = plain = augmented = .975 if known[0] else .025
        row = {"uid": event["uid"], "day": event["day"], "listener": self.identity, "speaker": speaker,
               "kind": kind, "claim": dict(claim), "cue": cue, "p_voting": voting, "p_plain": plain,
               "p_tells": augmented, "known_at_speech": known is not None}
        key = (event["day"], event["uid"])
        if key not in self.heard:
            self.heard.add(key)
            peer["heard"] += 1
            peer["lag"] += lag
            peer["specificity"] += specificity
            if kind is not None:
                self.pending[key] = row
        probability = augmented if use_tells else plain
        assessment = {"kind": kind, "prior": prior, "verified_hits": hits, "verified_count": total,
                      "trust": trusted, "voting_log_odds_shift": -.48 * record, "p_voting": voting,
                      "p_plain": plain, "p_tells": augmented, "used_probability": probability,
                      "tells_enabled": use_tells, "similar_delivery_hits": cue_hits,
                      "similar_delivery_count": cue_n, "known_at_speech": known is not None,
                      "weighted_by_probability": False, "previous_endorsements": 0}
        return probability, row, known, assessment

    def verify(self, votes, reveals):
        """Score previously issued predictions using only newly witnessed public facts."""
        answers = []
        for key, row in tuple(self.pending.items()):
            actual = _verified(row["claim"], row["speaker"], votes, reveals)
            if actual is None:
                continue
            true, fact = actual
            kinds = self._peer(row["speaker"])["kinds"]
            stats = kinds.setdefault(row["kind"], {"hits": 0, "n": 0, "cues": {}})
            stats["hits"] += int(true)
            stats["n"] += 1
            hits, n = stats["cues"].get(row["cue"], (0, 0))
            stats["cues"][row["cue"]] = [hits + int(true), n + 1]
            answers.append({k: v for k, v in row.items() if k not in ("claim", "cue")} |
                           {"label": int(true), "fact": fact})
            del self.pending[key]
        return answers


class BallotBelief:
    """One meeting's ballot. Every delta comes from one heard, public utterance."""

    def __init__(self, learner, obs, opening, use_tells):
        self.learner, self.obs, self.use_tells = learner, obs, use_tells
        self.me = obs["id"]
        self.profile = obs.get("personality")
        self.mafia = obs["faction"] == "mafia"
        self.traits = Random(f"ledger-listener:{self.me}").uniform(.84, 1.19)
        self.heard = {row["uid"]: row for row in obs.get("history", ()) if "uid" in row}
        self.applied = {}
        self.endorsements = Counter()
        self.scores = {}
        checks = dict(obs.get("checks", ()))
        for candidate in sorted(obs["living"]):
            if candidate == self.me:
                continue
            score = _record_score(candidate, obs["votes"], obs["reveals"])
            trust = _get(obs.get("trust", {}), candidate, 0.)
            score -= .34 * trust
            if not self.mafia:
                score += {"mafia": 2.8, "clear": -1.2}.get(checks.get(candidate), 0.)
            elif candidate in obs.get("team", ()):
                score -= 2.35
            self.scores[candidate] = score
        self.scores[None] = -.06
        if opening not in self.scores:
            raise ValueError("Opening ballot is not a legal choice")
        # Start from the existing trained villager's preference, including
        # abstention. The private margin varies with personal confidence.
        self.scores[opening] = max(self.scores.values()) + .23 * self.traits

    @property
    def intent(self):
        return max(self.scores, key=self.scores.get)

    def _name(self, identity):
        return str(_get(self.obs.get("names", {}), identity, "the speaker"))

    def _evidence_reason(self, who, event, assessment):
        """Describe the same pre-utterance estimate that set this line's weight."""
        name = self._name(who)
        kind = assessment["kind"]
        if kind == "vote" and assessment["known_at_speech"]:
            claim = event["claim"]
            target = claim["value"]
            voted = f"voted for {self._name(target)}" if target is not None else "abstained"
            day = claim.get("ballot_day", claim.get("day"))
            return f"I checked the day {day} tally. {self._name(claim['subject'])} {voted}."
        total, hits = assessment["verified_count"], assessment["verified_hits"]
        histories = {
            "check": f"{name} held the Detective role in {hits} of the {total} earlier check claims I could verify.",
            "role": f"I saw {hits} of {name}'s {total} earlier role claims confirmed by a reveal.",
            "accuse": f"Of {total} earlier accusations I checked from {name}, {hits} pointed to Mafia.",
            "defend": f"Of {total} earlier defenses I checked from {name}, {hits} backed Town.",
            "promise": f"I saw {name} keep {hits} of {total} earlier voting promises.",
        }
        estimates = {"check": f"the chance {name} held the Detective role",
                     "role": f"the chance {name} held the claimed role",
                     "promise": f"the chance {name} would keep this promise",
                     "accuse": f"the chance that {name}'s accusation was correct",
                     "defend": f"the chance that {name}'s defense was correct"}
        label = estimates.get(kind, "the weight of this argument")
        if total and kind in histories:
            history = histories[kind]
        else:
            history = (f"I have no earlier claims like this from {name} that I could verify."
                       if kind else f"My starting weight for that argument is {assessment['prior']:.0%}.")
        plain, used = assessment["p_plain"], assessment["used_probability"]
        if assessment["tells_enabled"] and abs(used - plain) >= .015:
            return f"{history} {name}'s delivery moved my estimate of {label} from {plain:.0%} to {used:.0%}."
        return f"{history} I put {label} at {used:.0%}."

    def _contradiction(self, event):
        evidence = event.get("evidence") or {}
        cited = self.heard.get(event.get("ref"))
        if cited is None:
            return None
        if evidence.get("kind") == "vote":
            claim = cited.get("claim") or {}
            if claim.get("kind") not in ("vote", "promise"):
                return None
            if claim.get("subject") != evidence.get("subject"):
                return None
            day = claim.get("ballot_day", claim.get("day"))
            if day != evidence.get("ballot_day", evidence.get("day")):
                return None
            actual = _verified(claim, cited["actor"], self.obs["votes"], self.obs["reveals"])
            supporting = _verified(evidence, event["actor"], self.obs["votes"], self.obs["reveals"])
            if actual and not actual[0] and supporting and supporting[0]:
                return cited, "the recorded ballot contradicts the earlier claim"
        if evidence.get("kind") == "conflicting_checks":
            first = self.heard.get(evidence.get("first"))
            second = self.heard.get(evidence.get("second"))
            if first and second and first["actor"] == second["actor"] == cited["actor"]:
                a, b = first.get("claim") or {}, second.get("claim") or {}
                night = a.get("night", a.get("day"))
                if (a.get("kind") == b.get("kind") == "check" and night is not None and
                        night == b.get("night", b.get("day")) and
                        (a.get("subject"), a.get("value")) != (b.get("subject"), b.get("value"))):
                    return cited, "the same speaker gave incompatible checks for one night"
        return None

    def hear(self, event):
        prior = self.intent
        who, subject = event["actor"], event.get("subject")
        old_subject = self.scores.get(subject) if subject is not None else None
        self.heard[event["uid"]] = event
        deltas = Counter()
        result = {"uid": event["uid"], "listener": self.me, "before": prior,
                  "interpretation": "strategic vote" if self.mafia else "suspicion",
                  "subject_before": old_subject, "verified_contradiction": False, "believed": False,
                  "p_voting": None, "p_plain": None, "p_tells": None, "assessment": None}
        reason = "This was my own turn."
        if who != self.me:
            prob, prediction, known, assessment = self.learner.predict(event, self.obs, self.use_tells)
            result.update(p_voting=prediction["p_voting"], p_plain=prediction["p_plain"], p_tells=prediction["p_tells"])
            result["assessment"] = assessment
            move = event["move"]
            stance = event.get("stance", 0)
            claim = event.get("claim") or {}
            conflict = self._contradiction(event)
            reason = "I am waiting for an answer."
            if conflict:
                earlier, reason = conflict
                speaker = earlier["actor"]
                # Discount only what this listener actually took from the cited
                # remark; apply fresh evidence about the person making it.
                old_support = self.applied.pop(earlier["uid"], {})
                for candidate, change in old_support.items():
                    deltas[candidate] -= .85 * change
                weight = 1.24 * self.traits
                reason = f"I heard {self._name(speaker)} say it, and {reason}."
                if self.profile is not None:
                    attention = self.profile["attention"]
                    weight *= .62 + .008 * attention
                    reason += f" My attention ({attention}/100) put {weight:.2f} suspicion on the speaker for that mismatch."
                deltas[speaker] += weight
                result.update(verified_contradiction=True, believed=True)
            elif move == "challenge" and event.get("evidence"):
                reason = "I could not match that challenge to both a remark and a record I witnessed."
            elif move == "retract":
                ref = self.heard.get(event.get("ref")) or {}
                source = ref if ref.get("actor") == who else self.heard.get(ref.get("ref"), {})
                if source.get("actor") == who:
                    for candidate, change in self.applied.pop(source["uid"], {}).items():
                        deltas[candidate] -= change
                    penalty = .62 * self.traits
                    reason = f"{self._name(who)} withdrew the claim I heard."
                    if self.profile is not None:
                        forgiveness = self.profile["forgiveness"]
                        penalty *= 1.5 - .012 * forgiveness
                        reason += f" My forgiveness ({forgiveness}/100) left a {penalty:.2f} penalty for the withdrawal."
                    deltas[who] += penalty
                else:
                    reason = f"I heard the withdrawal from {self._name(who)}, but missed its original claim."
            elif known and not known[0]:
                deltas[who] += .80 * self.traits
                reason = f"I could check what {self._name(who)} said against the public record. It did not match."
            elif (claim.get("kind") == "check" and
                  (self.obs["role"] == "detective" or
                   (claim.get("subject") == self.me and claim.get("value") == "mafia" and not self.mafia))):
                deltas[who] += 1.65 * self.traits
                reason = ("I have the only Detective role, so that investigation was invented."
                          if self.obs["role"] == "detective" else
                          "I know my own Town role. A real check on me could not have returned Mafia.")
            elif move == "dodge":
                if event.get("ref") in self.heard:
                    deltas[who] += .21 * self.traits
                    reason = f"{self._name(who)} left a direct question unanswered."
            elif stance and subject in self.scores:
                kind = claim.get("kind")
                # Evidence for guilt is amplified when an accusation exceeds
                # its ordinary base rate. A defense has a higher prior.
                threshold = .17 if stance > 0 else .35
                strength = (prob - threshold) * (1.65 if kind == "check" else 1.25)
                repeating = self.endorsements[(who, subject, stance)]
                self.endorsements[(who, subject, stance)] += 1
                assessment["previous_endorsements"] = repeating
                strength *= self.traits / (1 + repeating)
                contradicts_knowledge = ((self.mafia and (subject in self.obs["team"]) != (stance > 0)) or
                                         (not self.mafia and dict(self.obs.get("checks", ())).get(subject) == "mafia" and stance < 0))
                assessment["weighted_by_probability"] = self.mafia or not contradicts_knowledge
                if self.mafia:
                    # Mafia know factions; attention can help build a coalition,
                    # including against a teammate, without changing known facts.
                    strength *= .54 if subject not in self.obs["team"] else .21
                    reason = f"{self._name(who)}'s position changed how viable this ballot looked."
                elif contradicts_knowledge:
                    strength = -.42
                    reason = "The defense clashes with my own positive Detective check."
                else:
                    reason = self._evidence_reason(who, event, assessment)
                if repeating and not contradicts_knowledge:
                    reason += f" I gave this repeat {1 / (1 + repeating):.0%} of the usual weight."
                deltas[subject] += stance * strength
                result["believed"] = strength > 0 and not contradicts_knowledge and not self.mafia
            elif move == "answer" and known and known[0]:
                deltas[who] -= .17 * self.traits
                result["believed"] = True
                reason = f"{self._name(who)}'s answer matches the public ballot."

        effective = {i: d for i, d in deltas.items() if i in self.scores and d}
        for candidate, delta in effective.items():
            self.scores[candidate] += delta
        self.applied[event["uid"]] = effective
        return {**result, "after": self.intent, "changed": prior != self.intent, "reason": reason,
                "deltas": effective, "subject_after": self.scores.get(subject) if subject is not None else None}
