from copy import deepcopy
import json
from random import Random
import unittest

from dilemma_arrangements import ACTIVE_TRAITS
from dilemma_policy import DilemmaPolicy
from dilemma_rounds import run_arrangement
from mill_replay import mill_workers
from personality import default_profiles


class DilemmaPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workers = mill_workers(27, 2, default_profiles(), object_influence=1.)
        cls.sliders = {p["id"]: {k: p["profile"][k] for k in ACTIVE_TRAITS} for p in cls.workers[:4]}

    def play(self, **options):
        return run_arrangement(27, 2, self.workers, self.sliders, **options)

    @staticmethod
    def behavior(result):
        return [(d["id"], d["action"], d["payoff"], d["wallet_after"], d["partner_probability"], d["quip"])
                for pair in result["pairs"] for batch in pair["rounds"] for d in batch["decisions"]]

    def test_zero_policy_matches_original_and_training_replays_exactly(self):
        team = {i: DilemmaPolicy(i) for i in range(4)}
        self.assertEqual(self.behavior(self.play()), self.behavior(self.play(policies=team)))
        self.assertTrue(all(p.episodes == 0 for p in team.values()))
        clone = {i: DilemmaPolicy(i) for i in range(4)}
        for seed in range(6):
            self.assertEqual(self.play(policies=team, training=True, episode_seed=seed),
                             self.play(policies=clone, training=True, episode_seed=seed))
        snapshots = {i: p.snapshot() for i, p in team.items()}
        for i, row in snapshots.items():
            self.assertEqual((row["identity"], row["episodes"], row["decisions"]), (i, 18, 72))
            self.assertTrue(any(w != 0 for phase in row["weights"] for w in phase))
        restored = {i: DilemmaPolicy.from_snapshot(json.loads(json.dumps(s))) for i, s in snapshots.items()}
        self.assertEqual(self.play(policies=team, episode_seed=2), self.play(policies=restored, episode_seed=81))
        self.assertEqual(snapshots, {i: p.snapshot() for i, p in team.items()})
        with self.assertRaises(ValueError):
            self.play(policies={0: team[1]})

    def test_hidden_peer_attributes_cannot_change_a_frozen_opening(self):
        trained = {0: DilemmaPolicy(0)}
        for seed in range(8):
            self.play(policies=trained, training=True, episode_seed=seed)
        ordinary = self.play(policies=trained)
        changed = deepcopy(self.workers)
        changed[1].update(coins=999, hunger=100, energy=0)
        changed[1]["practical_trust"][0] = 0
        sliders = {**self.sliders, 1: dict.fromkeys(ACTIVE_TRAITS, 0)}
        other = run_arrangement(27, 2, changed, sliders, policies=trained)
        a, b = (game["pairs"][0]["rounds"][0]["decisions"][0] for game in (ordinary, other))
        for k in ("learning", "terms", "action", "reason"):
            self.assertEqual(a[k], b[k])
        self.assertEqual(trained[0].episodes, 24)

    def test_experimental_reward_changes_learned_actions_and_constant_reward_leaves_no_preference(self):
        # Probe the optimizer using exactly the same observations each time.
        def receipt(batch):
            return {"id": 0, "observations": batch, "previous_partner_action": None, "previous_own_action": None,
                    "partner_probability": .5, "clean_advantage": 0., "action": "skip", "terms": {}}

        for target in ("clean", "skip", None):
            learner = DilemmaPolicy(0)
            for episode_seed in range(100):
                episode = learner.episode(Random(episode_seed))
                payments = []
                for r in range(4):
                    slip = receipt(r)
                    episode.choose(slip, self.sliders[0])
                    payments.append(2 if target is None else 5 * (slip["action"] == target))
                episode.finish(payments)
            if target is None:
                self.assertFalse(any(w for row in learner.weights for w in row))
            else:
                for r in range(4):
                    slip = receipt(r)
                    learner.episode().choose(slip, self.sliders[0])
                    self.assertEqual(slip["action"], target)


if __name__ == "__main__":
    unittest.main()
