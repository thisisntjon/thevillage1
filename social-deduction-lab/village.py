"""An event-driven eight-person village with optional games after work."""

from __future__ import annotations

from dataclasses import dataclass, field
from heapq import heappop, heappush
from math import ceil, isfinite, sqrt
from random import Random
from statistics import fmean

from fear import PersonalMind, household_calendar, personal_minds
from object_world import DEFAULT_GAIN, ObjectWorld, shared_baseline
from personality import SHARED_BELIEF, mood, validate_profiles
from village_cast import PEOPLE, validate_cast


POLICY_NAMES = ("reward", "need_cost", "travel_cost", "social", "minimum")
BASE_POLICY = (0.0,) * len(POLICY_NAMES)
DAY = 1440
SUPPER = 1080
SUPPER_CLOSE = 1145
MARKET_OPEN = 420
MARKET_CLOSE = 1080
BED = 1280
ARRIVAL_WINDOW = 46
WAKE = 385
BREAKFAST = 425
BREAKFAST_MINUTES = 18

PLACES = {
    "hall": (0.55, 0.48), "square": (0.46, 0.52), "market": (0.55, 0.29), "tavern": (0.42, 0.38),
    "bakery": (0.28, 0.59), "farm": (0.11, 0.76), "mill": (0.88, 0.69), "workshop": (0.76, 0.31),
    "home0": (0.22, 0.40), "home1": (0.13, 0.55), "home2": (0.83, 0.49), "home3": (0.67, 0.22),
    "home4": (0.32, 0.65), "home5": (0.22, 0.81), "home6": (0.79, 0.80), "home7": (0.67, 0.69),
}
_RATES = {"sleep": (0.029, 0.24), "eat": (0.048, 0.08), "rest": (0.040, 0.60),
          "work": (0.089, -0.133), "travel": (0.072, -0.083), "game": (0.062, -0.064),
          "talk": (0.048, -0.032), "wait": (0.054, -0.034), "idle": (0.057, -0.038)}
_PLACES_INDEX = {name: i for i, name in enumerate(PLACES)}


def _bound(value, low=0.0, high=100.0):
    return min(high, max(low, value))


def _distance(a, b):
    dx, dy = a[0] - b[0], a[1] - b[1]
    return sqrt(dx * dx + dy * dy)


def trip_duration(distance, slow, bicycle):
    if distance < 0.0001:
        return 0
    walking = 54 * distance * slow + 3
    # Unlocking and parking take longer than setting out on foot.
    riding = 36 * distance * slow + 5
    return ceil(min(walking, riding) if bicycle else walking)


def _over_threshold(initial, rate, duration, floor):
    """Integrate a clamped linear need above a threshold over elapsed minutes."""
    if not duration:
        return 0.0
    if rate == 0:
        return max(0, initial - floor) * duration
    finish = _bound(initial + rate * duration)
    if rate < 0:
        end = min(duration, max(0.0, (floor - initial) / rate))
        return (max(0.0, initial - floor) + max(0.0, finish - floor)) * end / 2 if initial > floor else 0.0
    start = max(0.0, (floor - initial) / rate)
    if start >= duration:
        return 0.0
    cap = min(duration, (100 - initial) / rate)
    end = _bound(initial + rate * cap)
    return (max(0.0, initial - floor) + max(0.0, end - floor)) * (cap - start) / 2 + (duration - cap) * (100 - floor)


@dataclass
class _Resident:
    id: int
    name: str
    employer: str
    goal: str
    price: int
    coins: int
    hunger: float
    energy: float
    interest: float
    trust: dict[int, float]
    place: str
    mode: str = "sleep"
    t: int = 0
    token: int = 0
    busy_until: int = 0
    journey: tuple | None = None
    reason: str = ""
    meeting: int | None = None
    discomfort: float = 0.0
    bought: bool = False
    bicycle_id: str | None = None
    supper: set = field(default_factory=set)
    lunch: set = field(default_factory=set)
    visits: int = 0
    games: int = 0
    prizes: int = 0
    memory: list = field(default_factory=list)
    mind: PersonalMind | None = None
    afternoon_choices: dict[str, int] = field(default_factory=lambda: dict(work=0, rest=0, social=0))
    personality: dict | None = None
    practical_trust: dict = field(default_factory=dict)
    breakfast: dict = field(default_factory=dict)
    supper_orders: set = field(default_factory=set)
    supper_skipped: set = field(default_factory=set)
    active_supper: int | None = None
    active_breakfast: int | None = None

    @property
    def home(self):
        return f"home{self.id}"

    def position(self, time):
        if self.journey is None:
            return PLACES[self.place]
        origin, destination, began, ends = self.journey
        part = _bound((time - began) / (ends - began), 0, 1)
        x, y = PLACES[destination]
        return (origin[0] + (x - origin[0]) * part, origin[1] + (y - origin[1]) * part)

    def needs(self, time):
        hunger, energy = _RATES[self.mode]
        age = time - self.t
        return _bound(self.hunger + age * hunger), _bound(self.energy + age * energy)

    def update(self, time):
        elapsed = time - self.t
        hunger, energy = _RATES[self.mode]
        self.discomfort += (0.0026 * _over_threshold(self.hunger, hunger, elapsed, 66)
                            + 0.0020 * _over_threshold(100 - self.energy, -energy, elapsed, 64))
        self.hunger, self.energy = self.needs(time)
        self.t = time


def _calendar(seed, days):
    weather = Random(f"village:{seed}:weather")
    work = Random(f"village:{seed}:work-opportunities")
    choices = Random(f"village:{seed}:private-tastes-by-offer")
    social = Random(f"village:{seed}:conversation-opportunities")
    deals = Random(f"village:{seed}:game-deals")
    decisions = Random(f"village:{seed}:game-actions")
    seats = Random(f"village:{seed}:game-seats")
    calendar = []
    for _ in range(days):
        roster = list(range(8))
        seats.shuffle(roster)
        calendar.append({"weather": weather.choice((0, 0, 0, 1, 1, 2)),
                         "jobs": [(work.randint(455, 520), work.randint(275, 410), work.randint(5, 9),
                                   work.random(), work.randint(66, 135), work.randint(2, 5)) for _ in PEOPLE],
                         "taste": [choices.uniform(-1.25, 1.25) for _ in PEOPLE],
                         "square": [social.randrange(60) for _ in PEOPLE],
                         "deal": deals.getrandbits(96), "decision": decisions.getrandbits(96), "roster": roster})
    return calendar


class _Village:
    def __init__(self, seed, days, prize, invite, policies, trace, fear, fear_response, learn_tactics,
                 debate_mode=None, personalities=None, object_influence=DEFAULT_GAIN, roster=None):
        self.roster = validate_cast(roster) if roster is not None else None
        identities = PEOPLE
        if self.roster is not None:
            identities = [(r["name"], r["employer"], r["goal"], r["price"]) for r in self.roster]
            if personalities is None:
                personalities = {r["id"]: r["personality"] for r in self.roster}
        setup = Random(f"village:{seed}:initial-residents")
        self.people = [_Resident(i, name, employer, goal, price, setup.randrange(3, 9), setup.uniform(10, 26),
                                 setup.uniform(58, 99), setup.uniform(-0.50, 0.68),
                                 {j: setup.uniform(0.43, 0.67) for j in range(8) if j != i}, f"home{i}")
                       for i, (name, employer, goal, price) in enumerate(identities)]
        self.days, self.prize, self.invite = days, prize, invite
        self.calendar = _calendar(seed, days)
        self.policies = policies
        self.trace = trace
        self.fear = fear
        self.fear_response = fear_response
        self.learn_tactics = learn_tactics
        self.debate_mode = debate_mode
        self.supper_override = None
        self.personalities = validate_profiles(personalities, roster=self.roster) if personalities is not None else None
        self.object_world = ObjectWorld(object_influence) if self.personalities is not None else None
        if self.personalities is not None:
            for p in self.people:
                p.personality = self.personalities[p.id]
                p.practical_trust = p.trust.copy()
        if debate_mode is not None:
            from debate_meeting import DebatePopulation, MODES
            if debate_mode not in MODES:
                raise ValueError("Unknown discussion mode")
            self.debaters = DebatePopulation.load(range(len(self.people)), roster=self.roster)
        self.households = household_calendar(seed, days, len(self.people)) if fear else ()
        self.tactical_minds = {}
        if fear:
            from match_mind import VillageMind

            for person, mind in zip(self.people, personal_minds(seed, len(self.people)), strict=True):
                person.mind = mind
                self.tactical_minds[person.id] = VillageMind(person.id)
        self.queue = []
        self.serial = 0
        self.evenings = []
        self.purchases = []
        self.events = []
        self.frames = []
        self.unframed = 0
        self.last_game = 0
        self.now = 0
        for day in range(1, days + 1):
            start = (day - 1) * DAY
            setup_day = self.calendar[day - 1]
            if self.personalities is not None:
                self.schedule(start + BREAKFAST, "breakfast_table", day)
            for time, kind in ((WAKE, "wake"), (SUPPER, "supper"), (SUPPER_CLOSE, "supper_close"),
                               (BED, "bed"), (invite, "invite"),
                               (invite + ARRIVAL_WINDOW, "deadline")):
                self.schedule(start + time, kind, day)
            if fear:
                self.schedule(start + max(1260, invite + ARRIVAL_WINDOW + 118), "household_feedback", day)
            for p, job, minute in zip(self.people, setup_day["jobs"], setup_day["square"], strict=True):
                self.schedule(start + 427 + minute // 6, "shopping", (day, p.id))
                self.schedule(start + job[0], "work", (day, p.id))
                self.schedule(start + 796 + minute // 2, "lunch", (day, p.id))
                self.schedule(start + 900 + minute, "free", (day, p.id))
                self.schedule(start + 951 + minute // 2, "shopping", (day, p.id))

    def schedule(self, time, kind, payload):
        self.serial += 1
        priority = 0 if kind in ("arrive", "finish", "game_event") else 1
        heappush(self.queue, (time, priority, self.serial, kind, payload))

    def event(self, kind, text, *, actors=(), audience="public", **extra):
        if self.trace:
            day, time = divmod(self.now, DAY)
            self.events.append({"type": kind, "day": day + 1, "time": time, "minute": self.now,
                                "text": text, "actors": list(actors), "audience": audience,
                                **({"witnesses": list(actors)} if audience == "private" else {}), **extra})

    def change(self, p, mode, reason="", *, finishing_breakfast=False):
        p.update(self.now)
        if p.active_breakfast is not None:
            if not finishing_breakfast:
                cursor = len(self.object_world.interactions)
                left = self.object_world.leave(p.active_breakfast, self.now, p.id, p.place)
                p.breakfast[p.active_breakfast].update(interrupted=True, left_ids=left)
                self.publish_objects(cursor)
                self.event("breakfast_interrupted", f"{p.name} left breakfast before finishing.",
                           actors=(p.id,), place=p.place, left_ids=left)
            p.active_breakfast = None
        if p.active_supper is not None:
            if self.now < p.busy_until:
                minutes = 25 - (p.busy_until - self.now)
                self.event("supper_interrupted", f"{p.name} left supper after {minutes} of 25 minutes.",
                           actors=(p.id,), place=p.place, minutes_eating=minutes, paid=2,
                           hunger=p.hunger, next_action=mode)
            p.active_supper = None
        p.mode, p.reason = mode, reason
        p.token += 1
        p.busy_until = self.now

    def travel_minutes(self, p, place, day, *, exertion=True, on_foot=False):
        d = _distance(p.position(self.now), PLACES[place])
        if d < 0.0001:
            return 0
        rain = self.calendar[min(self.days, max(1, day)) - 1]["weather"]
        energy = p.needs(self.now)[1]
        slow = 1 + rain * 0.13 + (max(0, 43 - energy) * 0.007 if exertion else 0)
        return trip_duration(d, slow, p.bicycle_id is not None and not on_foot)

    def move(self, p, place, day, purpose):
        start = p.position(self.now)
        length = self.travel_minutes(p, place, day)
        if not length:
            p.place, p.journey = place, None
            self.at_place(p, day, purpose)
            return
        walking = self.travel_minutes(p, place, day, on_foot=True) if p.bicycle_id else length
        riding = length < walking
        origin = "on the road" if p.journey else p.place
        self.change(p, "travel", f"{'Cycling' if riding else 'Walking'} to {place}")
        if riding:
            cursor = len(self.object_world.interactions)
            intent = {"goal": f"Reach {place} sooner", "reason":
                      f"I can reach {place} in {length} minutes by bicycle. Walking would take {walking}."}
            self.object_world.use(p.bicycle_id, self.now, p.id, origin, intent, destination=place,
                                  walking_minutes=walking, riding_minutes=length)
            self.publish_objects(cursor)
        p.busy_until = self.now + length
        p.journey = (start, place, self.now, p.busy_until)
        self.schedule(p.busy_until, "arrive", (p.id, p.token, day, place, purpose))

    def activity(self, p, mode, reason, length, finish, day, value=None):
        self.change(p, mode, reason)
        p.busy_until = self.now + length
        self.schedule(p.busy_until, "finish", (p.id, p.token, finish, day, value))

    def can_interrupt(self, p):
        return p.meeting is None and p.mode != "game" and p.mode != "work"

    def start_supper(self, p, day):
        time = self.now - (day - 1) * DAY
        if day in p.supper_orders or day in p.supper_skipped:
            return
        if day not in p.supper and p.coins >= 2 and SUPPER <= time < SUPPER_CLOSE and self.can_interrupt(p):
            self.move(p, "tavern", day, "supper")

    def at_place(self, p, day, task):
        self.change(p, "idle")
        time = self.now - (day - 1) * DAY
        job = self.calendar[day - 1]["jobs"][p.id]
        if task == "morning_work":
            self.activity(p, "work", f"Working at the {p.employer}", job[1], "wage", day, job[2])
        elif task == "extra_work":
            self.activity(p, "work", f"Taking an extra shift at the {p.employer}", job[4], "wage", day, job[5])
        elif task == "breakfast":
            self.change(p, "wait", "Waiting for the breakfast table")
            p.busy_until = (day - 1) * DAY + BREAKFAST
        elif task in ("lunch", "supper"):
            serving = (task == "lunch" and day not in p.lunch and time < 960) or (
                task == "supper" and day not in p.supper and SUPPER <= time < SUPPER_CLOSE)
            if serving and p.coins >= 2:
                if task == "supper" and p.id == 2 and self.supper_override == (day, "skip"):
                    p.supper_skipped.add(day)
                    p.reason = "Passed up supper at the tavern"
                    self.event("supper_skipped", f"{p.name} passed up supper at the tavern.", actors=(p.id,),
                               meal="supper", cost=0, place="tavern")
                    return
                p.coins -= 2
                tracked_supper = task == "supper" and p.personality is not None
                if tracked_supper:
                    p.supper_orders.add(day)
                else:
                    (p.lunch if task == "lunch" else p.supper).add(day)
                self.activity(p, "eat", f"Eating {task}", 25, "supper_finished" if tracked_supper else "meal",
                              day, 45 if task == "lunch" else 55)
                if tracked_supper:
                    p.active_supper = day
                self.event("meal", f"{p.name} paid 2 coins for {task}.", actors=(p.id,), meal=task, cost=2)
        elif task == "meeting" and p.meeting == day:
            self.change(p, "wait", "Waiting for all eight neighbors")
            self.event("arrival", f"{p.name} arrived at the game hall.", actors=(p.id,))
        elif task == "purchase" and not p.bought and p.coins >= p.price and MARKET_OPEN <= time < MARKET_CLOSE:
            before = p.coins
            p.coins -= p.price
            p.bought = True
            self.purchases.append({"day": day, "id": p.id, "name": p.name, "item": p.goal,
                                   "minute": self.now, "time": time, "place": "market", "cost": p.price,
                                   "coins_before": before, "coins_after": p.coins, "prior_payout": p.prizes})
            self.activity(p, "idle", f"Bought {p.goal}", 8, "idle", day)
            self.event("purchase", f"{p.name} bought {p.goal} for {p.price} coins.", actors=(p.id,), cost=p.price)
            if self.object_world is not None and p.goal == "a sturdy bicycle":
                cursor = len(self.object_world.interactions)
                intent = {"goal": "Buy my bicycle", "reason":
                          f"I saved enough for my bicycle. My {before} coins cover its {p.price}-coin price."}
                bought = self.object_world.purchase(day, self.now, p.id, "bicycle", p.place, intent)
                p.bicycle_id = bought["public"]["object_id"]
                self.publish_objects(cursor)
        elif task == "conversation":
            self.activity(p, "talk", "Talking in the square", 23, "talk", day)
        elif task == "rest":
            self.activity(p, "rest", "Resting at home", 42, "idle", day)
        elif task == "sleep":
            self.change(p, "sleep", "Sleeping at home")

    def finish(self, p, task, day, value):
        self.change(p, "idle", finishing_breakfast=task == "breakfast_finished")
        if task == "wage":
            self.credit(p, value)
            self.event("wage", f"{p.name} earned {value} coins at the {p.employer}.", actors=(p.id,), coins=value)
            if p.meeting == day:
                self.move(p, "hall", day, "meeting")
            else:
                time = self.now - (day - 1) * DAY
                if 773 <= time < 924 and day not in p.lunch and p.hunger >= 41 and p.coins >= 2:
                    self.move(p, "tavern", day, "lunch")
                else:
                    self.start_supper(p, day)
        elif task in ("meal", "supper_finished"):
            hunger_before = p.hunger
            p.hunger = max(0, p.hunger - value)
            if task == "supper_finished":
                p.supper.add(day)
                self.event("supper_finished", f"{p.name} finished supper at the tavern.", actors=(p.id,),
                           place="tavern", hunger_before=hunger_before, hunger_after=p.hunger)
        elif task == "breakfast_finished":
            record = p.breakfast[day]
            cursor = len(self.object_world.interactions)
            eaten = self.object_world.consume(day, self.now, p.id, p.place)
            self.publish_objects(cursor)
            before = p.hunger
            rolls = len(eaten)
            p.hunger = max(0, before - 15 - 7 * rolls)
            record.update(finished=True, hunger_before=before, hunger_after=p.hunger, consumed_ids=eaten)
            meal = "porridge" if not rolls else f"porridge and {rolls} {'roll' if rolls == 1 else 'rolls'}"
            self.event("breakfast_finished", f"{p.name} finished {meal} at the tavern.", actors=(p.id,),
                       place="tavern", hunger_before=before, hunger_after=p.hunger, rolls=rolls)
        elif task == "talk":
            peers = [other for other in self.people if other.id != p.id and other.place == "square"
                     and other.journey is None and other.mode in ("talk", "idle")]
            if peers:
                peer = min(peers, key=lambda other: (p.trust[other.id], other.id))
                for src, dst in ((p, peer), (peer, p)):
                    src.trust[dst.id] = _bound(src.trust[dst.id] + 0.035, -1.5, 1.5)
                    src.memory.append({"day": day, "type": "conversation", "peer": dst.id})
                self.event("conversation", f"{p.name} and {peer.name} spoke in the square.", actors=(p.id, peer.id))

    def credit(self, p, amount):
        p.coins += amount
        if p.mind is not None and p.mind.repair_debt:
            paid = min(p.coins, p.mind.repair_debt)
            p.coins -= paid
            p.mind.repair_debt -= paid
            if paid:
                self.event("household_repayment", f"{p.name} paid {paid} coins toward a household expense.",
                           actors=(p.id,), audience="private", cost=paid)

    def head_to_breakfast(self, p, day):
        """Decide whether a walk to the communal table is worth the remaining rest."""
        h, e = p.needs(self.now)
        trip = self.travel_minutes(p, "tavern", day)
        company = 9 + 0.08 * p.personality["tact"] + 3 * p.interest
        score = h + company - 0.54 * trip - 0.60 * max(0, 70 - e)
        if self.now + trip <= (day - 1) * DAY + BREAKFAST and score >= 0:
            p.breakfast[day] = {"choice": "on_the_way", "finished": False, "recipient": None}
            self.move(p, "tavern", day, "breakfast")
        else:
            reason = "The walk would miss breakfast" if self.now + trip > (day - 1) * DAY + BREAKFAST else (
                "More rest is worth more than the walk to breakfast")
            at_home = p.place == p.home and p.journey is None
            choice = "stay_home" if at_home else "missed"
            p.breakfast[day] = {"choice": choice, "recipient": None, "finished": False,
                                "reason": reason, "rolls": 0, "place": p.place if not p.journey else "travel"}
            if p.journey is None:
                self.activity(p, "rest", reason, 35, "idle", day)
            text = "stayed home for breakfast" if at_home else "passed up the walk to breakfast"
            self.event("breakfast", f"{p.name} {text}.", actors=(p.id,), choice=choice,
                       recipient=None, actor=p.id, place=p.place)
            self.event("breakfast_choice", reason, actors=(p.id,), audience="private", actor=p.id,
                       choice=choice, hunger=h, energy=e, travel_minutes=trip, score=score)

    def roll_choice(self, p, table, day):
        """Choose from keeping a roll or giving it to one of the neighbors present."""
        h, e = p.needs(self.now)
        current_mood = mood(self.effective_profile(p), h, e)
        keep = {"appetite": 0.26 + 0.013 * h, "strain": 0.32 * current_mood["strain"]}
        choices = [{"choice": "keep", "recipient": None, "terms": keep, "score": sum(keep.values()),
                    "reason": f"My hunger is {h:.0f} and I feel {current_mood['name']}.", "witnessed": None}]
        forgiveness = p.personality["forgiveness"] / 100
        for peer in table:
            if peer.id == p.id:
                continue
            impact, witnessed = 0, None
            reason = "We are neighbors and a good breakfast together matters to me."
            for memory in reversed(p.memory):
                if memory["day"] < day - 1:
                    break
                if memory.get("type") == "breakfast_gift" and memory.get("peer") == peer.id:
                    impact, witnessed = 0.24, memory
                    reason = f"{peer.name} gave me a roll at breakfast."
                    break
                if memory.get("speaker") != peer.id:
                    continue
                kind = memory.get("kind")
                if kind == "promise_broken" or (kind == "heard_accuse" and memory.get("target") == p.id):
                    impact, witnessed = 0.70 * (forgiveness - 0.48), memory
                    reason = (f"I want to make peace with {peer.name} after the meeting." if impact >= 0 else
                              f"It bothers me what {peer.name} said at the meeting.")
                    break
                if kind == "promise_kept" or (kind == "heard_defend" and memory.get("target") == p.id):
                    impact, witnessed = 0.28, memory
                    reason = f"I remember {peer.name} {'defending me' if kind == 'heard_defend' else 'keeping a promise'}."
                    break
            terms = {"shared_belief": 0.38, "tact": 0.0028 * p.personality["tact"],
                     "initiative": 0.0013 * p.personality["assertiveness"],
                     "practical_trust": 0.36 * p.practical_trust[peer.id], "memory": impact}
            choices.append({"choice": "share", "recipient": peer.id, "terms": terms, "score": sum(terms.values()),
                            "reason": reason, "witnessed": witnessed})
        return max(choices, key=lambda option: option["score"]), choices

    def effective_profile(self, p):
        profile = p.personality.copy()
        profile["composure"] = self.object_world.effective_composure(p.id, profile["composure"], self.now)
        return profile

    def publish_objects(self, cursor):
        """Emit visible movements and the two independently private accounts of a gift."""
        if not self.trace:
            return
        for entry in self.object_world.interactions[cursor:]:
            public = entry["public"]
            actor, receiver, action = public["actor"], public["recipient"], public["action"]
            owner_name = self.people[actor].name
            verbs = {"serve": "received a breakfast roll on a plate", "keep": "kept the roll",
                     "consume": "ate the roll", "leave": "left the roll on the table", "drop": "dropped the roll"}
            if action == "use":
                movement = (f"set off by bicycle for {public['destination']}, a {public['riding_minutes']}-minute ride"
                            f" or a {public['walking_minutes']}-minute walk")
            elif action == "purchase":
                movement = "took ownership of the bicycle at the market"
            elif action == "share":
                movement = f"gave the roll to {self.people[receiver].name}"
            else:
                movement = verbs[action]
            actors = (actor, receiver) if action == "share" else (actor,)
            fields = {k: v for k, v in public.items() if k not in ("kind", "day", "minute")}
            self.event("object_action", f"{owner_name} {movement}.", actors=actors,
                       object_kind=public["kind"], **fields)
            intent = entry["intent"]
            if intent is not None:
                self.event("object_intent", intent["reason"], actors=(actor,), audience="private", actor=actor,
                           object_id=public["object_id"], recipient=receiver, **intent)
            perception = entry["perception"]
            if perception is not None:
                fields = {k: v for k, v in perception.items() if k not in ("actor", "observer")}
                self.event("object_interpretation", perception["inference"], actors=(receiver,), audience="private",
                           actor=receiver, giver=actor, object_id=public["object_id"], **fields)

    def object_report(self):
        snapshot = self.object_world.snapshot()
        interactions, impacts, intentions = [], [], []
        for entry in snapshot["interactions"]:
            public = entry["public"]
            interactions.append(public)
            if entry["intent"] is not None:
                intentions.append({**entry["intent"], "actor": public["actor"],
                                   "minute": public["minute"], "object_id": public["object_id"]})
            if entry["perception"] is not None:
                impacts.append({**entry["perception"], "object_id": public["object_id"],
                                "minute": public["minute"], "recipient": public["recipient"]})
        return {"items": snapshot["items"], "interactions": interactions, "impacts": impacts,
                "actor_intentions": intentions}

    def serve_breakfast(self, day):
        table = [p for p in self.people if p.place == "tavern" and p.journey is None
                 and p.mode == "wait" and p.breakfast.get(day, {}).get("choice") == "on_the_way"
                 and p.meeting is None]
        for p in self.people:
            if p not in table and p.breakfast.get(day, {}).get("choice") not in ("stay_home", "missed"):
                place = "on the road" if p.journey else p.place
                p.breakfast[day] = {"choice": "missed", "recipient": None, "finished": False, "rolls": 0,
                                    "place": place, "reason": f"At breakfast service I was {p.mode} at {place}."}
                self.event("breakfast", f"{p.name} missed the table while at {place}.", actors=(p.id,),
                           actor=p.id, choice="missed", recipient=None, place=place)
        if not table:
            return
        cursor = len(self.object_world.interactions)
        served = self.object_world.serve(day, self.now, [p.id for p in table])
        self.publish_objects(cursor)
        # Everyone decides with the same view of the table, before any of the rolls move.
        decisions = {p.id: self.roll_choice(p, table, day) for p in table}
        for p in table:
            selected, alternatives = decisions[p.id]
            recipient = selected["recipient"]
            peer = self.people[recipient] if recipient is not None else None
            cursor = len(self.object_world.interactions)
            receipt = self.object_world.resolve(day, self.now, p.id, selected,
                                                recipient_trust=peer.practical_trust[p.id] if peer else None,
                                                recipient_composure=peer.personality["composure"] if peer else None,
                                                actor_hunger=p.needs(self.now)[0])
            if peer:
                belief = receipt["perception"]
                peer.practical_trust[p.id] = belief["trust_after"]
                peer.memory.append({"day": day, "type": "breakfast_gift", "peer": p.id, "object_id": served[p.id],
                                    "inference": belief["inference"]})
            self.publish_objects(cursor)
            self.event("breakfast_choice", selected["reason"], actors=(p.id,), audience="private",
                       actor=p.id, choice=selected["choice"], recipient=recipient, terms=selected["terms"],
                       score=selected["score"], witnessed=selected["witnessed"], alternatives=alternatives)
        plates = {p.id: [] for p in table}
        for object_id in served.values():
            holder = self.object_world.objects[object_id]["holder"]
            plates[holder].append(object_id)
        for p in table:
            selected = decisions[p.id][0]
            recipient = selected["recipient"]
            rolls = len(plates[p.id])
            text = (f"{p.name} kept the breakfast roll." if recipient is None else
                    f"{p.name} slid the breakfast roll to {self.people[recipient].name}.")
            p.breakfast[day] = {"choice": selected["choice"], "recipient": recipient, "rolls": rolls,
                                "finished": False, "place": "tavern", "reason": selected["reason"],
                                "object_ids": plates[p.id]}
            self.event("breakfast", text, actors=(p.id,) if recipient is None else (p.id, recipient),
                       actor=p.id, recipient=recipient, choice=selected["choice"], place="tavern")
            self.activity(p, "eat", "Eating breakfast at the tavern", BREAKFAST_MINUTES, "breakfast_finished",
                          day)
            p.active_breakfast = day

    def afternoon_choice(self, p, day):
        """Compare feasible ways to spend time before the known invitation."""
        hunger, energy = p.needs(self.now)
        _, _, _, extra, length, wage = self.calendar[day - 1]["jobs"][p.id]
        invitation = (day - 1) * DAY + self.invite
        till_offer = max(0, invitation - self.now)
        gap = max(0, p.price - p.coins) if not p.bought else 0
        mind = p.mind
        game_purse = self.prize * mind.starts.probability * mind.game_probabilities()["win"]
        game_stakes = max(0, 0.30 + 0.28 * (game_purse + mind.expected_game_value()))

        def preparation(place, mode, minutes):
            if not till_offer:
                return 0.0
            trip = self.travel_minutes(p, place, day)
            working = mode == "work"
            wait = max(0, trip + minutes - till_offer) if working else 0
            remaining = max(0, min(minutes, till_offer - trip))
            projected = _bound(energy - 0.083 * min(trip, till_offer) + _RATES[mode][1] * remaining)
            weather = self.calendar[day - 1]["weather"]
            physical = 54 * _distance(PLACES[place], PLACES["hall"]) * (1 + 0.13 * weather) + 3
            if p.bicycle_id is not None:
                physical = trip_duration(_distance(PLACES[place], PLACES["hall"]), 1 + 0.13 * weather, True)
            return game_stakes * (0.42 - 0.016 * (physical + wait) + 0.012 * (projected - energy))

        alternatives = []

        def add(action, reason, components=None):
            alternatives.append({"action": action, "available": components is not None, "reason": reason,
                                 "components": components or {}, "score": sum(components.values()) if components is not None else None})

        if extra >= 0.26:
            add("work", "There is no extra shift on offer")
        elif energy <= 43 or hunger >= 76:
            add("work", "The shift is on offer, but I am too tired or hungry to take it")
        else:
            reason = f"The shift pays {wage} coins and can reduce my household debt" if mind.repair_debt else (
                f"The shift pays {wage} coins toward {p.goal}" if gap else f"The shift pays {wage} coins")
            add("work", reason, {"wage": 0.57 * wage,
                                  "purchase_progress": 0.43 * min(1, wage / gap) if gap else 0.0,
                                  "debt_relief": 0.32 * min(wage, mind.repair_debt),
                                  "hunger": -0.005 * length - 0.017 * max(0, hunger - 44),
                                  "fatigue": -0.006 * length - 0.047 * max(0, 62 - energy),
                                  "invitation_preparation": preparation(p.employer, "work", length)})
        add("rest", "Rest saves my energy before deciding on tonight's invitation" if till_offer else
            "Rest would help me recover energy", {"recovery": 0.12 + 0.061 * max(0, 73 - energy),
                                                    "travel": -0.011 * self.travel_minutes(p, p.home, day),
                                                    "invitation_preparation": preparation(p.home, "rest", 42)})
        add("social", "I would like to spend time with my neighbors in the square",
            {"company": 0.56 + 0.80 * p.interest + 0.35 * mind.care + 0.33 * fmean(p.trust.values()),
             "hunger": -0.019 * max(0, hunger - 53),
             "travel": -0.010 * self.travel_minutes(p, "square", day),
             "invitation_preparation": preparation("square", "talk", 23)})
        selected = max((row for row in alternatives if row["available"]), key=lambda row: row["score"])
        action = selected["action"]
        p.afternoon_choices[action] += 1
        self.event("afternoon_choice", selected["reason"], actors=(p.id,), audience="private", id=p.id,
                   selected=action, reason=selected["reason"], alternatives=alternatives, minutes_until_invite=till_offer)
        return action

    def snapshot_public(self, day):
        public = {"day": day, "prize": self.prize, "invite": self.invite,
                  "weather": self.calendar[day - 1]["weather"], "past_starts": sum(e["started"] for e in self.evenings),
                  "last_game_result": self.last_game}
        for p in self.people:
            x, y = p.position(self.now)
            h, e = p.needs(self.now)
            prefix = f"p{p.id}_"
            public.update({prefix + key: value for key, value in {
                "hunger": h, "energy": e, "fatigue": 100 - e, "coins": p.coins,
                "goal_price": p.price, "goal_bought": int(p.bought), "goal_progress": min(1, p.coins / p.price),
                "x": x, "y": y, "distance": _distance((x, y), PLACES["hall"]),
                "location": -1 if p.journey else _PLACES_INDEX[p.place], "working": int(p.mode == "work"),
                "past_arrivals": p.visits, "past_games": p.games, "past_payout": p.prizes}.items()})
        return public

    def choice(self, p, day):
        h, e = p.needs(self.now)
        meeting = self.travel_minutes(p, "hall", day, exertion=False)
        waits = max(0, p.busy_until - self.now) if p.mode in ("work", "eat") else 0
        if meeting + waits > ARRIVAL_WINDOW + 5:
            detail = {"feasible": False, "travel_minutes": meeting, "busy_minutes": waits}
            if p.mind is not None:
                detail["private_before"] = p.mind.beliefs()
            return False, "Cannot reach the hall before the deadline", detail
        personal = self.policies[p.id]
        social = (fmean(p.trust.values()) - 0.24) * 1.25 + p.interest
        dinner_conflict = self.invite < SUPPER_CLOSE and self.invite + ARRIVAL_WINDOW + 62 > SUPPER
        remaining = max(0, p.price - p.coins) if not p.bought else 0
        within_reach = 0 < remaining <= self.prize
        leverage = min(0.74, 0.74 * self.prize / remaining) if remaining else 0
        prize_odds = 0.32 if remaining else 0.27
        if p.mind is not None:
            prize_odds = p.mind.starts.probability * p.mind.game_probabilities()["win"] * (1 if remaining else 0.85)
            leverage *= min(1.4, prize_odds / 0.32)
        terms = {"prize": prize_odds * self.prize * (1 + personal[0]),
                 "purchase_leverage": (leverage + 0.22 * within_reach) * (1 + personal[0]),
                 "social": social * (1 + personal[3]), "daily_preference": self.calendar[day - 1]["taste"][p.id],
                 "hunger": -max(0, h - 45) * (0.061 if dinner_conflict else 0.030) * (1 + personal[1]),
                 "fatigue": -max(0, 49 - e) * 0.047 * (1 + personal[1]),
                 "travel": -0.035 * meeting * (1 + personal[2]), "work_or_meal_wait": -0.015 * waits * (1 + personal[2]),
                 "reservation": -0.57 - personal[4]}
        if p.mind is not None:
            regret = p.mind.expected_regret()
            terms["nonattendance_risk"] = regret if self.fear_response else 0.0
            terms["personal_game"] = p.mind.expected_game_value()
            terms["community"] = p.mind.care * p.mind.starts.probability * (0.26 if dinner_conflict else 0.42)
        payoff = sum(terms.values())
        detail = {"feasible": True, "score": payoff, "amounts": terms, "travel_minutes": meeting,
                  "busy_minutes": waits, "coins_short_of_goal": remaining, "prize_covers_gap": within_reach}
        if p.mind is not None:
            detail.update(private_before=p.mind.beliefs(), estimated_nonattendance_risk=regret,
                          fear_pivotal=0 <= payoff < terms["nonattendance_risk"])
            if detail["fear_pivotal"]:
                return True, "I worry that declining might leave me with a household expense", detail
        if payoff >= 0:
            reward = terms["prize"] + terms["purchase_leverage"]
            benefits = {"prize": reward, "social": terms["social"], "preference": terms["daily_preference"]}
            if p.mind is not None:
                benefits.update(game=terms["personal_game"], community=terms["community"], fear=terms["nonattendance_risk"])
            strongest = max(benefits, key=benefits.get)
            if strongest == "prize" and within_reach:
                reason = f"Winning would cover the last {remaining} coins for {p.goal}"
            else:
                reason = {"prize": "The prize is worth the time", "social": "I want to play with my neighbors",
                          "preference": "I feel like playing tonight", "game": "Winning matters to me beyond the prize",
                          "community": "I want to help bring the village together",
                          "fear": "I worry about the household risk of declining"}[strongest]
            return True, reason, detail
        costs = {**terms, "travel": terms["travel"] + terms["work_or_meal_wait"]}
        reason = {"hunger": "I need supper more than a chance at a prize",
                  "fatigue": "I need rest after work", "travel": "The trip and waiting would cost too much time",
                  "daily_preference": "I would rather do something else tonight"}.get(
                      min(costs, key=costs.get), "The offer is not worth the time tonight")
        return False, reason, detail

    def invitations(self, day):
        snapshot = self.snapshot_public(day)
        decisions = [self.choice(p, day) for p in self.people]
        accepted, reasons, detail = zip(*decisions, strict=True)
        evening = {"day": day, "prize": self.prize, "invite": self.invite, "deadline": self.invite + ARRIVAL_WINDOW,
                   "public": snapshot, "accepted": list(accepted), "reasons": list(reasons), "arrived": [False] * 8,
                   "started": False, "game": None, "cash_at_invite": [p.coins for p in self.people],
                   "cash_at_deadline": None, "cash_after_game": None, "payouts": [0] * 8,
                   "eligible_for_prize": [], "missed_supper": [], "decision_terms": list(detail)}
        if self.fear:
            evening["household_outcomes"] = [None] * len(self.people)
            evening["personal_game"] = [{"id": p.id, "outcome": None, "utility": 0.0} for p in self.people]
        self.evenings.append(evening)
        self.event("invitation", f"A game invitation offers {self.prize} coins to each winner.", prize=self.prize)
        for p, (answer, reason, contributions) in zip(self.people, decisions, strict=True):
            p.reason = reason
            self.event("decision", f"{p.name}: {'Accept' if answer else 'Decline'}. {reason}.", actors=(p.id,),
                       audience="private", accepted=answer, reason=reason, components=contributions)
            if answer:
                p.meeting = day
                if p.mode == "eat":
                    self.schedule(p.busy_until, "depart", (day, p.id))
                elif p.mode != "work":
                    self.move(p, "hall", day, "meeting")

    def release(self, p, day):
        p.meeting = None
        time = self.now - (day - 1) * DAY
        if p.mode == "game" or (p.place == "hall" and p.journey is None):
            self.change(p, "idle")
        if p.personality is not None and 0 <= time < BREAKFAST and p.mode not in ("work", "sleep"):
            if time + self.travel_minutes(p, p.home, day) < WAKE:
                self.move(p, p.home, day, "sleep")
            else:
                self.head_to_breakfast(p, day)
        elif time >= BED and p.mode not in ("work", "sleep"):
            self.move(p, p.home, day, "sleep")
        else:
            self.start_supper(p, day)

    def meeting_arrivals(self, day):
        return [p.meeting == day and p.place == "hall" and p.journey is None and p.mode == "wait" for p in self.people]

    def match_inputs(self, day):
        setup = self.calendar[day - 1]
        inputs = {"seed": setup["deal"], "participants": tuple(setup["roster"]), "decision_seed": setup["decision"],
                  "memory": {p.id: p.trust.copy() for p in self.people}, "names": {p.id: p.name for p in self.people}}
        if self.fear:
            context = {}
            for p in self.people:
                hunger, energy = p.needs(self.now)
                context[p.id] = {"energy": energy, "hunger": hunger, "fear": _bound(p.mind.expected_regret(), 0, 1),
                                 "loss_sensitivity": p.mind.loss_aversion, "win_value": p.mind.win_value,
                                 "prize_coins": self.prize,
                                 "coins_short": max(0, p.price + p.mind.repair_debt - p.coins) if not p.bought else 0,
                                 "time_value": 1.0 + 0.008 * hunger + 0.007 * (100 - energy),
                                 "outcome_values": p.mind.outcome_values()}
            inputs["private_context"] = context
        if self.personalities is not None:
            context = inputs.setdefault("private_context", {})
            for p in self.people:
                h, e = p.needs(self.now)
                effective = self.effective_profile(p)
                context.setdefault(p.id, {}).update(personality=p.personality.copy(), shared_belief=SHARED_BELIEF,
                                                    hunger=h, energy=e, mood=mood(effective, h, e),
                                                    effective_composure=effective["composure"], shared_baseline=shared_baseline())
        return inputs

    def deadline(self, day):
        evening = self.evenings[day - 1]
        arrived = self.meeting_arrivals(day)
        started = all(arrived)
        evening["arrived"] = arrived
        evening["cash_at_deadline"] = [p.coins for p in self.people]
        for p, there in zip(self.people, arrived, strict=True):
            p.visits += int(there)
            if p.meeting == day and not there:
                evening["reasons"][p.id] += "; arrived too late"
            if p.mind is not None and evening["accepted"][p.id]:
                p.mind.starts.observe(started)
        if not started:
            self.event("no_game", f"No game started. {sum(arrived)} of eight were in the hall by the deadline.", count=sum(arrived))
            for p in self.people:
                if p.meeting == day:
                    self.release(p, day)
            return

        from village_match import play_evening

        options = self.match_inputs(day)
        if self.debate_mode is not None:
            options.update(debate_mode=self.debate_mode, debaters=self.debaters, audit_exchanges=self.trace)
        if self.fear:
            options.update(minds=self.tactical_minds, learn_tactics=self.learn_tactics)
        game = play_evening(**options)
        evening.update(started=True, game=game, game_start_minute=self.now, game_end_minute=self.now + game["duration"])
        for p in self.people:
            p.games += 1
            self.change(p, "game", "Playing in the hall")
        self.event("game_start", "All eight neighbors arrived. The game has started.")
        if self.trace:
            for event in game.get("timeline", ()):
                self.schedule(self.now + event["time"], "game_event", event)
            for review in game.get("debate_rounds", ()):
                self.schedule(self.now + review["ballot_time"], "game_event",
                              {"type": "debate_review", "day": review["day"], "audience": "spectator",
                               "text": "The ballot is closed. The exchange is available to review.", "round": review})
        self.schedule(self.now + game["duration"], "settle", day)

    def settle(self, day):
        evening = self.evenings[day - 1]
        game = evening["game"]
        for p in self.people:
            reward = game["rewards"].get(p.id, game["rewards"].get(str(p.id), 0))
            if reward == 1.0:
                self.credit(p, self.prize)
                p.prizes += self.prize
                evening["eligible_for_prize"].append(p.id)
                evening["payouts"][p.id] = self.prize
                self.event("prize", f"{p.name} collected {self.prize} coins.", actors=(p.id,), coins=self.prize)
            memory = game.get("memory", {})
            updated = memory.get(p.id, memory.get(str(p.id)))
            if updated is not None:
                p.trust.update({int(peer): value for peer, value in updated.items() if int(peer) != p.id})
            observations = game.get("memory_events", {})
            own_observations = observations.get(p.id, observations.get(str(p.id), ()))
            p.memory.extend({**record, "match_day": record.get("day"), "day": day} for record in own_observations)
            p.memory.append({"day": day, "type": "game", "winner": game["winner"], "reward": reward})
            if p.mind is not None:
                outcome = {1.0: "win", 0.5: "draw", 0.0: "loss"}[reward]
                before = p.mind.beliefs()
                utility = p.mind.observe_result(outcome)
                tactics = game.get("tactics", {}).get(p.id)
                effort = float(tactics.get("effort_cost", 0)) if tactics else 0.0
                p.mind.tactical_effort += effort
                row = {"id": p.id, "outcome": outcome, "utility": utility, "subjective_utility": utility,
                       "belief_before": before, "belief_after": p.mind.beliefs(), "tactics": tactics,
                       "tactical_effort": effort}
                evening["personal_game"][p.id] = row
                self.event("personal_game", f"{p.name} recorded a personal {outcome} after the match.",
                           actors=(p.id,), audience="private", **row)
            self.release(p, day)
        self.last_game = {"town": 1, "mafia": 2, "draw": 3}.get(game["winner"], 3)
        evening["cash_after_game"] = [p.coins for p in self.people]
        self.event("game_end", f"The game ended with {game['winner']} as the result.", winner=game["winner"])

    def household_feedback(self, day):
        evening = self.evenings[day - 1]
        for p, (back_cost, extra_cost) in zip(self.people, self.households[day - 1], strict=True):
            decision = evening["decision_terms"][p.id]
            accepted = evening["accepted"][p.id]
            status = "accepted" if accepted else "declined" if decision["feasible"] else "unavailable"
            refusal_cost = extra_cost if status == "declined" else 0
            total = back_cost + refusal_cost
            paid = min(total, p.coins)
            p.coins -= paid
            before = p.mind.beliefs()
            p.mind.observe_setback(status, total, total - paid)
            row = {"id": p.id, "status": status, "arrived": evening["arrived"][p.id], "setback": total > 0,
                   "cost": total, "cash_paid": paid, "unpaid_loss": total - paid,
                   "belief_before": before, "belief_after": p.mind.beliefs()}
            evening["household_outcomes"][p.id] = row
            text = (f"{p.name} faced a household expense of {total} coins." if total
                    else f"{p.name} noted an evening without a household setback.")
            self.event("household_feedback", text, actors=(p.id,), audience="private", **row)

    def person_view(self, p):
        h, e = p.needs(self.now)
        details = {}
        if p.personality is not None:
            breakfast = p.breakfast.get(self.now // DAY + 1)
            effective = self.effective_profile(p)
            details = {"personality": p.personality.copy(), "shared_belief": SHARED_BELIEF,
                       "effective_composure": effective["composure"], "mood": mood(effective, h, e),
                       "practical_trust": p.practical_trust.copy(),
                       "breakfast": breakfast.copy() if breakfast else None}
        return {"id": p.id, "name": p.name, "place": "travel" if p.journey else p.place,
                "position": list(p.position(self.now)), "action": p.mode, "reason": p.reason,
                "coins": p.coins, "hunger": h, "energy": e, "trust": _bound(100 * fmean(p.trust.values())),
                "goal": p.goal, "goal_price": p.price, "bought": p.bought,
                **({"fear": p.mind.snapshot()} if p.mind is not None else {}), **details}

    def frame(self):
        day, time = divmod(self.now, DAY)
        events = self.events[self.unframed:]
        self.unframed = len(self.events)
        self.frames.append({"day": day + 1, "time": time, "minute": self.now,
                            "agents": [self.person_view(p) for p in self.people], "events": events})

    def game_description(self, event):
        kind = event["type"]
        actor = event.get("actor", event.get("seat"))
        actors = [actor] if actor is not None else []
        if event.get("text"):
            return actors, event["text"]
        if kind == "death":
            cause = "was voted out" if event["cause"] == "vote" else "was eliminated overnight"
            return actors, f"{self.people[actor].name} {cause} and revealed {event['role']}."
        if kind == "votes":
            counts = {}
            for target in event["votes"].values():
                if target is not None:
                    counts[target] = counts.get(target, 0) + 1
            totals = ", ".join(f"{self.people[target].name} {score}" for target, score in
                               sorted(counts.items(), key=lambda group: (-group[1], group[0])))
            actors = list(event["votes"])
            return actors, f"Votes: {totals or 'all abstained'}. A majority required {event['majority']}."
        if kind == "dawn":
            victim = event.get("victim")
            if victim is None:
                return [], "The game reached dawn without a night elimination."
            return [victim], f"{self.people[victim].name} did not survive the game night."
        if kind == "pre_vote":
            return event.get("alive", []), "The surviving players prepared to vote."
        if kind == "result":
            return [], f"The scorekeeper announced a {event['winner']} result."
        if kind == "start":
            return event.get("participants", []), "The referee dealt the private game roles."
        if actor is not None:
            action = {"listen": "listened to the debate", "wait": "waited without speaking"}.get(kind, "took a game turn")
            return actors, f"{self.people[actor].name} {action}."
        return actors, "The referee advanced the game."

    def handle(self, kind, payload):
        if kind == "invite":
            self.invitations(payload)
        elif kind == "deadline":
            self.deadline(payload)
        elif kind == "settle":
            self.settle(payload)
        elif kind == "household_feedback":
            self.household_feedback(payload)
        elif kind == "game_event":
            actors, text = self.game_description(payload)
            audience = payload.get("audience", "public")
            fields = {key: value for key, value in payload.items() if key not in
                      ("type", "text", "actors", "time", "day", "minute", "audience", "witnesses", "heard_by")}
            if self.debate_mode is not None:
                fields["match_day"] = payload["day"]
            self.event(f"game_{payload['type']}", text, actors=actors,
                       audience=audience, **fields)
        elif kind == "arrive":
            pid, token, day, place, purpose = payload
            p = self.people[pid]
            if token == p.token:
                p.place, p.journey = place, None
                self.at_place(p, day, purpose)
        elif kind == "finish":
            pid, token, task, day, value = payload
            p = self.people[pid]
            if token == p.token:
                self.finish(p, task, day, value)
        elif kind == "breakfast_table":
            self.serve_breakfast(payload)
        elif kind == "supper_close":
            missed = [p.id for p in self.people if payload not in p.supper and payload not in p.supper_orders
                      and payload not in p.supper_skipped]
            if missed:
                names = ", ".join(self.people[pid].name for pid in missed)
                self.event("missed_supper", f"Supper service closed before {names} ate.", actors=missed)
            if self.supper_override == (payload, "eat") and 2 in missed:
                p = self.people[2]
                if p.coins < 2:
                    reason = f"{p.name} could not afford the 2-coin supper."
                elif p.meeting is not None:
                    reason = f"{p.name} had already committed to the hall when supper service closed."
                else:
                    reason = f"{p.name} missed supper service. At closing their activity was {p.mode}."
                self.event("supper_unavailable", reason, actors=(p.id,), place=p.place, coins=p.coins)
        elif kind in ("wake", "supper", "bed"):
            day = payload
            for p in self.people:
                if kind == "wake" and p.mode == "sleep":
                    self.change(p, "idle", "Waking at home")
                    if p.personality is not None:
                        self.head_to_breakfast(p, day)
                elif kind == "supper":
                    self.start_supper(p, day)
                elif kind == "bed" and self.can_interrupt(p):
                    self.move(p, p.home, day, "sleep")
        else:
            day, pid = payload
            p = self.people[pid]
            if kind == "depart" and p.meeting == day:
                self.move(p, "hall", day, "meeting")
            elif self.can_interrupt(p):
                h, e = p.needs(self.now)
                if (kind in ("shopping", "work") and p.breakfast.get(day, {}).get("choice") in ("share", "keep")
                        and not p.breakfast[day]["finished"] and p.mode == "eat"
                        and p.busy_until > self.now):
                    self.schedule(p.busy_until, kind, (day, pid))
                elif kind == "work":
                    if p.journey is not None and p.journey[1] == "market" and not p.bought:
                        self.schedule(p.busy_until + 8, "work", (day, pid))
                    elif p.place == "market" and p.busy_until > self.now:
                        self.schedule(p.busy_until, "work", (day, pid))
                    else:
                        self.move(p, p.employer, day, "morning_work")
                elif kind == "lunch" and day not in p.lunch and h > 35 and p.coins >= 2:
                    self.move(p, "tavern", day, "lunch")
                elif kind == "free" and p.mode not in ("eat", "travel"):
                    if p.mind is not None:
                        choice = self.afternoon_choice(p, day)
                    else:
                        extra = self.calendar[day - 1]["jobs"][pid][3]
                        choice = "work" if extra < 0.26 and e > 43 and h < 76 and not p.bought else (
                            "rest" if e < 53 else "social")
                    if choice == "work":
                        self.move(p, p.employer, day, "extra_work")
                    elif choice == "rest":
                        self.move(p, p.home, day, "rest")
                    else:
                        self.move(p, "square", day, "conversation")
                elif kind == "shopping" and not p.bought and p.coins >= p.price:
                    self.move(p, "market", day, "purchase")

    def advance_until(self, minute=None):
        """Consume events through the specified absolute village minute, inclusively."""
        if minute is not None and minute < self.now:
            raise ValueError("The village clock cannot run backwards")
        if self.trace and not self.frames:
            self.frame()
        while self.queue and (minute is None or self.queue[0][0] <= minute):
            self.now, _, _, kind, payload = heappop(self.queue)
            self.handle(kind, payload)
            if self.trace and (not self.queue or self.queue[0][0] != self.now):
                self.frame()
        if minute is not None:
            self.now = minute

    def run(self):
        self.advance_until()
        self.now = max(self.now, self.days * DAY - 1)
        for p in self.people:
            p.update(self.now)
        for evening in self.evenings:
            day = evening["day"]
            evening["missed_supper"] = [p.id for p in self.people if day not in p.supper]
        final = [{**self.person_view(p), "supper_days": sorted(p.supper), "games": p.games,
                  "prize_coins": p.prizes, "memory": p.memory, "discomfort": p.discomfort,
                  "trust_by_peer": p.trust} for p in self.people]
        utility = [p.coins + (1.45 * p.price if p.bought else 0) - p.discomfort for p in self.people]
        result = {"utility": utility, "evenings": self.evenings, "purchases": self.purchases,
                  "people": [{"id": p.id, "name": p.name, "goal": p.goal, "goal_price": p.price,
                              "employer": p.employer, "home": p.home,
                              **({"background": self.roster[p.id]["background"]} if self.roster else {}),
                              **({"personality": p.personality.copy(), "shared_belief": SHARED_BELIEF}
                                 if p.personality is not None else {})} for p in self.people],
                  "places": {name: list(position) for name, position in PLACES.items()}, "final": final}
        if self.roster is not None:
            result["roster"] = self.roster
        if self.object_world is not None:
            result["objects"] = self.object_report()
            result["shared_baseline"] = shared_baseline()
        if self.fear:
            components = []
            for snapshot, p in zip(final, self.people, strict=True):
                village_meals = fmean(len(other.supper) for other in self.people if other.id != p.id)
                village_goals = fmean(other.bought for other in self.people if other.id != p.id)
                components.append({"cash": p.coins, "goal": 1.45 * p.price if p.bought else 0,
                                   "unmet_needs": -p.discomfort, "unpaid_household_loss": -p.mind.repair_debt,
                                   "game": p.mind.game_utility, "tactical_effort": -p.mind.tactical_effort,
                                   "village_welfare": p.mind.care * (0.085 * village_meals + 0.42 * village_goals)})
                snapshot["tactics"] = self.tactical_minds[p.id].snapshot()
                snapshot["afternoon_choices"] = p.afternoon_choices.copy()
            result.update(fear=True, fear_response=self.fear_response, learn_tactics=self.learn_tactics,
                          utility=[sum(row.values()) for row in components], utility_components=components)
        if self.trace:
            if self.frames[-1]["minute"] != self.now:
                self.frame()
            result.update(frames=self.frames, events=self.events)
        return result


def simulate(seed, days=5, *, prize=8, invite=1020, policies=None, trace=False,
             fear=False, fear_response=True, learn_tactics=True, debate_mode=None, personalities=None,
             object_influence=DEFAULT_GAIN, roster=None) -> dict:
    """Run the village. Utility is held coins plus 1.45× goal cost if bought,
    less time-integrated high hunger and low energy in coin-equivalent units.
    Fear mode includes actual household losses, personal game outcomes and
    effort, and a modest value for other villagers' meals and purchases.
    """
    if isinstance(days, bool) or not isinstance(days, int) or days < 1:
        raise ValueError("days must be a positive integer")
    if isinstance(invite, bool) or not isinstance(invite, int) or not 0 <= invite < DAY:
        raise ValueError("invite must be a minute from 0 through 1439")
    if isinstance(prize, bool) or not isinstance(prize, int) or prize < 0:
        raise ValueError("prize must be a nonnegative number of coins")
    if not all(isinstance(flag, bool) for flag in (fear, fear_response, learn_tactics)):
        raise ValueError("Fear mode, fear response and tactical learning flags must be booleans")
    vectors = (BASE_POLICY,) * 8 if policies is None else tuple(tuple(float(value) for value in row) for row in policies)
    if len(vectors) != 8 or any(len(row) != len(BASE_POLICY) or not all(isfinite(v) for v in row) for row in vectors):
        raise ValueError("Provide one finite attendance vector per person")
    return _Village(seed, days, prize, invite, vectors, trace, fear, fear_response, learn_tactics,
                    debate_mode, personalities, object_influence, roster).run()
