"""Private estimates and hidden household risks for the optional village mode."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt
from random import Random


@dataclass
class _Belief:
    yes: float
    no: float
    samples: int = 0
    setbacks: int = 0

    @property
    def probability(self):
        return self.yes / (self.yes + self.no)

    @property
    def deviation(self):
        chance = self.probability
        return sqrt(chance * (1 - chance) / (self.yes + self.no + 1))

    def observe(self, outcome: bool):
        self.samples += 1
        self.yes += int(outcome)
        self.no += int(not outcome)
        self.setbacks += int(outcome)

    def snapshot(self):
        return {"probability": self.probability, "std": self.deviation,
                "samples": self.samples, "setbacks": self.setbacks}


def _prior(probability, strength):
    return _Belief(probability * strength, (1 - probability) * strength)


@dataclass
class PersonalMind:
    """A resident's traits and estimates, with no reference to the real hazards."""

    care: float
    win_value: float
    loss_aversion: float
    cautiousness: float
    decline: _Belief
    other: _Belief
    starts: _Belief
    game_prior: dict[str, float]
    exposures: dict[str, int] = field(default_factory=lambda: dict(accepted=0, declined=0, unavailable=0))
    game_results: dict[str, int] = field(default_factory=lambda: dict(win=0, draw=0, loss=0))
    hardship_cost: int = 0
    repair_debt: int = 0
    setbacks: int = 0
    game_utility: float = 0.0
    tactical_effort: float = 0.0

    @property
    def loss_size(self):
        return (6.6 + self.hardship_cost) / (3 + self.setbacks)

    def expected_regret(self):
        gap = self.decline.probability - self.other.probability
        uncertainty = sqrt(self.decline.deviation**2 + self.other.deviation**2)
        return max(0.0, gap + 0.24 * self.cautiousness * uncertainty) * self.loss_size * self.cautiousness * self.loss_aversion

    def outcome_values(self):
        return {"win": self.win_value, "draw": 0.18 * self.win_value,
                "loss": -0.42 * self.win_value * self.loss_aversion}

    def game_probabilities(self):
        scores = {key: self.game_prior[key] + self.game_results[key] for key in self.game_prior}
        total = sum(scores.values())
        return {key: value / total for key, value in scores.items()}

    def expected_game_value(self):
        p = self.game_probabilities()
        return self.starts.probability * sum(p[key] * value for key, value in self.outcome_values().items())

    def observe_setback(self, status: str, amount: int, debt: int):
        self.exposures[status] += 1
        (self.decline if status == "declined" else self.other).observe(amount > 0)
        self.setbacks += int(amount > 0)
        self.hardship_cost += amount
        self.repair_debt += debt

    def observe_result(self, result: str):
        self.game_results[result] += 1
        value = self.outcome_values()[result]
        self.game_utility += value
        return value

    def beliefs(self):
        game = self.game_probabilities()
        return {"risk_after_decline": self.decline.snapshot(), "risk_without_declining": self.other.snapshot(),
                "game_win_probability": game["win"], "game_draw_probability": game["draw"],
                "game_loss_probability": game["loss"], "game_win_sd": sqrt(game["win"] * (1 - game["win"])
                                                                              / (sum(self.game_prior.values()) + sum(self.game_results.values()) + 1)),
                "games_played": sum(self.game_results.values()), "game_outcomes": self.game_results.copy(),
                "start_probability": self.starts.probability, "start_samples": self.starts.samples,
                "start_sd": self.starts.deviation, "expected_loss_cost": self.loss_size,
                "expected_refusal_cost_gap": self.expected_regret()}

    def snapshot(self):
        return {"traits": {"care": self.care, "win_value": self.win_value, "loss_aversion": self.loss_aversion,
                           "cautiousness": self.cautiousness}, "beliefs": self.beliefs(),
                "exposures": self.exposures.copy(), "hardship_cost": self.hardship_cost,
                "repair_debt": self.repair_debt, "game_utility": self.game_utility,
                "tactical_effort": self.tactical_effort}


def personal_minds(seed, count):
    traits = Random(f"village:{seed}:household-personal-traits")
    priors = Random(f"village:{seed}:household-personal-priors")
    minds = []
    for _ in range(count):
        values = (traits.uniform(0.30, 1.20), traits.uniform(0.75, 1.75),
                  traits.uniform(1.03, 1.74), traits.uniform(0.38, 1.26))
        decline = _prior(priors.uniform(0.29, 0.43), priors.uniform(5.0, 8.0))
        other = _prior(priors.uniform(0.12, 0.21), priors.uniform(5.0, 8.0))
        starts = _prior(priors.uniform(0.62, 0.78), 9.0)
        win, draw = priors.uniform(0.45, 0.60), priors.uniform(0.05, 0.12)
        game = {"win": 7 * win, "draw": 7 * draw, "loss": 7 * (1 - win - draw)}
        minds.append(PersonalMind(*values, decline, other, starts, game))
    return minds


def household_calendar(seed, days, count):
    """Pre-generate exogenous potential losses, without reading any choices."""
    baseline_rates = Random(f"village:{seed}:household-background-rates")
    refusal_rates = Random(f"village:{seed}:household-refusal-rates")
    background = Random(f"village:{seed}:household-background-draws")
    refusal = Random(f"village:{seed}:household-refusal-draws")
    prices = Random(f"village:{seed}:household-repair-costs")
    rates = [(baseline_rates.uniform(0.08, 0.21), refusal_rates.uniform(0.12, 0.29)) for _ in range(count)]
    calendar = []
    for _ in range(days):
        evening = []
        for risk, extra in rates:
            background_cost, refusal_cost = prices.randint(1, 3), prices.randint(1, 3)
            evening.append((background_cost * int(background.random() < risk),
                            refusal_cost * int(refusal.random() < extra)))
        calendar.append(evening)
    return calendar
