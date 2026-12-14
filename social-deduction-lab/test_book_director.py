import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from book_director import direct_rehearsal
from book_studio import SAVE_NAME, select
from test_book_studio import example


class SupervisedRehearsalTests(unittest.TestCase):
    def test_invalid_promise_preview_is_routed_to_the_director(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            book = example()
            for action in book["scenes"][0]["actions"]:
                if action["id"] == "tell-kit":
                    action["promiseEvents"] = [{"id": "unexpected", "debtor": "kit", "creditor": "bess",
                                                "status": "kept"}]
            (project / "book.json").write_text(json.dumps(book), encoding="utf8")
            result = direct_rehearsal(project, 4)
            self.assertEqual(result["status"], "needsReview")
            self.assertNotIn("preview", result)
            issue, = result["integrity"]["findings"]
            self.assertEqual(issue["code"], "promise_history")
            self.assertTrue(issue["event"])
            self.assertFalse((project / SAVE_NAME).exists())

    def test_handoffs_are_scoped_and_a_preview_does_not_select_a_take(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            (project / "book.json").write_text(json.dumps(example()), encoding="utf8")
            first = direct_rehearsal(project, 4)
            self.assertEqual(first["status"], "preview")
            self.assertFalse((project / SAVE_NAME).exists())
            select(project, 4, first["preview"]["takeId"])
            snapshot = (project / SAVE_NAME).read_bytes()
            second = direct_rehearsal(project, 0)
            self.assertEqual(second["directorBrief"]["branch"]["count"], 1)
            self.assertEqual(second["continuityUpdate"]["branch"]["count"], 2)
            self.assertEqual(second["integrity"]["checkedTakes"], 2)
            actor = second["actorBriefs"]["jo"]
            self.assertNotIn("three-taps", {fact["id"] for fact in actor["knownFacts"]})
            self.assertNotIn("factsByActor", actor)
            self.assertEqual(snapshot, (project / SAVE_NAME).read_bytes())
            select(project, 0, second["preview"]["takeId"])
            self.assertEqual(direct_rehearsal(project, 0)["status"], "complete")
            bad = json.loads((project / SAVE_NAME).read_bytes())
            bad["state"]["knowledge"]["jo"]["three-taps"] = "other-branch:e5"
            (project / SAVE_NAME).write_text(json.dumps(bad), encoding="utf8")
            rejected = direct_rehearsal(project, 0)
            self.assertEqual(rejected["status"], "needsReview")
            self.assertEqual(rejected["integrity"]["status"], "flagged")
            self.assertNotIn("actorBriefs", rejected)
