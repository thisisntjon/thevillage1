import json
import unittest
from unittest.mock import patch

import evening_replay
from evening_replay import FOCUS, checkpoint, replay_evening, spectator_event, state
from village_cast import generate_cast


class GeneratedCastReplayTests(unittest.TestCase):
    def test_generated_cast_survives_reopening_and_both_branches(self):
        roster = generate_cast(8429)
        start = roster[FOCUS]["personality"]["assertiveness"]
        recorded = []
        run = evening_replay.run_branch

        def record_and_run(world, *args, **kwargs):
            inputs = world.match_inputs(1)
            recorded.append((inputs["names"], inputs["participants"], inputs["seed"], inputs["decision_seed"]))
            return run(world, *args, **kwargs)

        with patch.object(evening_replay, "run_branch", record_and_run):
            replay = replay_evening(8429, 1, None, "assertiveness", start, roster=roster)
        self.assertEqual(len(recorded), 2)
        self.assertEqual(recorded[0], recorded[1])
        self.assertEqual(recorded[0][0], {r["id"]: r["name"] for r in roster})
        self.assertEqual(replay["roster"], roster)
        self.assertEqual(replay["branches"][0], replay["branches"][1])
        self.assertIn(roster[FOCUS]["name"], replay["branches"][0]["label"])
        restored_cast = list(reversed(json.loads(json.dumps(replay["roster"]))))
        reopened = replay_evening(8429, 1, None, "assertiveness", start, roster=restored_cast)
        self.assertEqual(reopened, replay)

    def test_checkpoint_identifies_people_and_preserves_personality_edits(self):
        roster = generate_cast(25)
        profiles = {r["id"]: dict(r["personality"]) for r in roster}
        profiles[FOCUS]["tact"] = 0
        replay = replay_evening(25, 1, profiles, "supper", 90, roster=roster)
        person = replay["roster"][FOCUS]
        self.assertEqual(person["personality"]["tact"], 0)
        self.assertNotEqual(roster[FOCUS]["personality"]["tact"], 0)
        self.assertTrue(all(person["name"] in b["label"] for b in replay["branches"]))
        renamed = [dict(r, name="Tamar") if r["id"] == FOCUS else r for r in roster]
        other = replay_evening(25, 1, profiles, "supper", 90, roster=renamed)
        self.assertNotEqual(replay["checkpoint"], other["checkpoint"])

    def test_locations_ballots_and_abstentions_use_the_correct_names(self):
        roster = generate_cast(6)
        names = [r["name"] for r in roster]
        world = checkpoint(6, 1, None, 40, 0, roster=roster)
        self.assertEqual(state(world, 1)["place"], names[FOCUS] + "’s home")
        vote = {"type": "game_votes", "text": "Ballot counted.", "votes": {FOCUS: 5}}
        self.assertIn(f"{names[FOCUS]} voted for {names[5]}.", spectator_event(vote, names)["text"])
        vote["votes"] = {FOCUS: None}
        self.assertIn(f"{names[FOCUS]} abstained.", spectator_event(vote, names)["text"])


if __name__ == "__main__":
    unittest.main()
