"""Regression checks for frozen fantasy performances and source-limited cast learning."""

from copy import deepcopy
from random import Random
import unittest
from unittest.mock import patch

from fantasy_rehearsal import (
    _assignment, _available_premise, _events, _learn_heard_lore, _perform, frozen_take, production, rehearse,
)
from fantasy_world import make_plan
from story_engine import NAMES, _brief, _options, run_story
from story_training import Performer


class FantasyRehearsalTests(unittest.TestCase):
    def test_zero_rehearsals_reproduce_the_fresh_performance(self):
        output = production(17, 27, 0)
        self.assertEqual(output["story"], output["baselineStory"])
        self.assertEqual(output["comparison"]["before"], output["comparison"]["after"])
        self.assertEqual(output["brief"], make_plan(17)["brief"])
        self.assertEqual([act["number"] for act in output["actResults"]], [1, 2, 3])
        for actor in output["castLearning"]:
            self.assertEqual((actor["knownBefore"], actor["knownAfter"], actor["practiceChoices"]), (1, 1, 0))
        for act, goal, scene in zip(output["actResults"], output["brief"]["acts"], output["story"]["scenes"]):
            ids = [evt["id"] for evt in scene["events"] if evt["kind"] == goal["criterion"]]
            self.assertEqual((act["met"], act["evidence"]), (bool(ids), ids))

    def test_only_witnessed_cards_can_enter_a_partys_repertoire(self):
        plan = make_plan(17)
        books = [{} for _ in NAMES]
        _assignment(plan, books, 0)
        actor, listener = 0, 1
        fact_id = plan["brief"]["roles"][actor]["privateFactId"]
        private_id = plan["brief"]["roles"][2]["privateFactId"]
        speech = {"id": "e4", "kind": "disclose", "actor": actor, "speaker": NAMES[actor], "factId": fact_id}
        fake_future = {"id": "e5", "kind": "consequence", "actor": None, "factId": private_id}
        _learn_heard_lore({"scenes": [{"events": [speech, fake_future]}]}, books, 1)
        self.assertIn(fact_id, books[listener])
        self.assertNotIn(private_id, books[listener])
        self.assertEqual(books[listener][fact_id]["event"], "e4")
        self.assertEqual(books[listener][fact_id]["speaker"], NAMES[actor])
        premise = _available_premise(plan, books)
        personal = _brief(premise, listener)
        self.assertEqual([card["factId"] for card in personal["studied"]], [fact_id])
        self.assertNotIn("endings", personal)
        self.assertNotIn("intendedEnding", personal)
        offered_facts = set()
        for seed in range(20):
            options = _options(personal, [], 1, Random(seed))
            ways_to_disclose = [op for op in options if op["move"] == "disclose"]
            self.assertEqual(len(ways_to_disclose), 1)
            offered_facts.add(ways_to_disclose[0]["factId"])
        self.assertIn(fact_id, offered_facts)
        self.assertNotIn(private_id, offered_facts)
        with self.assertRaises(ValueError):
            _learn_heard_lore({"scenes": [{"events": [dict(speech, factId=private_id)]}]}, books, 2)

    def test_frozen_cast_transfers_durable_learning_to_a_different_chapter(self):
        one = production(17, 27, 24, 1)
        two = production(17, 99, 24, 2)
        self.assertEqual(one, production(17, 27, 24, 1))
        self.assertEqual(one["practice"]["policyDigest"], two["practice"]["policyDigest"])
        self.assertEqual(one["world"], two["world"])
        self.assertNotEqual(one["brief"]["title"], two["brief"]["title"])
        ids = {card["id"] for card in one["world"]["facts"]}
        for result in (one, two):
            played = {event["id"] for event in _events(result["story"])}
            for record in result["castLearning"]:
                self.assertEqual(record["practiceChoices"], 24 * 3)
                self.assertGreater(record["knownAfter"], record["knownBefore"])
                for card in record["learnedFacts"]:
                    self.assertIn(card["id"], ids)
                    self.assertTrue(card["source"])
                    provenance = card["learnedFrom"]
                    self.assertGreater(provenance["practice"], 0)
                    if provenance["method"] == "heard disclosure":
                        self.assertTrue(provenance["event"])
            for event in _events(result["story"]):
                if "factId" in event:
                    self.assertIn(event["factId"], ids)
                    self.assertTrue(event["loreSource"])
            for act in result["actResults"]:
                self.assertLessEqual(set(act["evidence"]), played)

    def test_changing_the_dms_preferred_ending_cannot_force_the_cast(self):
        plan = make_plan(17)
        cast = [Performer(seat) for seat in range(4)]
        books = [{} for _ in cast]
        _assignment(plan, books, 0)
        expected = _perform(plan, books, cast, 19)
        other = deepcopy(plan)
        other["brief"]["intendedEnding"] = {"key": "wholly different ambition", "title": "", "text": ""}
        self.assertEqual(expected, _perform(other, books, cast, 19))

    def test_borrowed_testimony_can_earn_a_different_verdict_and_a_factual_callback(self):
        show = production(17, 3, 24, 2)
        self.assertEqual(show["baselineStory"]["ending"]["key"], "risk")
        self.assertEqual(show["story"]["ending"]["key"], "third")
        ledger = {event["id"]: event for event in _events(show["story"])}
        clue_id, offer_id = show["story"]["ending"]["refs"]
        clue, offer = ledger[clue_id], ledger[offer_id]
        self.assertTrue(clue["fromNotebook"])
        self.assertEqual(clue["speaker"], "Mira")
        self.assertIn(clue_id, offer["refs"])
        self.assertEqual(offer["speaker"], "Rowan")
        recall = next(e for e in ledger.values() if e["kind"] == "recall" and clue_id in e["refs"])
        self.assertIn(clue["loreQuote"].split(". ", 1)[0].rstrip("."), recall["text"])
        self.assertNotIn("I heard this from", recall["text"])

    def test_bounded_rehearsals_and_known_chapters(self):
        for arguments in ((17, 1, -1), (17, 1, 1001), (17, 2, 0, 0), (17, 1, True)):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                production(*arguments)

    def test_thousand_rehearsals_are_one_run_with_isolated_milestones(self):
        with patch("fantasy_rehearsal.run_story", wraps=run_story) as staged:
            stages = rehearse(17, 1000, [1000, 24, 0, 24])
            zero, fresh, fresh_books = next(stages)
            early, cast, notebooks = next(stages)
            self.assertEqual((zero, early, staged.call_count), (0, 24, 24))
            cast[0].weights["foreign"] = 1000
            notebooks[0].clear()
            final, trained, trained_books = next(stages)
            self.assertEqual((final, staged.call_count), (1000, 1000))
            self.assertEqual(list(stages), [])
        self.assertNotIn("foreign", trained[0].weights)
        for actor in trained:
            self.assertEqual((actor.rehearsals, actor.choices), (1000, 3000))
        locked_books = deepcopy(trained_books)
        locked_cast = [actor.snapshot() for actor in trained]
        plan = make_plan(17, 2)
        show = production(17, 3, 1000, 2)
        self.assertEqual(frozen_take(plan, 3, trained, trained_books), show["story"])
        self.assertEqual(frozen_take(plan, 3, fresh, fresh_books), show["baselineStory"])
        self.assertTrue(all(not book for book in fresh_books))
        self.assertEqual(locked_books, trained_books)
        self.assertEqual(locked_cast, [actor.snapshot() for actor in trained])
        with self.assertRaises(ValueError):
            list(rehearse(17, 1000, [1001]))


if __name__ == "__main__":
    unittest.main()
