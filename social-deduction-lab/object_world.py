"""Physical custody and private interpretations of objects at a village table."""

from collections import Counter
from copy import deepcopy
from math import isfinite, sqrt

from personality import SHARED_BELIEF


DEFAULT_GAIN = 1.0
G = 9.81
FAMILIARITY = 0.65
COMPOSURE_LIMIT = 12.0
HALF_LIFE_MINUTES = 720


def shared_baseline():
    """Common prior for every villager. Each call returns an independent view."""
    return {
        "belief": SHARED_BELIEF,
        "body": {"appearance": "Similar human builds and everyday village dress.",
                 "recognition": "Everyone can recognize the other seven villagers at the table."},
        "physics": {"gravity_m_s2": G, "unsupported_destination": "floor",
                    "support": "A plate supports a roll. A released roll falls to the floor."},
        "social": {"familiarity": FAMILIARITY,
                   "description": "Everyone starts as a familiar neighbor. Past gifts are remembered by the pair."},
    }


def _number(value, name, low, high):
    if type(value) not in (float, int) or not isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be a finite number between {low} and {high}")
    return value


def _resident(actor):
    if type(actor) is not int or actor not in range(8):
        raise ValueError("Expected one of the eight village residents")


def _goal(selected):
    memory = selected.get("witnessed") or {}
    if selected["choice"] == "keep":
        goal = "Keep food for myself"
    elif memory.get("type") == "breakfast_gift":
        goal = "Return a favor"
    elif selected.get("terms", {}).get("memory", 0) > 0:
        goal = {"heard_defend": "Thank a neighbor who defended me",
                "promise_kept": "Acknowledge a kept promise",
                "promise_broken": "Make peace after a disagreement",
                "heard_accuse": "Make peace after a disagreement"}.get(memory.get("kind"), "Share my meal")
    else:
        goal = "Share my meal"
    return {"goal": goal, "reason": selected["reason"], "source_uid": memory.get("uid")}


class ObjectWorld:
    """The village supplies who is physically present; the ledger enforces custody."""

    def __init__(self, response_gain=DEFAULT_GAIN):
        self.response_gain = _number(response_gain, "Response gain", 0, 2)
        self.objects = {}
        self.interactions = []
        self.tables = {}
        self.gifts = Counter()
        self.support = {}
        self.last_minute = 0

    def _clock(self, minute):
        if type(minute) is not int or minute < self.last_minute:
            raise ValueError("Object events must follow the village clock")

    def _table(self, day, actor, place):
        _resident(actor)
        table = self.tables.get(day)
        if table is None or actor not in table["present"] or table["place"] != place:
            raise ValueError("This villager must be at the table with the roll")
        return table

    def _record(self, obj, minute, action, actor, recipient=None, *, intent=None, perception=None, **physics):
        public = {k: obj[k] for k in ("object_id", "kind", "day", "place", "holder", "support", "state")}
        if "anchor" in obj:
            public.update(anchor=obj["anchor"], day=minute // 1440 + 1)
        public.update(minute=minute, action=action, actor=actor, recipient=recipient, **physics)
        receipt = {"public": public, "intent": intent, "perception": perception}
        self.interactions.append(receipt)
        self.last_minute = minute
        return receipt

    def serve(self, day, minute, diners, place="tavern"):
        self._clock(minute)
        diners = tuple(diners)
        for actor in diners:
            _resident(actor)
        if type(day) is not int or day < 1 or day in self.tables or len(set(diners)) != len(diners):
            raise ValueError("Serve exactly one roll per diner at each day's breakfast")
        if not isinstance(place, str) or not place:
            raise ValueError("The breakfast table needs a place")
        ids = {actor: f"roll-{day}-{actor}" for actor in diners}
        # Decisions at one table are simultaneous. Earlier gifts in this service
        # cannot become evidence of indebtedness between two other choices.
        self.tables[day] = {"present": set(diners), "place": place, "ids": ids.copy(), "prior_gifts": self.gifts.copy()}
        self.last_minute = minute
        for actor, object_id in ids.items():
            obj = {"object_id": object_id, "kind": "roll", "day": day, "origin": actor, "holder": actor,
                   "place": place, "support": "plate", "state": "served"}
            self.objects[object_id] = obj
            self._record(obj, minute, "serve", actor)
        return ids

    @staticmethod
    def _purpose(intent):
        if isinstance(intent, str) and intent.strip():
            return {"goal": intent, "reason": intent, "source_uid": None}
        if isinstance(intent, dict) and all(isinstance(intent.get(k), str) and intent[k].strip()
                                            for k in ("goal", "reason")):
            return {k: intent.get(k) for k in ("goal", "reason", "source_uid")}
        raise ValueError("Register the owner's purpose for this action")

    def purchase(self, day, minute, owner, kind, place, intent):
        """Record a carried personal purchase after its debit succeeds in the village."""
        self._clock(minute)
        _resident(owner)
        if type(day) is not int or day < 1 or not all(isinstance(v, str) and v.strip() for v in (kind, place)):
            raise ValueError("Record the day, kind and actual place of a purchase")
        object_id = f"purchase-{day}-{owner}"
        if object_id in self.objects:
            raise ValueError("That resident's goal purchase is already registered")
        private = self._purpose(intent)
        obj = {"object_id": object_id, "kind": kind, "day": day, "origin": owner, "holder": owner,
               "anchor": "holder", "place": "with holder", "support": "ground", "state": "owned"}
        self.objects[object_id] = obj
        return self._record(obj, minute, "purchase", owner, intent=private, place=place)

    def use(self, object_id, minute, owner, place, intent, *, destination, walking_minutes, riding_minutes):
        """Record the owner's actual trip departure. The village clock implements travel."""
        self._clock(minute)
        _resident(owner)
        obj = self.objects[object_id]
        if (obj["holder"] != owner or obj["state"] != "owned"
                or obj["kind"] not in ("bicycle", "a sturdy bicycle")):
            raise ValueError("Only the owner can ride their bicycle")
        if not all(isinstance(v, str) and v.strip() for v in (place, destination)):
            raise ValueError("A ride needs a departure point and a destination")
        if any(type(v) is not int or v < 1 for v in (walking_minutes, riding_minutes)):
            raise ValueError("A ride needs its measured alternative and scheduled duration")
        private = self._purpose(intent)
        return self._record(obj, minute, "use", owner, intent=private, place=place,
                            destination=destination, walking_minutes=walking_minutes, riding_minutes=riding_minutes)

    def _remaining_support(self, actor, minute):
        previous = self.support.get(actor)
        if previous is None:
            return 0.
        time, amount = previous
        if minute < time:
            raise ValueError("Inspect earlier state in its recorded frame")
        return amount * 0.5 ** ((minute - time) / HALF_LIFE_MINUTES)

    def effective_composure(self, actor, base, minute):
        _resident(actor)
        _number(base, "Base composure", 0, 100)
        return min(100., base + self._remaining_support(actor, minute))

    def _interpret_gift(self, minute, actor, observer, trust, base, prior):
        """This function receives only the observed handoff and the receiver's own state."""
        trust = _number(trust, "Recipient's practical trust", 0, 1)
        base = _number(base, "Recipient's composure", 0, 100)
        given, received = prior[observer, actor], prior[actor, observer]
        familiarity = 1 - (1 - FAMILIARITY) * 0.8 ** (given + received)
        if given:
            inference = "I gave them a roll before. They might be returning the favor."
        elif trust < .4:
            inference = "I recognize the giver. I wonder what they expect in return."
        elif received:
            inference = "They have shared food with me before. This looks like another offer of help."
        else:
            inference = "I recognize the neighbor offering me food. I think they are trying to help."
        # A reciprocal gesture provides less new evidence about generosity.
        evidence = (.5 + .5 * familiarity) * (.5 + .5 * trust) * (.8 if given else 1.)
        trust_after = trust + min(.09, .16 * self.response_gain * evidence * (1 - trust))
        prior_support = self._remaining_support(observer, minute)
        before = min(100., base + prior_support)
        impulse = 4.8 * self.response_gain * evidence
        support = prior_support + impulse * (1 - prior_support / COMPOSURE_LIMIT)
        self.support[observer] = (minute, support)
        after = min(100., base + support)
        return {"observer": observer, "actor": actor, "inference": inference, "familiarity": familiarity,
                "prior_given": given, "prior_received": received, "trust_before": trust,
                "trust_after": trust_after, "trust_delta": trust_after - trust, "base_composure": base,
                "composure_before": before, "composure_after": after, "composure_delta": after - before}

    def resolve(self, day, minute, actor, selected, *, recipient_trust=None, recipient_composure=None,
                place="tavern", actor_hunger=None):
        self._clock(minute)
        table = self._table(day, actor, place)
        obj = self.objects[table["ids"][actor]]
        if obj["holder"] != actor or obj["state"] != "served":
            raise ValueError("This original portion was already handled")
        choice, recipient = selected["choice"], selected["recipient"]
        if choice not in ("share", "keep") or (choice == "share") != (recipient is not None):
            raise ValueError("Choose to keep a portion or share it with a present neighbor")
        intent = _goal(selected)
        if actor_hunger is not None:
            intent["hunger_at_choice"] = _number(actor_hunger, "Giver's hunger", 0, 100)
        perception = None
        if choice == "share":
            self._table(day, recipient, place)
            if recipient == actor:
                raise ValueError("A villager sharing a roll needs another diner")
            perception = self._interpret_gift(minute, actor, recipient, recipient_trust, recipient_composure,
                                              table["prior_gifts"])
            self.gifts[actor, recipient] += 1
            obj.update(holder=recipient, state="given")
        else:
            obj["state"] = "kept"
        return self._record(obj, minute, choice, actor, recipient, intent=intent, perception=perception)

    def _finish(self, day, minute, actor, place, action):
        self._clock(minute)
        table = self._table(day, actor, place)
        held = [self.objects[i] for i in table["ids"].values() if self.objects[i]["holder"] == actor]
        if action == "consume" and any(obj["state"] == "served" for obj in held):
            raise ValueError("Finish exchanging the portions before eating them")
        for obj in held:
            obj.update(holder=None, state="consumed" if action == "consume" else "left",
                       support=None if action == "consume" else "plate")
            self._record(obj, minute, action, actor)
        table["present"].remove(actor)
        self.last_minute = minute
        return [obj["object_id"] for obj in held]

    def consume(self, day, minute, actor, place="tavern"):
        return self._finish(day, minute, actor, place, "consume")

    def leave(self, day, minute, actor, place="tavern"):
        return self._finish(day, minute, actor, place, "leave")

    def drop(self, object_id, minute, actor, place="tavern", height_m=.8):
        """Release a held portion. Fall time is resolved within the village clock minute."""
        self._clock(minute)
        obj = self.objects[object_id]
        if obj["kind"] != "roll":
            raise ValueError("This is a tabletop release of a food portion")
        self._table(obj["day"], actor, place)
        if obj["holder"] != actor:
            raise ValueError("Only the current holder can drop this portion")
        # This tabletop action uses a human reach of up to two metres.
        _number(height_m, "Release height in metres", 0, 2)
        obj.update(holder=None, state="dropped", support="floor")
        return self._record(obj, minute, "drop", actor, height_m=height_m,
                            fall_seconds=sqrt(2 * height_m / G))

    def snapshot(self):
        return {"items": deepcopy(self.objects), "interactions": deepcopy(self.interactions)}
