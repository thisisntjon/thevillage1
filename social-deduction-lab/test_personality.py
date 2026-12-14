import json
from random import Random
import unittest

from debate_listener import DebateListener
from debate_speaker import DebateSpeaker
from personality import TRAITS, default_profiles, mood, validate_profile, validate_profiles
from test_debate_listener import line, view
from test_debate_meeting import meeting
from test_debate_speaker import observation


class PersonalityTests(unittest.TestCase):
    def test_starting_profiles_are_independent_and_validate_after_json_storage(self):
        profiles = default_profiles()
        self.assertEqual(len({tuple(v.values()) for v in profiles.values()}), 8)
        self.assertEqual(validate_profiles(json.loads(json.dumps(profiles))), profiles)
        profiles[2]["assertiveness"] = 100
        self.assertEqual(default_profiles()[2]["assertiveness"], 45)
        for bad in (-1, 101, True, "25", 0.5):
            with self.assertRaises(ValueError):
                validate_profile({**profiles[2], "attention": bad})
        for bad in ({2: profiles[2]}, {**profiles, "2": profiles[2]}, {**profiles, 8: profiles[2]}):
            with self.assertRaises(ValueError):
                validate_profiles(bad)
        with self.assertRaises(ValueError):
            validate_profile(dict.fromkeys(TRAITS[:-1], 50))

    def test_hunger_is_temporary_and_changes_tone_and_action_using_same_role_and_seed(self):
        profile = default_profiles()[2]
        self.assertEqual(mood(profile, 10, 82)["name"], "settled")
        self.assertEqual(mood(profile, 95, 82)["name"], "irritable")
        self.assertGreater(mood(profile, 95, 82)["strain"], mood({**profile, "composure": 90}, 95, 82)["strain"])
        self.assertGreater(mood(profile, 10, 5)["strain"], mood(profile, 10, 82)["strain"])
        changes, tones = [], {}
        for seed in range(80):
            strategies = []
            for hunger in (10, 95):
                obs = observation(2, personality=profile, hunger=hunger, energy=82)
                public, private = DebateSpeaker(2).choose(obs, Random(seed))
                self.assertEqual(private["temperament"]["hunger"], hunger)
                self.assertNotIn("temperament", public)
                if private["strategy"] == "press":
                    tones[hunger] = private["temperament"]["tone"]
                strategies.append(private["strategy"])
            changes.append(strategies[0] != strategies[1])
        self.assertTrue(any(changes))
        self.assertEqual(tones, {10: "considerate", 95: "blunt"})

    def test_improvisation_changes_bluff_choices_without_access_to_other_cards(self):
        outcomes = []
        for skill in (0, 100):
            profile = {**default_profiles()[2], "improvisation": skill}
            obs = observation(2, personality=profile, faction="mafia", role="mafioso", team=[2, 1])
            choices = [DebateSpeaker(2).choose(obs, Random(seed))[1]["strategy"] for seed in range(80)]
            outcomes.append(choices.count("invent_check"))
            self.assertEqual(DebateSpeaker(2).choose(obs, Random(5)), DebateSpeaker(2).choose(
                {**obs, "referee_roles": {3: "detective"}}, Random(5)))
        self.assertGreater(outcomes[1], outcomes[0])

    def test_listener_uses_attention_and_forgiveness_on_witnessed_conflicts_and_retractions(self):
        first = line("a", 1, "accuse", 3, 1, claim={"kind": "vote", "subject": 1, "value": 3, "day": 1})
        challenge = line("b", 3, "challenge", 1, 1, ref="a",
                         evidence={"kind": "vote", "subject": 1, "value": 2, "day": 1})
        withdraw = line("c", 1, "retract", 1, 1, ref="b")
        weights = []
        for value in (0, 100):
            traits = {**default_profiles()[0], "attention": value, "forgiveness": value}
            obs = view(personality=traits, votes=[{"day": 1, "votes": {1: 2}}])
            belief = DebateListener(0).start_round(obs, 3)
            self.assertFalse(belief.hear(challenge)["verified_contradiction"])
            belief.hear(first)
            saw_it = belief.hear(dict(challenge, uid="b2"))
            withdrew = belief.hear(dict(withdraw, ref="b2"))
            self.assertTrue(saw_it["verified_contradiction"])
            weights.append((saw_it["deltas"][1], withdrew["deltas"][1]))
        self.assertGreater(weights[1][0], weights[0][0])
        self.assertLess(weights[1][1], weights[0][1])

    def test_only_inez_changes_her_bid_for_an_open_floor(self):
        def rounds(assertiveness):
            profiles = default_profiles()
            profiles[2]["assertiveness"] = assertiveness
            contexts = {i: {"personality": p, "hunger": 48, "energy": 71} for i, p in profiles.items()}
            return [meeting(decision=seed, mode="speeches", private_context=contexts, max_days=1)["debate_rounds"][0]
                    for seed in range(8)]

        quiet, bold = rounds(0), rounds(100)
        first = lambda group: [r["turns"][0]["public"]["actor"] for r in group]
        self.assertGreater(first(bold).count(2), first(quiet).count(2))
        for low, high in zip(quiet, bold):
            self.assertEqual(low["opening"], high["opening"])
            for turn in low["turns"] + high["turns"]:
                self.assertNotIn("personality", turn["public"])
                self.assertNotIn("floor_bid", turn["public"])


if __name__ == "__main__":
    unittest.main()
