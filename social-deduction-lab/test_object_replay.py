import unittest

from evening_replay import replay_evening, spectator_event
from personality import default_profiles
from personality_lab import config


class ReplayObjectTests(unittest.TestCase):
    def test_inspector_uses_each_residents_own_receipt(self):
        row = {"minute": 425, "type": "object_intent", "text": "I want to share my roll.",
               "object_id": "one", "actor": 1, "audience": "private", "actors": [1], "witnesses": [1, 2],
               "reason": "This neighbor gave me a roll."}
        self.assertIsNone(spectator_event(row))
        self.assertIsNone(spectator_event({**row, "type": "object_interpretation"}))
        self.assertIsNone(spectator_event({**row, "actor": 2, "audience": "public"}))
        self.assertEqual(spectator_event({**row, "actor": 2})["reason"], row["reason"])
        public = spectator_event({**row, "type": "object_action", "audience": "public", "action": "share"})
        self.assertEqual(public["object_id"], "one")
        self.assertNotIn("reason", public)
        self.assertNotIn("inference", public)

    def test_morning_state_and_pinned_response(self):
        cast = default_profiles()
        ordinary = replay_evening(27, 2, cast, "supper", 90, object_influence=1)
        no_response = replay_evening(27, 2, cast, "supper", 90, object_influence=0)
        self.assertNotEqual(ordinary["checkpoint"], no_response["checkpoint"])
        self.assertEqual(no_response["object_influence"], 0)
        self.assertEqual(config(profiles=cast, object_influence=0)["object_influence"], 0)
        for branch in no_response["branches"]:
            for frame in branch["frames"]:
                self.assertEqual(frame["composure"], frame["base_composure"])
        for branch in ordinary["branches"]:
            events = [e for e in branch["events"] if e["type"] == "object_action"]
            self.assertTrue(events)
            for event in events:
                self.assertIn("holder", event)
                self.assertNotIn("goal", event)
                self.assertNotIn("trust_after", event)
            self.assertTrue(all(e["actor"] == 2 for e in branch["events"] if e["type"] in (
                "object_intent", "object_interpretation")))

    def test_owned_bicycle_survives_the_fork_and_rides_keep_their_own_clock(self):
        replay = replay_evening(27, 3, default_profiles(), "supper", 90, object_influence=1)
        for branch in replay["branches"]:
            bicycle, = branch["opening_objects"]
            self.assertEqual(bicycle["kind"], "bicycle")
            self.assertLessEqual(bicycle["minute"], replay["start"])
            rides = [e for e in branch["events"] if e.get("action") == "use"]
            self.assertTrue(rides)
            self.assertTrue(all(e["object_id"] == bicycle["object_id"] and e["object_kind"] == "bicycle"
                                and e["minute"] > replay["start"] for e in rides))
            self.assertTrue(any(e["walking_minutes"] > e["riding_minutes"] for e in rides))


if __name__ == "__main__":
    unittest.main()
