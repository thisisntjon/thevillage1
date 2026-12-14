"""An individual contextual bandit over two Night Ledger tactics."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from math import isfinite, sqrt
from numbers import Integral, Real

from policy import decide, parameter_names

TACTICS = ("deliberate", "press")

_SHIFT = {
    "town": {
        "deliberate": {"vote_report": 0.40, "vote_flip_record": 0.30, "vote_consensus": -0.18,
                       "vote_abstain": 0.24, "check_suspicion": 0.25, "protect_detective": 0.26},
        "press": {"vote_consensus": 0.46, "vote_abstain": -0.39, "vote_flip_record": -0.14,
                  "claim_disclose": 0.43, "check_counterclaim": 0.16},
    },
    "mafia": {
        "deliberate": {"kill_claimant": 0.38, "kill_public_clear": 0.24, "vote_consensus": -0.21,
                       "bluff_detective": -0.45, "talk_consensus": -0.27},
        "press": {"vote_consensus": 0.38, "vote_betray": 0.24,
                  "bluff_detective": 0.49, "bluff_accuse": 0.37, "talk_consensus": 0.31},
    },
}


def _value(source, key, default, minimum, maximum):
    value = source.get(key, default)
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value):
        raise ValueError(f"Private {key} must be a finite number")
    return float(max(minimum, min(maximum, value)))


class VillageMind:
    """Keep one resident's coarse tactic estimates across completed matches."""

    def __init__(self, identity):
        if isinstance(identity, bool) or not isinstance(identity, Integral) or identity < 0:
            raise ValueError("A village mind needs one nonnegative resident ID")
        self.identity = int(identity)
        self.matches = 0
        self.contexts = {}
        self.factions = {}

    def snapshot(self):
        return {"identity": self.identity, "matches": self.matches,
                "contexts": deepcopy(self.contexts), "factions": deepcopy(self.factions)}

    def episode(self, base, context, *, learning):
        return _TacticalPlayer(self, base, context, learning)

    def estimate(self, faction, context, tactic, prior):
        n, mean = self.contexts.get(context, {}).get(tactic, (0, 0.0))
        prior_n, prior_mean = self.factions.get(faction, {}).get(tactic, (0, 0.0))
        reliability = min(2.0, prior_n / 2)
        mean = (prior * 2 + reliability * prior_mean + n * mean) / (2 + reliability + n)
        return mean, n + reliability

    @staticmethod
    def _update(table, context, tactic, observation):
        values = table.setdefault(context, {})
        count, mean = values.get(tactic, (0, 0.0))
        new = (count + 1, mean + (observation - mean) / (count + 1))
        values[tactic] = new
        return {"before_count": count, "before_mean": mean, "after_count": new[0], "after_mean": new[1]}


class _TacticalPlayer:
    """Mutate only the current actor's tactic choices and terminal estimate."""

    def __init__(self, mind, base, context, learning):
        self.mind, self.base, self.learning = mind, base, learning
        self.energy = _value(context, "energy", 68, 0, 100)
        self.hunger = _value(context, "hunger", 36, 0, 100)
        self.fear = _value(context, "fear", 0.25, 0, 1)
        self.win_value = _value(context, "win_value", 1.0, 0.05, 100)
        self.loss_sensitivity = _value(context, "loss_sensitivity", 1.0, 0.05, 100)
        self.time_value = _value(context, "time_value", 0.65, 0, 6)
        values = context.get("outcome_values")
        if values is None:
            values = (self.win_value, 0.18 * self.win_value, -0.42 * self.win_value * self.loss_sensitivity)
        elif isinstance(values, Mapping):
            values = tuple(values.get(key) for key in ("win", "draw", "loss"))
        self.terminal_values = tuple(values)
        if (len(self.terminal_values) != 3 or any(isinstance(value, bool) or not isinstance(value, Real)
                                                 or not isfinite(value) for value in self.terminal_values)
                or not self.terminal_values[0] > self.terminal_values[1] > self.terminal_values[2]):
            raise ValueError("outcome_values must give finite, ordered win, draw, and loss utilities")
        self.win_value = float(self.terminal_values[0])
        prize = _value(context, "prize_coins", 0, 0, float("inf"))
        shortfall = _value(context, "coins_short", 0, 0, float("inf"))
        # The household values a completed goal at 1.45 times its price.
        # Estimate the premium on prize coins that could still fund that goal.
        self.prize_value = prize + 0.45 * min(prize, shortfall)
        self.scale = max(0.5, self.win_value + self.prize_value, abs(self.terminal_values[2]))
        self.choices = []
        self.minutes = None
        self.result = None

    def on_deal(self, view):
        self.base.on_deal(view)

    @staticmethod
    def _observed_evidence(obs):
        living = set(obs["alive"])
        confirmed = any(target in living and outcome == "mafia" for target, outcome in obs["checks"])
        relevant = [event for event in obs["history"] if event["type"] == "talk"
                    and event.get("suspect") in living and event["seat"] != obs["seat"]]
        corroborated = any(e.get("result") == "mafia" and obs.get("trust", {}).get(e["seat"], 0.0) > -0.4
                           for e in relevant)
        conflict = len({e["suspect"] for e in relevant if e.get("result") == "mafia"}) > 1
        return confirmed, corroborated, conflict

    def __call__(self, obs, rng):
        faction, role, phase = (obs[key] for key in ("faction", "role", "phase"))
        confirmed, corroborated, conflict = self._observed_evidence(obs)
        urgent = obs["minutes_left"] <= 7 or len(obs["alive"]) <= 4
        evidence = "grounded" if confirmed or (corroborated and not conflict) else "uncertain"
        context = f"{faction}/{role}/{evidence}"
        trust = obs.get("trust", {})
        skepticism = max(0.0, -sum(trust.values()) / max(1, len(trust)))
        strain = 0.6 * (1 - self.energy / 100) + 0.4 * self.hunger / 100
        decisions = {}
        utilities = {}
        for tactic in TACTICS:
            prior = 0.11 * self.scale
            expected, count = self.mind.estimate(faction, context, tactic, prior) if self.learning else (prior, 0.0)
            uncertainty = 0.23 * self.scale / sqrt(1 + count)
            effort = 0.18 if tactic == "deliberate" else 0.065
            effort_cost = effort * (0.17 + 0.34 * strain + 0.10 * self.time_value)
            cost = effort_cost
            if tactic == "press" and phase == "talk":
                cost += 0.035 * self.time_value * (1 + urgent)
            if tactic == "deliberate":
                fit = 0.061 * (evidence == "uncertain") + 0.056 * conflict + 0.07 * skepticism
                fit += 0.056 * self.fear * min(3, self.loss_sensitivity) * (evidence == "uncertain")
            else:
                fit = 0.073 * (evidence == "grounded") + 0.082 * urgent
                fit += 0.038 * strain + 0.025 * confirmed
            fit *= self.scale
            decisions[tactic] = {"estimated_reward": round(expected, 5), "uncertainty_bonus": round(uncertainty, 5),
                                 "fit": round(fit, 5), "estimated_cost": round(cost, 5),
                                 "effort_cost": round(effort_cost, 5), "effort": effort}
            utilities[tactic] = expected + uncertainty + fit - cost + self.scale * rng.uniform(-0.055, 0.055)
        chosen = max(TACTICS, key=utilities.__getitem__)
        shifts = _SHIFT[faction][chosen]
        weights = tuple(weight + shifts.get(name, 0.0)
                        for name, weight in zip(parameter_names(faction), self.base.weights[faction], strict=True))
        action = decide(obs, rng, weights)
        chosen_stats = decisions[chosen]
        self.choices.append({
            "day": obs["day"], "phase": phase, "role": role, "tactic": chosen, "context": context,
            "expected_utility": round(utilities[chosen], 5),
            "rationale": {"direct_mafia_check": confirmed, "witnessed_report": corroborated,
                          "conflicting_reports": conflict, "skepticism": round(skepticism, 4),
                          "urgency": urgent, "minutes_left": obs["minutes_left"],
                          "energy": round(self.energy, 3), "hunger": self.hunger,
                          "fear": self.fear, "loss_sensitivity": self.loss_sensitivity,
                          "win_value": self.win_value, "prize_value_if_won": self.prize_value, "time_value": self.time_value,
                          "alternatives": decisions},
            "action": deepcopy(action), "effort": chosen_stats["effort"],
            "cost": chosen_stats["effort_cost"],
        })
        self.energy = max(0.0, self.energy - chosen_stats["effort"])
        return action

    def floor_preference(self):
        if self.choices and self.choices[-1]["phase"] == "talk":
            return self.choices[-1]["tactic"]
        return None

    def spend_floor(self, mode, duration):
        row = self.choices[-1]
        effort = {"wait": 0.015, "listen": 0.08, "speak": 0.18, "accuse": 0.22}[mode]
        row["mode"], row["minutes"] = mode, duration
        row["effort"] += effort
        row["cost"] += effort * (0.16 + 0.005 * (100 - self.energy))
        self.energy = max(0.0, self.energy - effort)

    def finish_clock(self, elapsed):
        if self.minutes is None:
            self.minutes = elapsed

    def on_result(self, reward):
        self.base.on_result(reward)
        outcome = float(self.terminal_values[{1.0: 0, 0.5: 1, 0.0: 2}[reward]])
        earned_prize_value = self.prize_value if reward == 1 else 0.0
        match_value = outcome + earned_prize_value
        clock_cost = 0.0022 * self.time_value * (self.minutes or 0)
        effort_cost = sum(row["cost"] for row in self.choices)
        subjective = match_value - clock_cost - effort_cost
        updates = []
        if self.learning:
            self.mind.matches += 1
            by_context, by_faction = {}, {}
            faction = self.base.opening_view["faction"]
            for row in self.choices:
                by_context.setdefault((row["context"], row["tactic"]), []).append(row["cost"])
                by_faction.setdefault(row["tactic"], []).append(row["cost"])
            # The same terminal result is counted only once per context/arm
            # in a match. Differences between arms carry their own effort cost.
            for (context, tactic), costs in by_context.items():
                value = match_value - clock_cost - sum(costs) / len(costs)
                updates.append({"context": context, "tactic": tactic, "sample": value,
                                **self.mind._update(self.mind.contexts, context, tactic, value)})
            for tactic, costs in by_faction.items():
                value = match_value - clock_cost - sum(costs) / len(costs)
                self.mind._update(self.mind.factions, faction, tactic, value)
        self.result = {"learning": self.learning, "payoff": reward, "subjective_utility": round(subjective, 6),
                       "terminal_value": outcome, "earned_prize_value": earned_prize_value, "effort_cost": round(effort_cost, 6),
                       "time_cost": round(clock_cost, 6), "minutes": self.minutes,
                       "choices": self.choices, "updates": updates, "state": self.mind.snapshot()}
