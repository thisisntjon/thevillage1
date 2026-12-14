import json
from random import Random
import unittest

from debate_speaker import DebateSpeaker
from evening_replay import checkpoint
from personality import LEGACY_TRAITS, default_profiles, validate_profile, validate_profiles
from test_debate_speaker import NAMES, observation
from village_cast import generate_cast, validate_cast
from villager_humor import humor_style, meeting_quip, mill_quip


class HumorTests(unittest.TestCase):
    def test_starters_are_above_midpoint_and_the_old_seed_still_draws_the_same_workers(self):
        starts = [p["humor"] for p in default_profiles().values()]
        for seed in range(60):
            roster = generate_cast(seed)
            starts.extend(p["personality"]["humor"] for p in roster)
            names = {p["id"]: p["name"] for p in roster}
            styles = [humor_style(i, names) for i in range(8)]
            self.assertEqual(len(set(styles)), 8)
            self.assertEqual(styles, [humor_style(i, json.loads(json.dumps(names))) for i in range(8)])
        self.assertEqual((min(starts), max(starts)), (56, 68))
        first, *_, last = generate_cast(8703)
        self.assertEqual((first["name"], last["name"], last["goal"]), ("Ada", "Pax", "a pair of field boots"))
        self.assertEqual([last["personality"][k] for k in LEGACY_TRAITS], [69, 52, 42, 76, 76, 86])

    def test_six_slider_saves_receive_the_same_humor_as_their_original_cast(self):
        originals = default_profiles()
        def strip(p):
            return {k: p[k] for k in LEGACY_TRAITS}
        self.assertEqual(validate_profiles({i: strip(p) for i, p in originals.items()}), originals)
        roster = generate_cast(8703)
        old_roster = [{**p, "personality": strip(p["personality"])} for p in roster]
        migrated = validate_cast(old_roster)
        self.assertEqual(migrated, roster)
        edits = {p["id"]: {**p["personality"], "assertiveness": 100} for p in old_roster}
        restored = validate_profiles(edits, roster=migrated)
        world = checkpoint(8703, 1, edits, 40, 1140, roster=old_roster[::-1], minute_of_day=960)
        for i in range(8):
            self.assertEqual(restored[i], {**roster[i]["personality"], "assertiveness": 100})
            self.assertEqual((world.people[i].name, world.people[i].personality), (roster[i]["name"], restored[i]))
        for h in (0, 100):
            self.assertEqual(validate_profile({**originals[0], "humor": h})["humor"], h)
        for bad in (-1, 101, True, .5):
            with self.assertRaises(ValueError):
                validate_profile({**originals[0], "humor": bad})

    def test_mill_lines_belong_to_the_observed_actions_and_all_eight_have_a_voice(self):
        for actor in range(8):
            style = humor_style(actor, NAMES)
            spoken = {mill_quip(style, 100, "shift7", own, other) for own in (True, False) for other in (True, False)}
            self.assertEqual(len(spoken), 4)
            self.assertNotIn(None, spoken)
            self.assertIsNone(mill_quip(style, 0, "shift7", True, True))
            for shift in range(24):
                high = mill_quip(style, 90, shift, False, True)
                low = mill_quip(style, 30, shift, False, True)
                if low:
                    self.assertEqual(low, high)
                    alternate = mill_quip(style, 30, shift, False, True, previous=low)
                    self.assertIsNotNone(alternate)
                    self.assertNotEqual(alternate, low)

    def test_the_slider_changes_spoken_words_on_the_same_move_without_drawing_on_policy_rng(self):
        silent = {**default_profiles()[2], "humor": 0}
        comic = {**silent, "humor": 100}
        asides = []
        for seed in range(110):
            uid = f"d2-{seed + 1}"
            a, b = Random(seed), Random(seed)
            plain, p = DebateSpeaker(2).choose(observation(2, uid=uid, personality=silent), a)
            funny, f = DebateSpeaker(2).choose(observation(2, uid=uid, personality=comic), b)
            self.assertEqual((a.getstate(), p["strategy"]), (b.getstate(), f["strategy"]))
            self.assertEqual((plain["claim"], plain["latency"]), (funny["claim"], funny["latency"]))
            self.assertNotIn("quip", plain)
            self.assertNotIn("humor_style", funny)
            if "quip" in funny:
                self.assertEqual(funny["text"], plain["text"] + " " + funny["quip"])
                asides.append(funny)
        self.assertTrue(asides)
        opening = asides[0]
        style = humor_style(2, NAMES)
        self.assertIsNone(meeting_quip(style, 100, opening, [opening], 0., 12))
        self.assertIsNone(meeting_quip(style, 100, opening, [], 0., 3))
        self.assertIsNone(meeting_quip(style, 100, {**opening, "move": "silence"}, [], 0., 12))


if __name__ == "__main__":
    unittest.main()
