"""Matched audience tests using the public Book Studio example."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from book_continuity import continuity_brief
from book_sim import initial_state, perform_scene, validate_book
from book_snitch import audit_project, audit_takes, check_events
from book_studio import load_workspace, select
from test_book_beliefs import continue_take, opening, packet
from test_book_studio import example


def question_packet(listeners):
    book = packet()
    scene = book["scenes"][1]
    scene["earshot"] = list(listeners)
    scene["earshotText"] = {"bess": "Bess stops within earshot."}
    scene["interpretations"][0]["fixedInterpretation"] = "wants-space"
    for action, tag in zip(scene["actions"][:2], ("offer", "ask")):
        action.update(requiresInterpretation="wants-space", tag=tag, spoken=True)
    scene["actions"][0]["text"] = "Would you like a hand?"
    scene["actions"][1]["text"] = "Would you like a minute?"
    scene["audienceResponses"] = [{"actor": "kit", "listener": "bess", "tag": "offer", "weight": 0.5}]
    return book


def exit_packet(listeners, spoken=True):
    book = example()
    book["facts"].append({"id": "misgiving", "text": "Bess privately doubts the plan."})
    scene = book["scenes"][0]
    scene["earshot"] = list(listeners)
    scene["beats"].append({"pressure": "The foyer falls quiet."})
    scene["actions"] = [
        {"id": "goodbye", "actor": "bess", "tag": "goodbye",
         "text": "That's my sister Nell singing." if spoken else "Bess points to Nell's name on the sleeve.",
         "leaveScene": True, "spoken": spoken, "share": ["three-taps"], "observe": ["misgiving"]},
        {"id": "record-it", "actor": "kit", "tag": "record", "text": "Kit writes down the singer's name.",
         "knows": ["three-taps"], "requiresAbsent": ["bess"]},
    ]
    return book


class EarshotTests(unittest.TestCase):
    def test_same_belief_and_rng_allow_different_actions_under_a_recognized_audience(self):
        alone, public = question_packet([]), question_packet(["bess"])
        first = opening(alone)
        self.assertEqual(first, opening(public))
        shifts, alternatives = [], set()
        for seed in range(24):
            private = continue_take(alone, first, seed)
            heard = continue_take(public, first, seed)
            belief = private["state"]["interpretations"]["kit"]
            self.assertEqual(belief, heard["state"]["interpretations"]["kit"])
            self.assertEqual((belief["id"], belief["fixedInterpretation"]), ("wants-space", "wants-space"))
            self.assertIn("tell-kit", [e["action"] for e in belief["consideredEvidence"]])
            self.assertNotIn(belief["text"], json.dumps(heard["events"]))
            question, answer = [e for e in heard["events"] if e["kind"] == "act"]
            private_question, private_answer = [e for e in private["events"] if e["kind"] == "act"]
            self.assertEqual(question["audienceResponses"], [
                dict(public["scenes"][1]["audienceResponses"][0], event=heard["events"][0]["id"])])
            self.assertIn(heard["events"][0]["id"], question["refs"])
            self.assertIn("bess", question["witnesses"])
            self.assertNotIn("bess", answer["witnesses"])
            self.assertNotIn("audienceResponses", private_question)
            self.assertNotIn("audienceResponses", answer)
            if question["action"] == private_question["action"]:
                self.assertEqual(answer["action"], private_answer["action"])
            else:
                shifts.append(seed)
            alternatives.add(question["action"])
            self.assertEqual(audit_takes(public, [first, heard])["status"], "clear")
        self.assertTrue(shifts)
        self.assertEqual(alternatives, {"ask-needs-help", "ask-wants-space"})

    def test_passive_listener_only_gets_spoken_disclosures_and_exit_immediately_ends_attendance(self):
        for listeners, spoken in ((["jo"], True), (["jo"], False), ([], True)):
            book = exit_packet(listeners, spoken)
            found_same_beat = False
            for seed in range(8):
                take = perform_scene(book, initial_state(book), 0, seed)
                goodbye, record = [e for e in take["events"] if e["kind"] == "act"]
                self.assertTrue(goodbye["leaveScene"])
                self.assertIn(goodbye["id"], record["refs"])
                self.assertEqual(record["witnesses"], ["kit"])
                self.assertTrue(all(e["actor"] != "jo" for e in take["events"]))
                self.assertEqual([e["id"] for e in take["events"] if "jo" in e["witnesses"]],
                                 [goodbye["id"]] if listeners and spoken else [])
                self.assertEqual(take["state"]["knowledge"]["jo"],
                                 {"three-taps": goodbye["id"]} if listeners and spoken else {})
                self.assertEqual(take["state"]["knowledge"]["bess"]["misgiving"], goodbye["id"])
                self.assertNotIn("misgiving", take["state"]["knowledge"]["kit"])
                self.assertEqual(audit_takes(book, [take])["status"], "clear")
                found_same_beat |= goodbye["beat"] == record["beat"]
            self.assertTrue(found_same_beat)

    def test_audit_rejects_unheard_private_events_forged_audience_and_offstage_turns(self):
        book = exit_packet(["jo"])
        scene, state = book["scenes"][0], initial_state(book)
        wrong = perform_scene(book, state, 0, 2)
        wrong["events"][0]["earshot"] = []
        goodbye, record = [e for e in wrong["events"] if e["kind"] == "act"]
        record["witnesses"].extend(["jo", "bess"])
        record["refs"].remove(goodbye["id"])
        wrong["state"]["knowledge"]["jo"]["misgiving"] = goodbye["id"]
        issues = []
        check_events(wrong, wrong["events"], scene, state["knowledge"], set(), issues)
        self.assertTrue({"audience_setup", "invalid_witness_scope", "missing_exit_receipt"}
                        <= {entry["code"] for entry in issues})
        record.update(actor="bess")
        codes = {e["code"] for e in audit_takes(book, [wrong])["findings"]}
        self.assertTrue({"offstage_turn", "knowledge_receipt"} <= codes)

        book = question_packet(["bess"])
        first = opening(book)
        wrong = continue_take(book, first, 2)
        act = next(e for e in wrong["events"] if "audienceResponses" in e)
        act["audienceResponses"][0]["event"] = act["id"]
        wrong["state"]["interpretations"]["kit"]["id"] = "needs-help"
        codes = {e["code"] for e in audit_takes(book, [first, wrong])["findings"]}
        self.assertTrue({"unfounded_audience_response", "fixed_interpretation"} <= codes)

    def test_disk_reload_replays_listener_knowledge_without_exposing_private_readings(self):
        for listeners in ([], ["bess"]):
            with self.subTest(listeners=listeners), TemporaryDirectory() as folder:
                project = Path(folder)
                book = question_packet(listeners)
                (project / "book.json").write_text(json.dumps(book), encoding="utf-8")
                select(project, 4, None)
                _, prefix = load_workspace(project)
                self.assertEqual(continuity_brief(book, prefix)["nextScene"]["earshot"], listeners)
                select(project, 5, None)
                _, save = load_workspace(project)
                self.assertEqual(save, load_workspace(project)[1])
                self.assertEqual(audit_project(project)["status"], "clear")
                self.assertIn("privateInterpretation", continuity_brief(book, save, "kit"))
                listener = continuity_brief(book, save, "bess")
                self.assertNotIn("privateInterpretation", listener)
                frame, *later = save["takes"][-1]["events"]
                self.assertEqual("Bess stops within earshot." in frame["text"], bool(listeners))
                self.assertNotIn("bess", frame["witnesses"])
                if listeners:
                    question = next(e for e in later if e["kind"] == "act" and e["actor"] == "kit")
                    heard, = listener["overheard"]
                    self.assertEqual((heard["speaker"], heard["action"], heard["text"], heard["source"]["event"]),
                                     ("kit", question["action"], question["text"], question["id"]))
                else:
                    self.assertNotIn("overheard", listener)

    def test_packet_validation_rejects_an_active_or_unknown_listener_and_invalid_fixed_belief(self):
        for changes in ({"earshot": ["kit"]}, {"earshot": ["unknown"]}, {"earshot": ["bess", "bess"]},
                        {"audienceResponses": [{"actor": "kit", "listener": "unknown", "tag": "ask", "weight": 0.2}]}):
            book = question_packet(["bess"])
            book["scenes"][1].update(changes)
            with self.assertRaises(ValueError):
                validate_book(book)
        for field, value in (("spoken", "true"), ("leaveScene", 1)):
            book = exit_packet(["jo"])
            book["scenes"][0]["actions"][0][field] = value
            with self.assertRaises(ValueError):
                validate_book(book)
        book = question_packet(["bess"])
        book["scenes"][1]["interpretations"][0]["fixedInterpretation"] = "unknown"
        with self.assertRaises(ValueError):
            validate_book(book)


if __name__ == "__main__":
    unittest.main()
