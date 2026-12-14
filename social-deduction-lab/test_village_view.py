"""Check that village playback releases only recorded, time-appropriate details."""

from copy import deepcopy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

try:
    from village_view import Playback, belief_change, load_replay, tactic_change
except ModuleNotFoundError as error:
    if error.name != "pygame":
        raise
    raise unittest.SkipTest("Pygame is installed with the village viewer") from error


class PlaybackPrivacyTests(unittest.TestCase):
    def test_selected_observation_is_private_and_timed(self):
        afternoon = {"day": 1, "time": 55, "minute": 55, "type": "afternoon_choice",
                     "audience": "private", "witnesses": [1], "selected": "rest", "reason": "Need sleep",
                     "alternatives": [{"action": "work", "score": -1.05}, {"action": "rest", "score": 1.2},
                                      {"action": "social", "score": None}]}
        household = {"day": 1, "time": 70, "minute": 70, "type": "household_feedback",
                     "audience": "private", "witnesses": [1], "text": "Local observation",
                     "status": "declined", "setback": False,
                     "belief_before": {"risk_after_decline": {"probability": .32}},
                     "belief_after": {"risk_after_decline": {"probability": .24}}}
        game = {"day": 1, "time": 80, "minute": 80, "type": "personal_game",
                "audience": "private", "witnesses": [0], "text": "Local result", "outcome": "win"}
        note = {"day": 1, "time": 50, "minute": 50, "type": "invite", "audience": "public", "text": "Hall opens"}
        result = {"frames": [{"minute": 0}, {"minute": 100}], "events": [note, afternoon, household, game],
                  "evenings": [{"day": 1, "deadline": 60, "prize": 8, "reasons": ["Available", "Prefer supper"],
                                "accepted": [True, False], "decision_terms": [{"feasible": True}, {"feasible": True}]}]}
        original = deepcopy(result)
        view = Playback(result)
        view.minute = 54
        self.assertIsNone(view.afternoon_choice(1))
        view.minute = 55
        self.assertEqual(view.afternoon_choice(1), ("Rest", "Need sleep", "Work -1.05  ·  Rest +1.20  ·  Social unavailable"))
        self.assertIsNone(view.afternoon_choice(0))
        view.minute = 59
        self.assertIsNone(view.invitation(1))
        view.minute = 60
        self.assertEqual(view.invitation(1)[:2], ("Declined", "Prefer supper"))
        view.minute = 69
        self.assertIsNone(view.latest_experience(1, "household_feedback"))
        view.minute = 79
        self.assertEqual(view.latest_experience(1, "household_feedback"), household)
        self.assertIsNone(view.latest_experience(0, "household_feedback"))
        self.assertIsNone(view.latest_experience(0, "personal_game"))
        view.minute = 80
        self.assertEqual(view.latest_experience(0, "personal_game"), game)
        self.assertIsNone(view.latest_experience(1, "personal_game"))
        self.assertEqual(view.feed("village"), [note])
        self.assertEqual(view.feed("hall"), [])
        self.assertEqual(result, original)
        self.assertEqual(belief_change(household, "probability", context="risk_after_decline"), "32% → 24%")

    def test_replay_loads_plain_and_gzipped_utf8(self):
        episode = {"people": [{"name": "Éloïse"}], "frames": [{"minute": 0}]}
        with TemporaryDirectory() as directory:
            plain = Path(directory) / "replay.json"
            packed = Path(directory) / "replay.json.gz"
            plain.write_text(json.dumps(episode, ensure_ascii=False), encoding="utf-8")
            with gzip.open(packed, "wt", encoding="utf-8") as handle:
                json.dump(episode, handle, ensure_ascii=False)
            self.assertEqual(load_replay(plain), episode)
            self.assertEqual(load_replay(packed), episode)

    def test_jump_day_rebuilds_reached_events_and_clears_holds(self):
        events = [
            {"type": "game_dawn", "minute": 20, "audience": "public", "text": "Dawn"},
            {"type": "game_result", "minute": 1480, "audience": "public", "text": "Result", "winner": "town"},
            {"type": "personal_game", "minute": 1480, "audience": "private", "text": "Own result", "witnesses": [1]},
            {"type": "game_dawn", "minute": 1500, "audience": "public", "text": "Dawn"},
        ]
        frames = [{"minute": minute, "agents": [{"action": "work"}]} for minute in (0, 1490, 1600)]
        result = {"frames": frames, "events": events}
        view = Playback(result)
        view.minute = 50
        view.jump_day(-1)
        self.assertEqual(view.minute, 50)
        view.jump_day(1)
        self.assertEqual(view.minute, 1490)
        view.jump_day(1)
        self.assertEqual(view.minute, 1490)
        self.assertEqual([event["minute"] for event in view.feed("hall")], [20, 1480])
        self.assertEqual(view.latest_experience(1, "personal_game"), events[2])
        self.assertIsNone(view.latest_experience(0, "personal_game"))
        self.assertTrue(view.advance(1))
        self.assertEqual(view.active_hall["minute"], 1500)
        view.jump_day(-1)
        self.assertEqual(view.minute, 60)
        self.assertEqual([event["minute"] for event in view.feed("hall")], [20])
        self.assertIsNone(view.latest_experience(1, "personal_game"))
        self.assertIsNone(view.active_hall)
        self.assertEqual(view.held_until, 0)

    def test_tactic_caption_reports_the_recorded_update(self):
        tactics = {"updates": [{"tactic": "hold_vote", "before_mean": .03, "after_mean": .01},
                               {"tactic": "invite_evidence", "before_mean": -.12, "after_mean": .08}]}
        self.assertEqual(tactic_change(tactics), "Tactic value  ·  Invite evidence -0.12 → +0.08")


if __name__ == "__main__":
    unittest.main()
