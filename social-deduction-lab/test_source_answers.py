"""Check the experimental answer rules against their source and the archived silver-map take."""

import unittest

from fantasy_rehearsal import _events, production
from silver_map_readthrough import _checkpoint, readthrough
from story_answers import answer_options, factual_credit
from story_engine import NAMES, _brief, run_story
from story_training import digest


class SourceAnswerTests(unittest.TestCase):
    def setUp(self):
        self.premise, self.question, self.disclosure = _checkpoint(17)

    def choices(self, question, ledger):
        seat = question["target"]
        return [
            {**option, "actor": seat, "speaker": NAMES[seat], "kind": "answer"}
            for option in answer_options(_brief(self.premise, seat), question, ledger)
        ]

    def test_readthrough_restores_the_same_question_without_the_other_takes_fact(self):
        exhibit = readthrough(17)
        self.assertEqual((exhibit["asker"], exhibit["speaker"]), ("Theo", "Inez"))
        before, heard, discarded = exhibit["cases"]
        self.assertEqual([case["id"] for case in exhibit["cases"]], ["before", "witnessed", "discarded"])
        self.assertEqual({case["questionId"] for case in exhibit["cases"]}, {self.question["id"]})
        self.assertEqual([case["factualCredit"] for case in exhibit["cases"]], [False, True, False])
        self.assertEqual((before["answerMode"], discarded["answerMode"]), ("uncertainty", "uncertainty"))
        self.assertEqual(before["text"], discarded["text"])
        self.assertIsNone(before["sourceEventId"])
        self.assertIsNone(discarded["sourceEventId"])
        self.assertEqual((heard["sourceSpeaker"], heard["sourceEventId"]), ("Theo", self.disclosure["id"]))
        self.assertEqual(heard["sourceText"], self.disclosure["text"])
        self.assertEqual(exhibit, readthrough(17))

    def test_seed_changes_the_price_and_the_role_assignments_follow_the_world(self):
        for seed, price in ((17, "new moon"), (2, "front door")):
            with self.subTest(seed=seed):
                premise, question, disclosure = _checkpoint(seed)
                exhibit = readthrough(seed)
                heard = exhibit["cases"][1]
                self.assertTrue(heard["factualCredit"])
                self.assertIn(price, heard["text"].lower())
                self.assertIn("year", heard["text"].lower())
                self.assertEqual(exhibit["speaker"], NAMES[premise["owner"]])
                self.assertEqual(exhibit["asker"], NAMES[disclosure["actor"]])
                self.assertEqual(exhibit["question"], question["text"])

    def test_archived_rules_answer_the_witnessed_question_with_the_unrelated_role_motive(self):
        exhibit = readthrough(17)
        archived, witnessed = exhibit["archived"], exhibit["cases"][1]
        self.assertEqual(archived["id"], "archived")
        self.assertEqual(archived["answerRules"], "archive")
        for key in ("questionId", "questionTopic", "setup", "hearingCondition"):
            self.assertEqual(archived[key], witnessed[key])
        self.assertEqual(archived["text"], self.premise["motives"][self.question["target"]])
        self.assertIn("chalk signs", archived["text"])
        self.assertIsNone(archived["sourceEventId"])
        self.assertTrue(archived["legacyAnswerCredit"])
        self.assertFalse(archived["factualCredit"])
        self.assertTrue(witnessed["factualCredit"])

    def test_paraphrased_question_and_second_role_use_their_witnessed_source(self):
        seat = 0
        question = dict(self.question, target=seat, text="What did the old guide put in the rim, Mira?")
        ledger = (question, self.disclosure)
        second = self.choices(question, ledger)[0]
        self.assertEqual(second["answerMode"], "fact")
        self.assertTrue(factual_credit(second, question, ledger, self.premise))
        ranger = self.choices(self.question, (self.question, self.disclosure))[0]
        self.assertNotEqual(ranger["text"], second["text"])

    def test_absent_listener_and_discarded_disclosure_cannot_support_a_claim(self):
        seat = self.question["target"]
        ledger = (self.question, self.disclosure)
        factual = self.choices(self.question, ledger)[0]
        absent = dict(self.disclosure, witnesses=[w for w in self.disclosure["witnesses"] if w != seat])
        for history in ((self.question, absent), (self.question,)):
            with self.subTest(history=history):
                options = self.choices(self.question, history)
                self.assertNotIn("fact", {option["answerMode"] for option in options})
                self.assertFalse(factual_credit(factual, self.question, history, self.premise))

    def test_backstage_notebook_does_not_grant_this_role_a_fact(self):
        seat = self.question["target"]
        brief = _brief(self.premise, seat)
        notebook_card = self.premise["facts"][self.disclosure["actor"]]
        brief["studied"] = [dict(notebook_card, fromNotebook=True)]
        options = answer_options(brief, self.question, (self.question,))
        self.assertNotIn("fact", {option["answerMode"] for option in options})
        self.assertNotIn("new moon", " ".join(option["text"].lower() for option in options))

    def test_candid_challenge_and_refusal_are_available_without_factual_credit(self):
        ledger = (self.question,)
        options = self.choices(self.question, ledger)
        modes = {option["answerMode"] for option in options}
        self.assertLessEqual({"uncertainty", "challenge", "refusal"}, modes)
        self.assertTrue(all(not factual_credit(option, self.question, ledger, self.premise)
                            for option in options))

    def test_uncertainty_can_callback_to_the_rangers_own_joke_in_this_take(self):
        ranger = self.question["target"]
        joke = {"id": "j1", "kind": "aside", "actor": ranger, "speaker": NAMES[ranger],
                "text": self.premise["asides"][ranger], "refs": [], "scene": 1}
        original = self.choices(self.question, (self.question,))[0]
        with_joke = self.choices(self.question, (joke, self.question))[0]
        without_setup = self.choices(self.question, (dict(joke, actor=0, speaker=NAMES[0]), self.question))[0]
        self.assertIn(joke["id"], with_joke["refs"])
        self.assertNotEqual(with_joke["text"], original["text"])
        self.assertEqual(original, without_setup)
        self.assertFalse(factual_credit(with_joke, self.question, (joke, self.question), self.premise))

    def test_document_keeper_can_answer_from_their_private_card(self):
        keeper = self.disclosure["actor"]
        question = dict(self.question, actor=2, speaker=NAMES[2], target=keeper,
                        text="Theo, what must the person who signs the margin do?")
        answer = self.choices(question, (question,))[0]
        self.assertEqual(answer["answerMode"], "fact")
        self.assertEqual(answer["answerFactId"], self.disclosure["factId"])
        self.assertIsNone(answer["sourceEventId"])
        self.assertTrue(factual_credit(answer, question, (question,), self.premise))

    def test_irrelevant_or_forged_replies_receive_no_factual_credit(self):
        ledger = (self.question, self.disclosure)
        factual = self.choices(self.question, ledger)[0]
        motive = self.premise["motives"][self.question["target"]]
        for change in ({"text": motive}, {"answerMode": "motive"}, {"questionId": "another ask"},
                       {"speaker": NAMES[0]},
                       {"sourceEventId": "another disclosure"}, {"sourceSpeaker": "Mira"},
                       {"answerFactId": self.premise["facts"][0]["factId"]}):
            with self.subTest(change=change):
                self.assertFalse(factual_credit(dict(factual, **change), self.question, ledger, self.premise))
        anonymous = dict(factual)
        del anonymous["speaker"]
        self.assertFalse(factual_credit(anonymous, self.question, ledger, self.premise))
        for forged in (dict(self.disclosure, speaker=NAMES[0]),
                       dict(self.disclosure, actor=0, speaker=NAMES[0])):
            history = (self.question, forged)
            with self.subTest(disclosure=forged):
                self.assertFalse(any(factual_credit(reply, self.question, history, self.premise)
                                     for reply in self.choices(self.question, history)))

    def test_archive_story_reproduces_its_digest_and_experimental_story_stages_the_rules(self):
        legacy = dict(self.premise)
        del legacy["answerRules"]
        self.assertEqual(digest(run_story(legacy, 3)),
                         "839c4a9c1e1c454f851630138ace8cbbcba3f133fbe9968c38d4672e1ea867f5")
        for seed, expected_mode, expected_credit in ((14, "fact", 1), (48, "uncertainty", 0)):
            with self.subTest(seed=seed):
                story = run_story(self.premise, seed)
                answers = [e for e in _events(story) if e["kind"] == "answer"]
                self.assertEqual([a["answerMode"] for a in answers], [expected_mode])
                answer = answers[0]
                self.assertIn(answer["questionId"], answer["refs"])
                self.assertEqual(story["metrics"]["answered_questions"], expected_credit)
                self.assertEqual(story["metrics"]["factual_answers"], expected_credit)
                self.assertEqual(story["metrics"]["engaged_replies"], 1)

    def test_public_performance_links_inezs_answer_to_theos_live_reading(self):
        show = production(17, 14, 0, 2, answer_rules="source-v1")
        story = show["story"]
        self.assertEqual(story["metrics"]["factual_answers"], 1)
        events = list(_events(story))
        answer = next(e for e in events if e.get("answerMode") == "fact")
        question = next(e for e in events if e["id"] == answer["questionId"])
        source = next(e for e in events if e["id"] == answer["sourceEventId"])
        self.assertEqual((answer["id"], answer["speaker"]), ("e12", "Inez"))
        self.assertEqual((source["id"], source["speaker"], source["kind"]), ("e4", "Theo", "disclose"))
        self.assertIn(answer["actor"], source["witnesses"])
        self.assertTrue(factual_credit(answer, question, events[:events.index(answer)], self.premise))


if __name__ == "__main__":
    unittest.main()
