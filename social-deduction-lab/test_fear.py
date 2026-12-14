import unittest
from unittest.mock import patch

from fear import personal_minds
from village import BASE_POLICY, _Village, simulate


ACCEPT = [(*BASE_POLICY[:-1], -100.0)] * 8
DECLINE = [(*BASE_POLICY[:-1], 100.0)] * 8


class FearTest(unittest.TestCase):
    def test_fear_disabled_preserves_legacy_results(self):
        expected = simulate(0, 3)
        self.assertEqual(expected, simulate(0, 3, fear=False, fear_response=False, learn_tactics=False))
        self.assertNotIn("fear", expected["final"][0])

    def test_deliberate_refusal_alone_gets_conditional_loss(self):
        potential = [[(1, 2)] * 8]
        with patch("village.household_calendar", return_value=potential):
            unavailable = simulate(0, 1, invite=620, fear=True, policies=ACCEPT)["evenings"][0]["household_outcomes"][0]
            late = simulate(8, 1, invite=735, fear=True, policies=ACCEPT)["evenings"][0]["household_outcomes"][4]
            declined = simulate(0, 1, invite=1140, fear=True, policies=DECLINE)["evenings"][0]["household_outcomes"][0]
        self.assertEqual((unavailable["status"], unavailable["cost"]), ("unavailable", 1))
        self.assertFalse(late["arrived"])
        self.assertEqual((late["status"], late["cost"]), ("accepted", 1))
        self.assertEqual((declined["status"], declined["cost"]), ("declined", 3))
        self.assertEqual(late["belief_after"]["risk_after_decline"]["samples"], 0)
        self.assertEqual(unavailable["belief_after"]["risk_after_decline"]["samples"], 0)
        self.assertEqual(declined["belief_after"]["risk_after_decline"]["samples"], 1)
        self.assertNotIn("background_cost", declined)
        self.assertNotIn("refusal_cost", declined)

    def test_an_uneventful_cancellation_updates_hazard_but_not_match_belief(self):
        with patch("village.household_calendar", return_value=[[(0, 0)] * 8]):
            result = simulate(0, 1, invite=1140, fear=True, policies=DECLINE, trace=True)
        evening = result["evenings"][0]
        self.assertFalse(evening["started"])
        for row in evening["household_outcomes"]:
            self.assertFalse(row["setback"])
            before = row["belief_before"]["risk_after_decline"]
            after = row["belief_after"]["risk_after_decline"]
            self.assertLess(after["probability"], before["probability"])
            self.assertEqual(after["samples"], 1)
        self.assertTrue(all(row["outcome"] is None and row["utility"] == 0 for row in evening["personal_game"]))
        self.assertTrue(all(person["fear"]["beliefs"]["games_played"] == 0 for person in result["final"]))
        events = [event for event in result["events"] if event["type"] == "household_feedback"]
        self.assertEqual(len(events), 8)
        self.assertTrue(all(event["audience"] == "private" and event["witnesses"] == [event["id"]] for event in events))

    def test_only_invitation_risk_term_is_ablated_in_a_matched_history(self):
        yes = simulate(0, 1, invite=1140, fear=True, policies=ACCEPT, trace=True)
        no = simulate(0, 1, invite=1140, fear=True, fear_response=False, policies=ACCEPT)
        first_yes, first_no = yes["evenings"][0], no["evenings"][0]
        self.assertEqual(first_yes["public"], first_no["public"])
        for key in ("household_outcomes", "personal_game", "payouts", "cash_after_game"):
            self.assertEqual(first_yes[key], first_no[key])
        self.assertEqual(yes["utility"], no["utility"])
        trace_game = [e for e in yes["events"] if e["type"] == "personal_game"]
        self.assertEqual(len(trace_game), 8)
        for a, b in zip(first_yes["decision_terms"], first_no["decision_terms"], strict=True):
            self.assertGreater(a["amounts"]["nonattendance_risk"], 0)
            self.assertEqual(b["amounts"]["nonattendance_risk"], 0)
            self.assertEqual({k: v for k, v in a["amounts"].items() if k != "nonattendance_risk"},
                             {k: v for k, v in b["amounts"].items() if k != "nonattendance_risk"})
        for own, components in zip(first_yes["personal_game"], yes["utility_components"], strict=True):
            self.assertEqual(own["utility"], components["game"])
            self.assertEqual(own["utility"], own["tactics"]["terminal_value"])
            self.assertEqual(-own["tactical_effort"], components["tactical_effort"])

    def test_paid_and_unpaid_setbacks_provide_the_same_evidence(self):
        paid, debt = personal_minds(413, 1)[0], personal_minds(413, 1)[0]
        paid.observe_setback("accepted", 2, 0)
        debt.observe_setback("accepted", 2, 2)
        self.assertEqual(paid.beliefs(), debt.beliefs())
        self.assertEqual(debt.repair_debt, 2)
        self.assertEqual(debt.hardship_cost, 2)

    def test_same_afternoon_offer_changes_with_private_energy(self):
        def choose(energy):
            world = _Village(4, 1, 8, 1020, [BASE_POLICY] * 8, True, True, True, True)
            resident = world.people[0]
            world.now = resident.t = 930
            resident.mode, resident.hunger, resident.energy, resident.interest = "idle", 30, energy, 0.45
            job = world.calendar[0]["jobs"][resident.id]
            world.calendar[0]["jobs"][resident.id] = (*job[:3], 0.95, *job[4:])
            action = world.afternoon_choice(resident, 1)
            event = world.events[-1]
            self.assertEqual(event["type"], "afternoon_choice")
            self.assertEqual(event["audience"], "private")
            self.assertEqual(event["witnesses"], [resident.id])
            self.assertEqual(sum(resident.afternoon_choices.values()), 1)
            self.assertEqual(event["selected"], action)
            self.assertIsNone(event["alternatives"][0]["score"])
            for row in event["alternatives"][1:]:
                self.assertAlmostEqual(row["score"], sum(row["components"].values()))
            return action

        self.assertEqual(choose(42), "rest")
        self.assertEqual(choose(88), "social")


if __name__ == "__main__":
    unittest.main()
