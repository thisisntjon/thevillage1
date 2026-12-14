"""A branch integrity observer reports evidence without changing takes or judging dialogue."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from book_sim import initial_state, perform_scene
from book_snitch import audit_project, audit_save, audit_takes
from book_studio import SAVE_NAME, export_draft, fingerprint, read_json, select, take_record, world_of


EXAMPLE = Path(__file__).parent / "examples" / "book-studio" / "book.json"


def cast_takes(book, opening_seed=4):
    opening = perform_scene(book, initial_state(book), 0, opening_seed)
    return [opening, perform_scene(book, opening["state"], 1, 0)]


class BookSnitchTests(unittest.TestCase):
    def test_authored_deception_is_a_valid_take(self):
        book = read_json(EXAMPLE)
        speaker = next(action for action in book["scenes"][0]["actions"] if action["id"] == "tell-kit")
        speaker.update(text="Bess says, “I never heard the three taps.” She pockets the thimble.", share=[])
        takes = cast_takes(book)
        snapshot = deepcopy(takes)
        self.assertEqual(audit_takes(book, takes), {"status": "clear", "checkedTakes": 2, "findings": []})
        self.assertEqual(takes, snapshot)

    def test_swapped_actor_illegal_fact_branch_ref_and_dm_change_have_owners(self):
        book = read_json(EXAMPLE)
        takes = cast_takes(book)
        cue = next(e for e in takes[0]["events"] if e["kind"] == "cue")
        cue["set"] = {"house": "closed"}
        original = next(e for e in takes[0]["events"] if e.get("action") == "tell-kit")
        original.update(actor="jo", refs=["unselected-branch:e4"], share=["invented"], witnesses=["kit", "bess", "jo"])
        takes[0]["state"]["knowledge"]["jo"]["three-taps"] = original["id"]
        findings = audit_takes(book, takes)["findings"]
        alerts = {a["code"]: a for a in findings}
        self.assertEqual(alerts["event_actor"]["event"], original["id"])
        self.assertEqual(alerts["event_share"]["owner"], "actor")
        self.assertEqual(alerts["event_witnesses"]["expected"], ["kit", "bess"])
        self.assertEqual(alerts["event_set"]["owner"], "DM")
        self.assertEqual(alerts["missing_receipt"]["observed"], "unselected-branch:e4")
        leak = next(a for a in findings if a["code"] == "knowledge_receipt" and a["expected"]["actor"] == "jo")
        self.assertFalse(leak["expected"]["known"])
        for alert in alerts.values():
            for field in ("take", "scene", "event", "owner", "expected", "observed", "dmAction"):
                self.assertIn(field, alert)

    def test_a_legal_sequel_from_another_branch_is_flagged(self):
        book = read_json(EXAMPLE)
        silent = cast_takes(book, 0)
        audible = cast_takes(book, 4)
        report = audit_takes(book, [silent[0], audible[1]])
        self.assertEqual(report["status"], "flagged")
        self.assertIn("event_action", {a["code"] for a in report["findings"]})

    def test_export_and_corrupt_checkpoint_use_the_historical_world(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            book = read_json(EXAMPLE)
            packet_path = project / "book.json"
            packet_path.write_text(json.dumps(book), encoding="utf-8")
            self.assertEqual(audit_project(project)["status"], "unverified")
            select(project, 4, None)
            # Kit did not know this new person's initial facts in the older world.
            book["cast"].append({"id": "guest", "name": "Guest", "motive": "Watch", "priorities": {}, "knows": ["three-taps"]})
            packet_path.write_text(json.dumps(book), encoding="utf-8")
            select(project, 0, None)
            draft = project / "draft.md"
            export_draft(project, draft)
            clean = audit_project(project, draft)
            self.assertEqual(clean, {"status": "clear", "checkedTakes": 2, "findings": []})
            changed = draft.read_text(encoding="utf-8").replace("Bess rolls", "Jo steals", 1)
            draft.write_text(changed, encoding="utf-8")
            alert, = audit_project(project, draft)["findings"]
            self.assertEqual(alert["owner"], "renderer")
            self.assertTrue(alert["event"].startswith("last-friday@4:"))
            self.assertIn("Jo steals", alert["observed"]["text"])
            saved = read_json(project / SAVE_NAME)
            saved["state"]["knowledge"]["jo"]["three-taps"] = "last-friday@4:e99"
            (project / SAVE_NAME).write_text(json.dumps(saved), encoding="utf-8")
            alert, = audit_project(project)["findings"]
            self.assertEqual(alert["code"], "knowledge_receipt")
            self.assertEqual(alert["observed"]["receipt"], "last-friday@4:e99")

    def test_missing_evidence_is_unverified(self):
        book = read_json(EXAMPLE)
        for takes in ([], [{}]):
            result = audit_takes(book, takes)
            self.assertEqual(result["status"], "unverified")
            self.assertTrue(result["findings"][0]["observed"])
        with TemporaryDirectory() as directory:
            project = Path(directory)
            (project / "book.json").write_text("{", encoding="utf-8")
            error = audit_project(project)["findings"][0]
            self.assertIn("book.json", error["observed"])

    def test_malformed_snapshots_and_raw_provenance_fail_closed(self):
        book = read_json(EXAMPLE)
        original = cast_takes(book)[:1]
        world = world_of(book)
        ident = fingerprint(world)
        record, state = take_record(book, initial_state(book), 0, 4, ident, None)
        save = {"version": 1, "worlds": {ident: world}, "takes": [record], "state": state}
        self.assertEqual(audit_save(book, save)["status"], "clear")
        for replacement in (None, [], False, dict(save, version=True), dict(save, worlds=[]),
                            dict(save, takes=[]), dict(save, takes=[None]), dict(save, state=None),
                            dict(save, takes=[dict(record, world={})]), dict(save, state={"knowledge": []})):
            with self.subTest(save_type=type(replacement).__name__):
                self.assertNotEqual(audit_save(book, replacement)["status"], "clear")
        self.assertEqual(audit_save(book, save, draft=[])["status"], "unverified")
        for field, bad in (("refs", {}), ("id", []), ("actor", {}), ("kind", []), ("beat", True)):
            broken = deepcopy(original)
            event = next(e for e in broken[0]["events"] if e.get("action") == "tell-kit")
            event[field] = bad
            with self.subTest(field=field):
                self.assertEqual(audit_takes(book, broken)["status"], "flagged")
        no_state = dict(original[0])
        del no_state["state"]
        self.assertEqual(audit_takes(book, [no_state])["status"], "unverified")

    def test_promise_resolution_requires_a_branch_local_opening(self):
        book = read_json(EXAMPLE)
        opener = next(a for a in book["scenes"][0]["actions"] if a["id"] == "thread-silent")
        ending = next(a for a in book["scenes"][1]["actions"] if a["id"] == "count-the-house")
        declaration = {"id": "invite-nell", "debtor": "kit", "creditor": "bess"}
        opener["promiseEvents"] = [dict(declaration, status="open", text="Invite Nell to the next screening.")]
        ending["promiseEvents"] = [dict(declaration, status="missed")]
        self.assertEqual(audit_takes(book, cast_takes(book, 0))["status"], "clear")
        result = audit_takes(book, cast_takes(book, 4))
        alert, = result["findings"]
        self.assertEqual(alert["code"], "promise_history")
        self.assertEqual(alert["scene"], "at-the-splice")
        self.assertIn(alert["event"], alert["observed"])


if __name__ == "__main__":
    unittest.main()
