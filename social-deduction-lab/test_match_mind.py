"""Tests for private, payoff-driven tactical learning in evening matches."""

from collections import Counter
from random import Random
import unittest

from game import SEATS
from individuals import Individual
from match_mind import VillageMind
from policy import baseline
from village_match import play_evening


ROSTER = tuple(range(30, 38))
CONTEXT = {identity: {"energy": 44 + identity, "hunger": 40, "fear": 0.5,
                      "outcome_values": (5, 0.9, -2.1)} for identity in ROSTER}


def minds():
    return {identity: VillageMind(identity) for identity in ROSTER}


class MatchMindTest(unittest.TestCase):
    def test_prize_changes_private_stakes_and_only_a_winner_learns_its_value(self):
        context = {who: {**personal, "prize_coins": 8, "coins_short": 4} for who, personal in CONTEXT.items()}
        game = play_evening(77, ROSTER, decision_seed=3, minds=minds(), private_context=context)
        for identity, receipt in game["tactics"].items():
            value = 9.8 if game["rewards"][identity] == 1 else 0
            self.assertEqual(receipt["earned_prize_value"], value)
            self.assertAlmostEqual(receipt["subjective_utility"], receipt["terminal_value"] + value
                                   - receipt["effort_cost"] - receipt["time_cost"], places=5)
            for action in receipt["choices"]:
                self.assertEqual(action["rationale"]["prize_value_if_won"], 9.8)

    def test_cold_paired_controls_use_actual_own_payoffs_and_only_one_updates(self):
        enabled, frozen = minds(), minds()
        live = play_evening(77, ROSTER, decision_seed=3, minds=enabled, private_context=CONTEXT)
        control = play_evening(77, ROSTER, decision_seed=3, minds=frozen, private_context=CONTEXT,
                               learn_tactics=False)
        for key in ("timeline", "forecasts", "winner", "duration", "rewards"):
            self.assertEqual(live[key], control[key])

        self.assertEqual(set(live["tactics"]), set(ROSTER))
        for identity, receipt in live["tactics"].items():
            counterpart = control["tactics"][identity]
            payoff = live["rewards"][identity]
            terminal_value = {1.0: 5, 0.5: 0.9, 0.0: -2.1}[payoff]
            self.assertEqual(receipt["payoff"], payoff)
            self.assertEqual(receipt["terminal_value"], terminal_value)
            self.assertEqual(receipt["choices"], counterpart["choices"])
            self.assertFalse(counterpart["updates"])
            self.assertAlmostEqual(receipt["subjective_utility"], terminal_value - receipt["effort_cost"]
                                   - receipt["time_cost"], places=5)
            self.assertLessEqual(receipt["minutes"], live["duration"])
            self.assertEqual(frozen[identity].snapshot(), VillageMind(identity).snapshot())
            self.assertEqual(enabled[identity].matches, 1)
            self.assertEqual(receipt["state"], enabled[identity].snapshot())
            for row in receipt["updates"]:
                self.assertEqual(row["before_count"], 0)
                self.assertEqual(row["after_count"], 1)
                self.assertEqual(row["after_mean"], row["sample"])
            for choice in receipt["choices"]:
                self.assertEqual(set(choice["rationale"]["alternatives"]), {"deliberate", "press"})
                if choice["phase"] == "talk":
                    self.assertIn(choice["mode"], ("wait", "listen", "speak", "accuse"))

    def test_repeated_payoffs_change_choices_in_a_paired_closing_game(self):
        learners = minds()
        for seed in range(90, 102):
            play_evening(seed, ROSTER, decision_seed=700 + seed, minds=learners, private_context=CONTEXT)
        before = {identity: mind.snapshot() for identity, mind in learners.items()}
        control = play_evening(104, ROSTER, decision_seed=804, minds=learners, private_context=CONTEXT,
                               learn_tactics=False)
        self.assertEqual(before, {identity: mind.snapshot() for identity, mind in learners.items()})
        learned = play_evening(104, ROSTER, decision_seed=804, minds=learners, private_context=CONTEXT)

        def distribution(game):
            return Counter(row["tactic"] for report in game["tactics"].values() for row in report["choices"])

        self.assertNotEqual(distribution(learned), distribution(control))
        self.assertNotEqual(learned["timeline"], control["timeline"])
        self.assertTrue(all(mind.matches == 13 for mind in learners.values()))

    def test_tactical_state_stays_private_and_uses_only_the_local_view(self):
        game = play_evening(77, ROSTER, decision_seed=3, minds=minds(), private_context=CONTEXT)
        for event in game["timeline"]:
            self.assertFalse(set(event) & {"tactics", "role_context", "effort_cost", "trust", "checks", "state"})
            if "role" in event:
                self.assertEqual(event["type"], "death")
        for prediction in game["forecasts"]:
            self.assertFalse(set(prediction["public"]) & {"tactics", "memory", "effort_cost"})
            for event in prediction["public"]["history"]:
                self.assertFalse(set(event) & {"tactics", "role_context", "effort_cost", "trust", "checks", "state"})
        shared = VillageMind(30)
        with self.assertRaisesRegex(ValueError, "their own VillageMind"):
            play_evening(77, ROSTER, decision_seed=3, minds={30: shared, 31: shared})

        params = {faction: baseline(faction) for faction in ("town", "mafia")}
        player1 = VillageMind(30).episode(Individual(6, params), CONTEXT[30], learning=True)
        player2 = VillageMind(30).episode(Individual(6, params), CONTEXT[30], learning=True)
        obs = {"seat": 0, "role": "detective", "faction": "town", "phase": "vote",
               "day": 1, "alive": SEATS, "legal": SEATS[1:], "minutes_left": 6,
               "checks": ((1, "mafia"),), "history": (), "team": (), "trust": {1: -0.3}}
        self.assertEqual(player1(obs, Random(21)), player2(dict(obs), Random(21)))
        self.assertEqual(player1.choices, player2.choices)
        self.assertEqual(player1.choices[-1]["context"], "town/detective/grounded")

    def test_optional_feature_does_not_change_archived_mode(self):
        options = {"decision_seed": 3, "max_minutes": 100}
        original = play_evening(77, ROSTER, **options)
        explicit_off = play_evening(77, ROSTER, **options, learn_tactics=False)
        self.assertEqual(original, explicit_off)
        self.assertNotIn("tactics", original)


if __name__ == "__main__":
    unittest.main()
