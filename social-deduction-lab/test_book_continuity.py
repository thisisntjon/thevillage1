"""Keep branch memory, public promises and private actors' views separate."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from book_continuity import continuity_brief, continuity_review
from book_studio import load_workspace, select
from test_book_studio import example, studio


def promise_book():
    book = example()
    book["metadata"] = {"openQuestions": ["Which initials were actually on the can?"]}
    promise = {"id": "show-reel", "debtor": "kit", "creditor": "bess"}
    for action in book["scenes"][0]["actions"]:
        if action["id"] == "tell-kit":
            action["promiseEvents"] = [dict(promise, status="open", text="Kit will screen Nell's reel.")]
    for action in book["scenes"][1]["actions"]:
        if action["id"] in ("let-the-song-through", "let-the-silence-stand"):
            status = "kept" if action["id"] == "let-the-song-through" else "missed"
            action["promiseEvents"] = [dict(promise, status=status)]
    return book


class ContinuityTests(unittest.TestCase):
    def test_interpretation_is_private_inference_with_a_source(self):
        with TemporaryDirectory() as folder:
            project = Path(folder)
            book = example()
            book["scenes"][1]["interpretations"] = [{"actor": "kit", "alternatives": [
                {"id": "wants-company", "text": "Maybe she wants company.",
                 "evidence": [{"action": "tell-kit", "weight": 1}]},
                {"id": "wants-space", "text": "Maybe she wants to be alone."}]}]
            (project / "book.json").write_text(json.dumps(book), encoding="utf8")
            select(project, 4, None)
            select(project, 0, None)
            packet, save = load_workspace(project)
            owner = continuity_brief(packet, save, "kit")
            belief = owner["privateInterpretation"]
            self.assertEqual(belief["id"], "wants-company")
            self.assertTrue(belief["evidence"][0]["event"].startswith("last-friday@"))
            self.assertNotIn("wants-company", {f["id"] for f in owner["knownFacts"]})
            self.assertNotIn(belief["text"], json.dumps(continuity_brief(packet, save, "jo")))
            self.assertNotIn(belief["text"], json.dumps(save["takes"][-1]["events"]))
            self.assertEqual(continuity_review(packet, save)["lastScene"]["privateInterpretations"]["kit"], belief)

    def test_only_the_director_receives_the_full_schedule(self):
        with TemporaryDirectory() as folder:
            project = Path(folder)
            book = example()
            scene = book["scenes"][0]
            scene["departures"] = [{"actor": "bess", "at": "18:00"}]
            for beat in scene["beats"]:
                beat["at"] = "17:55"
            (project / "book.json").write_text(json.dumps(book), encoding="utf8")
            packet, save = load_workspace(project)
            dm = continuity_brief(packet, save)["nextScene"]
            self.assertEqual(dm["beatTimes"], ["17:55"] * len(scene["beats"]))
            self.assertEqual(dm["departures"], scene["departures"])
            self.assertNotIn("18:00", json.dumps(continuity_brief(packet, save, "kit")))

    def test_an_absent_party_learns_the_resolution_only_when_told(self):
        with TemporaryDirectory() as folder:
            project = Path(folder)
            book = promise_book()
            scene = {"id": "report", "title": "The following day", "location": "booth", "cast": ["bess", "kit"],
                     "opening": "Kit meets Bess.", "question": "What happened to the reel?",
                     "beats": [{"pressure": "Bess asks about the screening."}],
                     "actions": [{"id": "tell-bess", "actor": "kit", "tag": "answer", "text": "Kit tells her.",
                                  "promiseEvents": [{"id": "show-reel", "debtor": "kit", "creditor": "bess",
                                                     "status": "kept", "acknowledges": True}]}]}
            book["scenes"].append(scene)
            packet = project / "book.json"
            packet.write_text(json.dumps(book), encoding="utf8")
            select(project, 4, None)
            select(project, 0, None)
            actor_view = lambda: continuity_brief(*load_workspace(project), "bess")["promises"][0]
            self.assertEqual(actor_view()["status"], "open")
            scene["actions"][0]["actor"] = "bess"
            packet.write_text(json.dumps(book), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "lacks a receipt"):
                select(project, 0, None)
            scene["actions"][0]["actor"] = "kit"
            packet.write_text(json.dumps(book), encoding="utf8")
            select(project, 0, None)
            informed = actor_view()
            self.assertEqual(informed["status"], "kept")
            self.assertEqual([r["scene"] for r in informed["history"]], ["last-friday", "report"])
            self.assertTrue(informed["history"][-1]["acknowledges"])

    def test_dm_handoff_and_scoped_memory_across_two_branches_and_restart(self):
        for seed, expected in ((0, "missed"), (4, "kept")):
            with self.subTest(seed=seed), TemporaryDirectory() as folder:
                project = Path(folder)
                book = promise_book()
                (project / "book.json").write_text(json.dumps(book), encoding="utf8")
                self.assertIsNone(continuity_review(*load_workspace(project))["lastScene"])
                select(project, seed, None)
                brief = json.loads(studio("brief", project, "--json"))
                self.assertEqual(brief["nextScene"]["question"], book["scenes"][1]["question"])
                self.assertEqual(brief["authorQuestions"], book["metadata"]["openQuestions"])
                self.assertEqual(brief["promises"][0]["status"], "open")
                kit = json.loads(studio("brief", project, "--actor", "kit", "--json"))
                self.assertTrue(kit["knownFacts"][0]["source"]["event"].startswith("last-friday@"))
                jo = json.loads(studio("brief", project, "--actor", "jo", "--json"))
                self.assertEqual(jo["knownFacts"], [])
                self.assertEqual(jo["promises"], [])
                self.assertNotIn("three-taps", json.dumps(jo))
                self.assertNotIn("Which initials", json.dumps(jo))
                select(project, 0, None)
                book, save = load_workspace(project)
                dm = continuity_brief(book, save)
                self.assertIsNone(dm["nextScene"])
                self.assertEqual(dm["promises"][0]["status"], expected)
                self.assertEqual(continuity_brief(book, save, "bess")["promises"][0]["status"], "open")
                update = json.loads(studio("review", project, "--json"))["lastScene"]
                self.assertEqual(update["promiseEvents"][0]["status"], expected)
                self.assertEqual(update["promiseEvents"][0]["takeId"], save["takes"][-1]["takeId"])

    def test_legacy_and_append_only_world_extension(self):
        with TemporaryDirectory() as folder:
            project = Path(folder)
            packet = project / "book.json"
            book = example()
            packet.write_text(json.dumps(book), encoding="utf8")
            select(project, 4, None)
            saved = (project / "campaign.json").read_bytes()
            book["facts"].append({"id": "bell", "text": "There was a bell."})
            book["cast"].append(dict(book["cast"][0], id="porter", name="The porter", knows=["bell"]))
            packet.write_text(json.dumps(book), encoding="utf8")
            dm = continuity_brief(*load_workspace(project))
            self.assertEqual(dm["factsByActor"]["porter"][0]["id"], "bell")
            self.assertEqual(dm["promises"], [])
            self.assertNotIn("bell", json.dumps(continuity_brief(*load_workspace(project), "jo")))
            self.assertEqual(saved, (project / "campaign.json").read_bytes())

    def test_invalid_promise_and_impossible_closure_fail_before_selection(self):
        with TemporaryDirectory() as folder:
            project = Path(folder)
            file = project / "book.json"
            original = promise_book()
            invalid = deepcopy(original)
            invalid["scenes"][0]["actions"][-1]["promiseEvents"][0]["creditor"] = "jo"
            file.write_text(json.dumps(invalid), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "creditor"):
                load_workspace(project)
            book = deepcopy(original)
            del book["scenes"][0]["actions"][-1]["promiseEvents"]
            file.write_text(json.dumps(book), encoding="utf8")
            select(project, 4, None)
            saved = (project / "campaign.json").read_bytes()
            with self.assertRaisesRegex(ValueError, "no matching open commitment"):
                select(project, 0, None)
            self.assertEqual(saved, (project / "campaign.json").read_bytes())
