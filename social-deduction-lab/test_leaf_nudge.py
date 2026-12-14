"""Replay checks for the optional, one-shot invitation to read the silver leaf."""

from collections import Counter
from copy import deepcopy
import unittest

from fantasy_rehearsal import _events, _ready_cast, production
from story_engine import _leaf_question


def perform(seed, rehearsals=0, *, world=17, nudge="leaf-v1"):
    return production(world, seed, rehearsals, 2, answer_rules="source-v1", director_nudge=nudge)


class LeafInvitationTests(unittest.TestCase):
    def test_invitation_depends_on_an_open_keeper_question_and_witness(self):
        question = {"kind": "ask", "id": "e1", "actor": 3, "target": 2, "questionTopic": "map-margin"}
        reading = {"kind": "disclose", "id": "e2", "factId": "lanternhold/fact/map-margin", "witnesses": [2, 3]}
        self.assertEqual(_leaf_question([question], 3, 2), question)
        self.assertIsNone(_leaf_question([question, reading], 3, 2))
        self.assertEqual(_leaf_question([question, dict(reading, witnesses=[3])], 3, 2), question)
        self.assertIsNone(_leaf_question([question, {"kind": "answer", "refs": ["e1"]}], 3, 2))
        self.assertIsNone(_leaf_question([question], 1, 2))
        self.assertIsNone(_leaf_question([question], 3, 1))
        self.assertIsNone(_leaf_question([dict(question, questionTopic="motivation")], 3, 2))

    def test_already_witnessed_reading_is_an_exact_no_op(self):
        control = perform(14, nudge=None)
        self.assertNotIn("directorNudge", control["practice"])
        self.assertEqual(control["story"]["metrics"]["factual_answers"], 1)
        nudged = perform(14)
        self.assertEqual(nudged["story"], control["story"])
        self.assertEqual(nudged["practice"]["directorNudge"], "leaf-v1")

    def test_keeper_can_pass_without_disclosure_or_displacing_the_respondent(self):
        control = perform(5, 1000, nudge=None)["story"]
        nudged = perform(5, 1000)["story"]
        events = list(_events(nudged))
        cues = [e for e in events if e["kind"] == "dm_nudge"]
        self.assertEqual(len(cues), 1)
        cue = cues[0]
        self.assertFalse(cue["accepted"])
        self.assertEqual(cue["target"], 3)
        after = events[events.index(cue) + 1]
        self.assertEqual((after["speaker"], after["answerMode"]), ("Inez", "uncertainty"))
        self.assertEqual(after["questionId"], cue["refs"][0])
        semantic_turns = lambda story: [(e["scene"], e["speaker"], e["kind"], e["text"])
                                         for e in _events(story) if e["kind"] != "dm_nudge"]
        self.assertEqual(semantic_turns(nudged), semantic_turns(control))
        self.assertEqual(nudged["metrics"], control["metrics"])

    def test_out_of_panel_reading_carries_the_question_witness_and_source(self):
        # Regression fixtures exercise the accept path independently of the
        # measured takes 0–31. World 3 gives the archive role to another performer.
        for world, seed, keeper, respondent in ((17, 59, 3, 2), (3, 40, 2, 0)):
            with self.subTest(world=world):
                story = perform(seed, world=world)["story"]
                events = list(_events(story))
                invitations = [e for e in events if e["kind"] == "dm_nudge"]
                self.assertEqual(len(invitations), 1)
                cue = invitations[0]
                self.assertTrue(cue["accepted"])
                self.assertEqual(cue["target"], keeper)
                question = next(e for e in events if e["id"] == cue["refs"][0])
                self.assertEqual((question["actor"], question["target"]), (keeper, respondent))
                start = events.index(cue)
                reading, reply = events[start + 1:start + 3]
                self.assertEqual((reading["kind"], reading["actor"], reading["refs"]), ("disclose", keeper, [cue["id"]]))
                self.assertIn(respondent, reading["witnesses"])
                self.assertEqual((reply["actor"], reply["answerMode"]), (respondent, "fact"))
                self.assertEqual((reply["questionId"], reply["sourceEventId"]), (question["id"], reading["id"]))
                self.assertEqual(story["metrics"]["factual_answers"], 1)
                regular = Counter((e["scene"], e["actor"]) for e in events
                                  if e["actor"] is not None and e["kind"] != "resolve" and e != reading)
                self.assertEqual(regular, Counter((scene, seat) for scene in (1, 2, 3) for seat in range(4)))

    def test_directing_a_frozen_performance_preserves_training(self):
        cast, books = _ready_cast(17, 1000)
        weights, notebooks = [actor.snapshot() for actor in cast], deepcopy(books)
        first = perform(5, 1000)
        control = perform(5, 1000, nudge=None)
        second = perform(5, 1000)
        self.assertEqual(first, second)
        self.assertEqual(first["practice"]["policyDigest"], control["practice"]["policyDigest"])
        self.assertEqual(weights, [actor.snapshot() for actor in cast])
        self.assertEqual(notebooks, books)

    def test_only_the_source_aware_silver_map_accepts_the_nudge(self):
        for chapter, rules, nudge in ((1, None, "leaf-v1"), (2, None, "leaf-v1"),
                                      (1, "source-v1", "leaf-v1"), (2, "source-v1", "unknown")):
            with self.subTest(chapter=chapter, rules=rules, nudge=nudge), self.assertRaises(ValueError):
                production(17, 5, 0, chapter, answer_rules=rules, director_nudge=nudge)


if __name__ == "__main__":
    unittest.main()
