from copy import deepcopy
import unittest

from bicycle_loan import RETURN_CLAIM, run_bicycle_branch, run_bicycle_experiment
from personality import default_profiles


class BicycleLoanTests(unittest.TestCase):
    def setUp(self):
        self.day = 3
        self.lender = {"id": 0, "name": "Nora", "trust": .52, "profile": dict.fromkeys(default_profiles()[0], 50)}
        self.borrower = {"id": 3, "name": "Lin"}
        self.bicycle = {"id": "purchase-2-0", "source": "Nora bought this bicycle on day 2."}
        self.schedule = {"loan_at": 410, "due_at": 450, "returned_at": 480, "work_start": 470,
                         "ride_to_work": 13, "workplace": "mill", "next_request_at": 420, "next_due_at": 460,
                         "next_depart_at": 466, "own_minutes_saved": 8, "borrower_minutes_saved": 8}

    def branch(self, see, cause="blocked_bridge", schedule=None):
        return run_bicycle_branch(self.day, self.lender, self.borrower, self.schedule | (schedule or {}),
                                  self.bicycle, can_see_bridge=see, hidden_cause=cause)

    def test_observation_boundary_and_visible_control(self):
        heard = self.branch(False)
        self.assertEqual(heard, self.branch(False, "missed_turn"))
        blocked, clear = (self.branch(True, cause) for cause in ("blocked_bridge", "missed_turn"))
        for branch in (heard, blocked, clear):
            self.assertEqual(branch["assessment"]["statement"], RETURN_CLAIM)
        self.assertIsNone(heard["assessment"]["sight"])
        self.assertGreater(blocked["assessment"]["credibility"], heard["assessment"]["credibility"])
        self.assertGreater(heard["assessment"]["credibility"], clear["assessment"]["credibility"])
        self.assertGreater(clear["assessment"]["blame"], blocked["assessment"]["blame"])

    def test_synchronized_history_until_decision_and_real_object_handoff(self):
        told, saw = self.branch(False), self.branch(True)
        for i, (left, right) in enumerate(zip(told["events"], saw["events"], strict=True)):
            for key in ("day", "minute", "stage", "object_id"):
                self.assertEqual(left[key], right[key])
            self.assertEqual(left["object_id"], self.bicycle["id"])
            if left["stage"] != "due" and left["stage"] != "decision":
                self.assertEqual(left["text"], right["text"])
            if i < 5:
                self.assertEqual(left["holder"], right["holder"])
                self.assertNotIn("decision", left)
            self.assertEqual("assessment" in right, i == 2)
        self.assertEqual([e["day"] for e in saw["events"]], [3, 3, 3, 3, 4, 4])
        self.assertEqual([e["holder"] for e in saw["events"]], [3, 3, 0, 0, 0, 3])
        self.assertEqual([e["holder"] for e in told["events"]], [3, 3, 0, 0, 0, 0])
        self.assertEqual(told["events"][3]["missed_minutes"], 23)
        self.assertIn("30 minutes late", told["events"][2]["text"])
        self.assertTrue(saw["decision"]["lend"])
        self.assertFalse(told["decision"]["lend"])

    def test_lender_can_believe_the_story_and_still_need_the_bicycle(self):
        generous_schedule = self.branch(True, schedule={"next_depart_at": 495})
        collision = self.branch(True, schedule={"next_depart_at": 450})
        self.assertEqual(generous_schedule["assessment"], collision["assessment"])
        self.assertTrue(collision["assessment"]["accepts"])
        self.assertTrue(generous_schedule["decision"]["lend"])
        self.assertFalse(collision["decision"]["lend"])
        self.assertEqual(generous_schedule["decision"]["terms"]["commute"], 0)
        self.assertIn("10 minutes after", collision["decision"]["reason"])
        self.assertEqual(collision["decision"]["walk_cost"], 8)
        self.assertEqual(collision["decision"]["terms"]["commute"], -8)

    def test_forgiveness_changes_felt_blame_without_changing_what_was_seen(self):
        first = self.branch(False)
        self.lender["profile"]["forgiveness"] = 100
        second = self.branch(False)
        for key in ("sight", "statement", "trust_before", "trust_after", "credibility", "accepts"):
            self.assertEqual(first["assessment"][key], second["assessment"][key])
        self.assertLess(second["assessment"]["blame"], first["assessment"]["blame"])
        self.assertLess(abs(second["decision"]["terms"]["grievance"]), abs(first["decision"]["terms"]["grievance"]))

    def test_replaying_preserves_inputs_and_books_the_same_branch_twice(self):
        args = (930241230938239021345923, self.day, self.lender, self.borrower, self.schedule, self.bicycle)
        original = deepcopy(args)
        play = run_bicycle_experiment(*args)
        self.assertEqual(play["seed"], str(args[0]))
        self.assertEqual(args, original)
        self.assertEqual(run_bicycle_experiment(*args), play)
        self.assertEqual(play["branches"], {"witnessed": self.branch(True), "reported": self.branch(False)})
        self.assertNotIn("trust", play["lender"])
