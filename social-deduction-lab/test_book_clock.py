"""Timed scene availability changes who can act, witness a disclosure, or answer later."""

from copy import deepcopy
from pathlib import Path
import unittest

from book_sim import initial_state, perform_scene, validate_book
from book_snitch import audit_takes, check_events
from book_studio import fingerprint, read_json


EXAMPLE = Path(__file__).parent / "examples" / "book-studio" / "book.json"


def timed_packet(at):
    book = read_json(EXAMPLE)
    scene = book["scenes"][0]
    scene["departures"] = [{"actor": "kit", "at": "20:00"}]
    scene["beats"] = [{"at": at, "pressure": "The transport clock ticks."}]
    scene["actions"] = [
        {"id": "greet", "actor": "bess", "tag": "name-a-voice", "requiresPresent": ["kit"],
         "text": "Bess greets Kit.", "share": ["three-taps"]},
        {"id": "record", "actor": "bess", "tag": "name-a-voice", "requiresAbsent": ["kit"],
         "text": "Bess records a message.", "share": ["three-taps"], "observe": ["no-answer"]},
        {"id": "watch", "actor": "kit", "tag": "tend-the-machine", "text": "Kit checks the clock."}]
    book["facts"].append({"id": "no-answer", "text": "The recorder picked up."})
    return book


class TimedBookTests(unittest.TestCase):
    def test_departure_is_inclusive_and_absent_actor_gets_no_turn_or_disclosures(self):
        for at, expected in (("19:59", "greet"), ("20:00", "record"), ("20:05", "record")):
            book = timed_packet(at)
            take = perform_scene(book, initial_state(book), 0, 0)
            with self.subTest(at=at):
                phone = next(event for event in take["events"] if event.get("action") == expected)
                beat_frame = next(e for e in take["events"] if e["kind"] == "frame" and e["beat"] == 1)
                self.assertIn(beat_frame["id"], phone["refs"])
                self.assertTrue(all(e["at"] == at for e in take["events"]))
                self.assertEqual(audit_takes(book, [take])["status"], "clear")
                if expected == "greet":
                    self.assertEqual(take["state"]["knowledge"]["kit"]["three-taps"], phone["id"])
                    self.assertIn("kit", phone["witnesses"])
                else:
                    self.assertTrue(all(e["witnesses"] == ["bess"] and e["actor"] != "kit" for e in take["events"]))
                    self.assertEqual(take["state"]["knowledge"]["kit"], {})
                    self.assertEqual(take["state"]["knowledge"]["bess"]["no-answer"], phone["id"])

    def test_time_crosses_departure_and_private_observation_requires_a_later_disclosure(self):
        book = timed_packet("19:59")
        scene = book["scenes"][0]
        scene["actions"][0].update(observe=["no-answer"], share=[])
        scene["beats"].append({"at": "20:00", "pressure": "The hour strikes.",
                               "cue": {"text": "An empty seat is visible.", "requiresAbsent": ["kit"], "set": {}}})
        scene["actions"][1].update(share=["no-answer"], observe=[])
        scene["actions"].append({"id": "guess", "actor": "bess", "tag": "name-a-voice",
                                 "requiresPresent": ["kit"], "observe": ["no-answer"], "share": ["no-answer"],
                                 "text": "Bess tries to tell Kit what she hasn't learned."})
        take = perform_scene(book, initial_state(book), 0, 2)
        acts = {e["action"]: e for e in take["events"] if e["kind"] == "act"}
        self.assertNotIn("guess", acts)
        self.assertIn(acts["greet"]["id"], acts["record"]["refs"])
        self.assertEqual(take["state"]["knowledge"]["bess"]["no-answer"], acts["greet"]["id"])
        self.assertNotIn("no-answer", take["state"]["knowledge"]["kit"])
        self.assertTrue(all(e["witnesses"] == ["bess"] for e in take["events"] if e["beat"] == 2))
        self.assertEqual(audit_takes(book, [take])["status"], "clear")

    def test_auditor_independently_checks_the_clock_and_witnesses(self):
        book = timed_packet("20:05")
        state = initial_state(book)
        take = perform_scene(book, state, 0, 3)
        wrong = deepcopy(take)
        act = next(e for e in wrong["events"] if e["kind"] == "act")
        act.update(witnesses=["kit", "bess"], at="19:59")
        wrong["state"]["knowledge"]["kit"]["three-taps"] = act["id"]
        alerts = {e["code"] for e in audit_takes(book, [wrong])["findings"]}
        self.assertTrue({"invalid_witness_scope", "beat_time", "knowledge_receipt"} <= alerts)
        # Fault-injection on both sides catches a systematic engine error even if replay agrees.
        issues = []
        memory = check_events(wrong, wrong["events"], book["scenes"][0], state["knowledge"], set(), issues)
        self.assertEqual(memory["kit"], {})
        self.assertTrue({"invalid_witness_scope", "beat_time"} <= {item["code"] for item in issues})

    def test_schedule_validation_and_untimed_compatibility(self):
        book = timed_packet("19:59")
        for departures in ([{"actor": "jo", "at": "20:00"}], [{"actor": "kit", "at": "24:00"}],
                           book["scenes"][0]["departures"] * 2):
            bad = deepcopy(book)
            bad["scenes"][0]["departures"] = departures
            with self.assertRaises(ValueError):
                validate_book(bad)
        for value in (None, "8:00", "19:60", "20:00:00", 2000, "19:57"):
            bad = deepcopy(book)
            bad["scenes"][0]["beats"].append({"pressure": "Another tick.", "at": value})
            with self.assertRaises(ValueError):
                validate_book(bad)
        for field, bad_ids in (("requiresPresent", ["unknown"]), ("requiresAbsent", ["kit"]), ("observe", ["unknown"])):
            bad = deepcopy(book)
            bad["scenes"][0]["actions"][0][field] = bad_ids
            with self.assertRaises(ValueError):
                validate_book(bad)
        old = read_json(EXAMPLE)
        first = perform_scene(old, initial_state(old), 0, 4)
        second = perform_scene(old, first["state"], 1, 0)
        self.assertEqual(fingerprint([first, second]), "7b0478e7b0a22dab194bf4837507d143c928cef1f35758b01ad53ce1373414fc")
