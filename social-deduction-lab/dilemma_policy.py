"""An individual policy gradient for the worker's own four-batch coin return."""

from math import exp, isfinite, sqrt, tanh

from dilemma_arrangements import ACTIVE_TRAITS


FEATURES = ("bias", "previous_partner_choice", "previous_own_choice", "partner_estimate",
            "starting_preference", *ACTIVE_TRAITS)
ROUNDS = 4
STEP_SIZE = .06


def choice_value(choice):
    return {"clean": 1., "skip": -1., None: 0.}[choice]


def features(receipt, profile):
    return (1., choice_value(receipt["previous_partner_action"]), choice_value(receipt["previous_own_action"]),
            2 * receipt["partner_probability"] - 1, tanh(receipt["clean_advantage"]),
            *(profile[trait] / 50 - 1 for trait in ACTIVE_TRAITS))


class DilemmaPolicy:
    """Independent parameters; a fresh policy has exactly the mill's starting preference."""

    def __init__(self, identity):
        if type(identity) is not int or identity not in range(4):
            raise ValueError("A dilemma policy belongs to one of the four workers")
        self.identity = identity
        self.weights = [[0.] * len(FEATURES) for _ in range(ROUNDS)]
        self.mean_returns = [0.] * ROUNDS
        self.episodes = 0

    def episode(self, rng=None):
        return _PolicyEpisode(self, rng)

    def snapshot(self):
        return {"identity": self.identity, "episodes": self.episodes, "decisions": ROUNDS * self.episodes,
                "features": list(FEATURES), "weights": [w.copy() for w in self.weights],
                "mean_returns": self.mean_returns.copy()}

    @classmethod
    def from_snapshot(cls, record):
        policy = cls(record["identity"])
        weights, means, episodes = record["weights"], record["mean_returns"], record["episodes"]
        if (record["features"] != list(FEATURES) or len(weights) != ROUNDS or len(means) != ROUNDS
                or type(episodes) is not int or episodes < 0 or record["decisions"] != ROUNDS * episodes
                or any(len(row) != len(FEATURES) for row in weights)
                or any(not isfinite(v) for row in [*weights, means] for v in row)):
            raise ValueError("Invalid dilemma policy checkpoint")
        policy.weights = [list(row) for row in weights]
        policy.mean_returns = list(means)
        policy.episodes = episodes
        return policy


class _PolicyEpisode:
    """Temporary action gradients are private to one worker in one pairing."""

    def __init__(self, policy, rng):
        self.policy = policy
        self.rng = rng  # Evaluation supplies no randomness and stores no trajectory.
        self.trajectory = []

    def choose(self, receipt, profile):
        if receipt["id"] != self.policy.identity:
            raise ValueError("A worker can only choose from its own observations")
        batch = receipt["observations"]
        x = features(receipt, profile)
        adjustment = sum(w * value for w, value in zip(self.policy.weights[batch], x, strict=True))
        original = receipt["clean_advantage"]
        total = original + adjustment
        probability = 1 / (1 + exp(-max(-40., min(40., total))))
        if self.rng is None:
            clean = total > 0
        else:
            clean = self.rng.random() < probability
            self.trajectory.append((x, int(clean) - probability))
        action = "clean" if clean else "skip"
        base_action = receipt["action"]
        receipt["learning"] = {"base_action": base_action, "base_margin": original, "adjustment": adjustment,
                               "final_margin": total, "training": self.rng is not None}
        receipt["terms"]["trained_policy"] = adjustment
        receipt["action"], receipt["clean_advantage"] = action, total
        if self.rng is not None:
            receipt["reason"] = (f"In training I gave cleaning a {probability:.0%} chance. "
                                 f"On this batch I chose to {action}.")
        elif action != base_action:
            receipt["reason"] = (f"My starting preference was to {base_action}. In batch {batch+1} training "
                                 f"shifted my score for cleaning by {adjustment:+.2f}, "
                                 f"from {original:+.2f} to {total:+.2f}. I chose to {action}.")

    def finish(self, payoffs):
        if self.rng is None:
            return
        if len(payoffs) != ROUNDS or len(self.trajectory) != ROUNDS:
            raise ValueError("Each training episode needs four personal choices and four personal payments")
        # REINFORCE with an undiscounted return-to-go and a baseline computed
        # only from this worker's earlier games at the same batch number.
        step = STEP_SIZE / sqrt(1 + self.policy.episodes / 150)
        remaining = 0
        for batch in reversed(range(ROUNDS)):
            remaining += payoffs[batch]
            previous = self.policy.mean_returns[batch]
            advantage = remaining - previous
            x, action_gradient = self.trajectory[batch]
            if self.policy.episodes:
                weights = self.policy.weights[batch]
                for i, value in enumerate(x):
                    weights[i] += step * advantage * action_gradient * value
            self.policy.mean_returns[batch] += advantage / (self.policy.episodes + 1)
        self.policy.episodes += 1
        self.trajectory.clear()
