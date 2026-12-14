from copy import deepcopy
from itertools import combinations
import json
import unittest

from dilemma_arrangements import ACTIVE_TRAITS
from dilemma_rounds import run_arrangement
from mill_replay import mill_workers
from mill_shift import PAY
from personality import default_profiles


class DilemmaRoundsTests(unittest.TestCase):
    def setUp(self):
        self.workers = mill_workers(27, 2, default_profiles())
        self.profiles = {p["id"]: {trait: p["profile"][trait] for trait in ACTIVE_TRAITS}
                         for p in self.workers[:4]}

    def play(self):
        return run_arrangement(27, 2, self.workers, self.profiles)

    def test_six_private_pairs_independent_starts_and_four_settled_rounds(self):
        result = self.play()
        self.assertEqual([p["workers"] for p in result["pairs"]], [list(pair) for pair in combinations(range(4), 2)])
        self.assertEqual(result["round_count"], 4)
        for pair in result["pairs"]:
            self.assertEqual(len(pair["rounds"]), 4)
            wallets = {i: self.workers[i]["coins"] for i in pair["workers"]}
            for n, batch in enumerate(pair["rounds"]):
                self.assertEqual(batch["number"], n + 1)
                self.assertEqual(batch["minute"], result["first_minute"] + result["round_minutes"] * n)
                self.assertEqual(batch["end_minute"] - batch["minute"], result["round_minutes"])
                self.assertEqual(batch["next_shift"], n < 3)
                self.assertEqual(batch["continuation_chance"], int(n < 3))
                for pos, receipt in enumerate(batch["decisions"]):
                    actor, peer = pair["workers"][pos], pair["workers"][1-pos]
                    self.assertEqual(receipt["id"], actor)
                    self.assertEqual(receipt["observations"], n)
                    self.assertEqual(receipt["wallet_before"], wallets[actor])
                    payment = PAY[receipt["action"], batch["decisions"][1-pos]["action"]]
                    wallets[actor] += payment
                    self.assertEqual(receipt["payoff"], payment)
                    self.assertEqual(receipt["wallet_after"], wallets[actor])
                    if n == 0:
                        self.assertEqual(receipt["partner_probability"], self.workers[actor]["practical_trust"][peer])
                        self.assertIsNone(receipt["previous_own_action"])
                        self.assertIsNone(receipt["previous_quip"])
                    else:
                        before = pair["rounds"][n-1]["decisions"]
                        self.assertEqual(receipt["previous_partner_action"], before[1-pos]["action"])
                        self.assertEqual(receipt["partner_probability"], before[pos]["estimated_after"])
                        self.assertEqual(receipt["previous_quip"], before[pos]["heard_quip"])

    def test_partner_hidden_edits_cannot_change_first_sealed_decision_or_other_pairs(self):
        before = self.play()
        self.profiles[1] = dict.fromkeys(ACTIVE_TRAITS, 0)
        self.workers[1]["practical_trust"][0] = 0
        after = self.play()
        for old, new in zip(before["pairs"], after["pairs"], strict=True):
            if 1 not in old["workers"]:
                self.assertEqual(old, new)
                continue
            i = 1 - old["workers"].index(1)
            original, alternative = (p["rounds"][0]["decisions"][i] for p in (old, new))
            for key in ("action", "terms", "reason", "clean_advantage", "partner_probability", "observations"):
                self.assertEqual(original[key], alternative[key], key)

    def test_replay_does_not_modify_inputs_or_depend_on_worker_order(self):
        original_workers, original_profiles = deepcopy(self.workers), deepcopy(self.profiles)
        outcome = self.play()
        self.assertEqual((self.workers, self.profiles), (original_workers, original_profiles))
        self.assertEqual(outcome, json.loads(json.dumps(outcome)))
        self.assertEqual(outcome, run_arrangement(27, 2, self.workers[::-1], self.profiles))

    def test_values_must_be_integers_on_all_four_active_sliders(self):
        for invalid in (-1, 101, False, 5.0):
            self.profiles[2]["humor"] = invalid
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                self.play()
        del self.profiles[2]["humor"]
        with self.assertRaises(ValueError):
            self.play()


if __name__ == "__main__":
    unittest.main()
