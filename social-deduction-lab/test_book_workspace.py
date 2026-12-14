"""Exercise later world additions and export protections through fresh studio processes."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from test_book_studio import EXAMPLE, LAB, example, studio


class BookWorkspaceTests(unittest.TestCase):
    def test_new_world_records_enter_only_the_later_take_and_stale_selection_rolls_back(self):
        with TemporaryDirectory() as folder:
            project = Path(folder)
            path = project / "book.json"
            book = example()
            path.write_text(json.dumps(book), encoding="utf-8")
            studio("select", project, "--seed", "4")
            campaign = project / "campaign.json"
            first = campaign.read_bytes()
            superseded = json.loads(studio("rehearse", project, "--seed", "1", "--json"))

            book["cast"].append({"id": "courier", "name": "The courier", "motive": "Deliver the card.",
                                 "knows": ["delivery"], "priorities": {"deliver": 1}})
            book["facts"].append({"id": "delivery", "text": "The card is in the case."})
            book["locations"].append({"id": "desk", "name": "Desk", "conditions": {"case": "closed"}})
            book["scenes"][1] = {
                "id": "delivery", "title": "Delivery", "location": "desk", "cast": ["courier", "kit"],
                "question": "Will the card arrive?", "opening": "A case arrives.",
                "beats": [{"pressure": "The clock strikes."}],
                "actions": [{"id": "deliver", "actor": "courier", "tag": "deliver", "text": "The courier opens the case.",
                             "share": ["delivery"], "set": {"case": "open"}}],
            }
            path.write_text(json.dumps(book), encoding="utf-8")
            studio("select", project, "--seed", "1", "--take-id", superseded["takeId"], succeeds=False)
            self.assertEqual(campaign.read_bytes(), first)
            audition = json.loads(studio("rehearse", project, "--seed", "1", "--json"))
            self.assertEqual(campaign.read_bytes(), first)
            release, = [event for event in audition["events"] if event.get("action") == "deliver"]
            self.assertEqual(audition["state"]["knowledge"]["kit"]["delivery"], release["id"])
            self.assertEqual(audition["state"]["conditionSources"]["desk"]["case"], release["id"])
            studio("select", project, "--seed", "1", "--take-id", audition["takeId"])
            studio("status", project)
            selections = json.loads(campaign.read_bytes())["takes"]
            self.assertEqual(selections[0], json.loads(first)["takes"][0])
            self.assertNotIn("courier", json.loads(first)["state"]["knowledge"])
            self.assertNotIn("desk", json.loads(first)["state"]["locations"])
            self.assertNotIn("delivery", json.loads(first)["state"]["knowledge"]["kit"])

    def test_intake_source_and_previous_exports_survive_attempted_overwrites(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            project = root / "project"
            source = root / "manuscript.md"
            source.write_bytes(b"Original test manuscript.\n")
            subprocess.run([sys.executable, "-B", str(LAB / "book_intake.py"), "init", str(source),
                            str(project), "--brief", str(EXAMPLE)], check=True, capture_output=True, timeout=20)
            studio("select", project, "--seed", "4")
            draft = root / "draft.md"
            studio("export", project, "--out", str(draft))
            protected = [source, project / "original" / source.name, project / "source.txt", project / "source.json",
                         project / "book.json", project / "campaign.json", draft]
            for output in protected:
                with self.subTest(output=output.name):
                    original = output.read_bytes()
                    studio("export", project, "--out", str(output), succeeds=False)
                    self.assertEqual(output.read_bytes(), original)
            blocked = project / "original" / "new-draft.md"
            studio("export", project, "--out", str(blocked), succeeds=False)
            self.assertFalse(blocked.exists())
