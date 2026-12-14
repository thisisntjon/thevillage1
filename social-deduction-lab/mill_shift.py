"""Two matched mill contracts played from one village afternoon.

Only the contract, each worker's private state and the pair's past receipts
reach a decision. The mill settles both sealed slips and then draws the rota.
"""

from dataclasses import dataclass, field
from random import Random

from village import _RATES
from villager_humor import humor_style, mill_quip


ROUND_MINUTES = 12
MAX_ROUNDS = 4
REPEAT_CHANCE = .75
PAY = {("clean", "clean"): 3, ("clean", "skip"): 0,
       ("skip", "clean"): 5, ("skip", "skip"): 1}


def _needs(hunger, energy, mode, duration):
    dh, de = _RATES[mode]
    return (max(0, min(100, hunger + dh * duration)),
            max(0, min(100, energy + de * duration)))


@dataclass
class _PartnerMemory:
    # Two prior observations' worth of confidence in a familiar neighbor.
    trust: float
    helped: int = 0
    seen: int = 0
    last_own: str | None = None
    last_peer: str | None = None
    last_quip: dict | None = None
    # If I did X last time, what did they do on the FOLLOWING batch?
    responses: dict = field(default_factory=lambda: {"clean": [], "skip": []})

    def chance(self):
        return (2 * self.trust + self.helped) / (2 + self.seen)

    def response_chances(self, attention):
        prior = self.chance()
        # An authored prior that today's example might be reciprocated. Each
        # worker revises it when they personally see a subsequent response.
        matching = .20 + .35 * attention / 100
        priors = {"clean": prior + (1 - prior) * matching, "skip": prior * (1 - matching)}
        return {action: (2 * prior_value + sum(self.responses[action])) / (2 + len(self.responses[action]))
                for action, prior_value in priors.items()}

    def observe(self, own, peer):
        helped = peer == "clean"
        if self.last_own is not None:
            self.responses[self.last_own].append(helped)
        self.seen += 1
        self.helped += helped
        self.last_own, self.last_peer = own, peer


@dataclass
class _Worker:
    resident: dict
    coins: int
    hunger: float
    energy: float
    memory: _PartnerMemory
    style: str
    last_spoken: str | None = None

    def choose(self, peer_name, continuation):
        profile = self.resident["profile"]
        gap = max(0, self.resident["price"] - self.coins) if not self.resident["bought"] else 0
        probability = self.memory.chance()

        def personal_value(pay):
            # A coin saved toward a goal matters a little more; being able to
            # afford the purchase has additional value on the threshold.
            return pay + .12 * min(gap, pay) + (.65 if 0 < gap <= pay else 0)

        own_cost = (probability * (personal_value(5) - personal_value(3))
                    + (1 - probability) * personal_value(1))
        # Cleaning increases the neighbor's pay by 3 if they clean, 4 if they skip.
        concern = .18 + .46 * profile["tact"] / 100 + .20 * self.memory.trust
        neighbor_gain = concern * (4 - probability)
        effort = .08 + .42 * self.hunger / 100 + .30 * (1 - self.energy / 100)
        gratitude = 0
        if self.memory.last_peer == "clean":
            gratitude = .25 + .23 * profile["tact"] / 100
        elif self.memory.last_peer == "skip":
            gratitude = -1.10 * (1 - .75 * profile["forgiveness"] / 100)

        responses = self.memory.response_chances(profile["attention"])
        # One-batch lookahead, assuming I offer to clean on that later batch:
        # an additional willing partner raises my earnings from 0 to 3.
        future = continuation * .85 * 3 * (responses["clean"] - responses["skip"])
        quip_effect = self.memory.last_quip["effect"] if self.memory.last_quip else 0
        margin = neighbor_gain + gratitude + future + quip_effect - own_cost - effort
        action = "clean" if margin > 0 else "skip"
        terms = {"own_pay": -own_cost, "neighbor_pay": neighbor_gain,
                 "effort": -effort, "last_shift": gratitude, "next_shift": future, "last_quip": quip_effect}
        next_batch = "On our next batch" if continuation == 1 else "If we draw another batch"
        notes = {
            "own_pay": f"Skipping improves my expected pay by {1 + probability:.2f} coins.",
            "neighbor_pay": f"Cleaning puts an expected {4 - probability:.2f} more coins in {peer_name}’s pocket.",
            "effort": f"I’m at {self.energy:.0f}/100 energy and {self.hunger:.0f}/100 hunger. Leaving the broom saves effort.",
            "last_shift": (f"{peer_name} cleaned last time. I’d like to return the favor."
                           if self.memory.last_peer == "clean" else f"{peer_name} skipped last time. I’m reluctant to pitch in again."),
            "next_shift": (f"{next_batch}, I give {peer_name} a {responses['clean']:.0%} chance of cleaning after I help"
                           f" and {responses['skip']:.0%} after I skip."),
            "last_quip": self.memory.last_quip["reason"] if self.memory.last_quip else ""
        }
        direction = 1 if action == "clean" else -1
        # Show what flipped the sign when one consideration alone did so.
        # A binding future/receipt explains more than repeating the pay table.
        supporting = [key for key in ("last_quip", "next_shift", "last_shift")
                      if direction * terms[key] > 0 and direction * (margin - terms[key]) <= 0]
        primary = supporting[0] if supporting else max(terms, key=lambda key: direction * terms[key])
        counter = min(terms, key=lambda key: direction * terms[key])
        reason = f"{notes[primary]} {notes[counter]}"
        if primary == "own_pay" and 0 < gap <= 5:
            reason += f" I’m {gap} coins short of {self.resident['goal']}."

        return {"id": self.resident["id"], "name": self.resident["name"], "action": action,
                "wallet_before": self.coins, "hunger": round(self.hunger, 2), "energy": round(self.energy, 2),
                "partner_probability": probability, "previous_partner_action": self.memory.last_peer,
                "previous_own_action": self.memory.last_own, "observations": self.memory.seen,
                "previous_quip": self.memory.last_quip,
                "expected_response_to_clean": responses["clean"], "expected_response_to_skip": responses["skip"],
                "terms": terms, "clean_advantage": margin, "reason": reason}

    def settle(self, own, peer, event_key, emit_quips):
        action, other = own["action"], peer["action"]
        pay = PAY[action, other]
        self.coins += pay
        self.hunger, self.energy = _needs(self.hunger, self.energy, "work" if action == "clean" else "wait", ROUND_MINUTES)
        self.memory.observe(action, other)
        quip = mill_quip(self.style, self.resident["profile"]["humor"], event_key,
                         action == "clean", other == "clean", previous=self.last_spoken) if emit_quips else None
        if quip:
            self.last_spoken = quip
        own.update(payoff=pay, wallet_after=self.coins, estimated_after=self.memory.chance(), quip=quip)

    def hear(self, peer, own, number):
        """The same audible remark can be company to one listener and gall to another."""
        receipt = None
        if peer["quip"]:
            temperament = self.resident["profile"]
            fatigue = 1 - self.energy / 100
            appetite = .19 * temperament["humor"] / 100 + .12 * temperament["forgiveness"] / 100
            strain = .20 * self.hunger / 100 + .13 * fatigue
            if own["action"] == "clean" and peer["action"] == "skip":
                context, baseline = "I was the one left with the broom", -.22
            elif peer["action"] == "clean" and own["action"] == "clean":
                context, baseline = "we had both put the work in", .14
            elif peer["action"] == "clean":
                context, baseline = "they were the one who did the cleaning", .03
            else:
                context, baseline = "we had both put our brooms down", .02
            effect = round(max(-.32, min(.32, baseline + appetite - strain)), 4)
            response = "warmed" if effect > .025 else "irritated" if effect < -.025 else "unmoved"
            if response == "unmoved":
                effect = 0
            reaction = {"warmed": "I took it in good humor", "irritated": "it rubbed me the wrong way",
                        "unmoved": "I let it pass"}[response]
            receipt = {"speaker_id": peer["id"], "speaker_name": peer["name"], "shift": number,
                       "text": peer["quip"], "response": response, "effect": effect,
                       "reason": f"When {peer['name']} joked, {context} and {reaction}."}
        self.memory.last_quip = receipt
        own["heard_quip"] = receipt


def play_mill_contract(pair, residents, styles, first_minute, travel_window, chance, quip_key, *,
                       rota=(), emit_quips=True, policy_episodes=None):
    """Start a private pair from its village snapshot; both slips precede every reveal."""
    workers = []
    for index, identity in enumerate(pair):
        person = residents[identity]
        hunger, energy = _needs(person["hunger"], person["energy"], "travel", person["travel_minutes"])
        hunger, energy = _needs(hunger, energy, "wait", travel_window - person["travel_minutes"])
        trust = person["practical_trust"][pair[1 - index]]
        workers.append(_Worker(person, person["coins"], hunger, energy, _PartnerMemory(trust), styles[identity]))

    rounds = []
    for number in range(1, MAX_ROUNDS + 1):
        continuation = chance if number < MAX_ROUNDS else 0
        slips = [worker.choose(workers[1 - i].resident["name"], continuation) for i, worker in enumerate(workers)]
        if policy_episodes:
            for i, actor in enumerate(pair):
                if actor in policy_episodes:
                    policy_episodes[actor].choose(slips[i], residents[actor]["profile"])
        for i, worker in enumerate(workers):
            worker.settle(slips[i], slips[1 - i], f"{quip_key}/{number}/{pair[i]}", emit_quips)
        for i, worker in enumerate(workers):
            worker.hear(slips[1 - i], slips[i], number)
        minute = first_minute + (number - 1) * ROUND_MINUTES
        next_shift = continuation == 1 or (continuation > 0 and rota[number - 1] < continuation)
        rounds.append({"number": number, "minute": minute, "end_minute": minute + ROUND_MINUTES,
                       "continuation_chance": continuation, "decisions": slips, "next_shift": next_shift})
        if not next_shift:
            break
    if policy_episodes:
        for i, actor in enumerate(pair):
            if actor in policy_episodes:
                policy_episodes[actor].finish([batch["decisions"][i]["payoff"] for batch in rounds])
    return {"rounds": rounds}


def run_mill_experiment(seed, day, people, start_minute=960, *, emit_quips=True):
    """Fork an afternoon's eight residents. Return JSON-safe, replayable receipts.

    There is at least an hour for travel. All four stations wait for the last
    arrival, then offer 12-minute cleanup batches. Further batches are consecutive.
    """
    residents = {p["id"]: p for p in people}
    if set(residents) != set(range(8)) or len(people) != 8:
        raise ValueError("The mill needs eight unique village residents")
    if any(type(p["travel_minutes"]) is not int or p["travel_minutes"] < 0 for p in people):
        raise ValueError("Travel to the mill must take a nonnegative whole number of minutes")
    names = {identity: p["name"] for identity, p in residents.items()}
    styles = {identity: humor_style(identity, names) for identity in residents}
    seats = sorted(residents)
    Random(f"night-ledger:mill:pair:{seed}:{day}").shuffle(seats)
    travel_window = max(60, max(p["travel_minutes"] for p in people))
    first_minute = start_minute + travel_window
    pairs = []
    for offset in range(0, 8, 2):
        pair = seats[offset:offset + 2]
        draw = Random(f"night-ledger:mill:rota:{seed}:{day}:{min(pair)}:{max(pair)}")
        rota = [draw.random() for _ in range(MAX_ROUNDS - 1)]
        conditions = {name: play_mill_contract(pair, residents, styles, first_minute, travel_window, chance,
                                               f"mill/{seed}/{day}", rota=rota, emit_quips=emit_quips)
                      for name, chance in (("final", 0), ("repeat", REPEAT_CHANCE))}
        pairs.append({"workers": pair, **conditions})
    public = []
    for identity in sorted(residents):
        person = residents[identity]
        basic = {key: person[key] for key in ("id", "name", "coins", "hunger", "energy", "goal", "price", "bought", "travel_minutes")}
        public.append({**basic, "humor": person["profile"]["humor"], "humor_style": styles[identity]})
    return {"seed": str(seed), "day": day, "start_minute": start_minute, "first_minute": first_minute,
            "round_minutes": ROUND_MINUTES, "max_rounds": MAX_ROUNDS, "repeat_chance": REPEAT_CHANCE,
            "people": public, "pairs": pairs}
