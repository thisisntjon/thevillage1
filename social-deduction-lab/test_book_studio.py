"""Rehearse an original two-scene book and carry only the author's chosen take forward."""

from copy import deepcopy
import json
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
import tempfile
import unittest

from book_sim import initial_state, perform_scene, validate_book
from book_studio import fingerprint, take_record, world_of


LAB = Path(__file__).resolve().parent
EXAMPLE = LAB / "examples" / "book-studio" / "book.json"
SCRIPT = LAB / "book_studio.py"
OPENING_SEEDS = {"silent": 0, "sound": 4}


def example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def studio(command, project, *args, succeeds=True):
    result = subprocess.run([sys.executable, "-B", str(SCRIPT), command, str(project), *args],
                            capture_output=True, encoding="utf-8", errors="replace", timeout=20,
                            env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if (result.returncode == 0) != succeeds:
        raise AssertionError(f"{command} exited {result.returncode}: {result.stdout}\n{result.stderr}")
    return result.stdout


class BookSimulationTests(unittest.TestCase):
    def test_legacy_book_replays_with_its_original_take_ids(self):
        book = example()
        world = fingerprint(world_of(book))
        opening, state = take_record(book, initial_state(book), 0, 4, world, None)
        sequel, _ = take_record(book, state, 1, 0, world, opening["takeId"])
        self.assertEqual(opening["takeId"], "d79d4d877c353a75f985fbcd5d71296e60cb64b55573ecde8cd4de0245956fdb")
        self.assertEqual(sequel["takeId"], "4b16ae79de071e17f7869c7de4646ae7b7d9dc871ee15e7de4763efc7ce181b5")

    def test_cards_change_same_seed_only_for_a_witness_and_record_the_disclosure(self):
        book = example()
        response = {"goal": "Hear Nell", "whenKnown": ["three-taps"], "tag": "listen", "weight": 2}
        card = {"goals": ["Hear Nell"], "fears": [], "responses": [response],
                "voiceProfile": {"vocabularyRules": ["Use plain words"], "signatureMoves": []}}
        scene = book["scenes"][1]
        scene["actions"] = []
        for actor in book["cast"]:
            if actor["id"] in scene["cast"]:
                actor["characterCard"] = deepcopy(card)
                actor["priorities"] = {"listen": 0, "leave": 1}
                for tag in ("listen", "leave"):
                    scene["actions"].append({"id": f"{actor['id']}-{tag}", "actor": actor["id"],
                                             "tag": tag, "text": f"{actor['name']} chooses to {tag}."})
        first = perform_scene(book, initial_state(book), 0, 4)
        told = next(event["id"] for event in first["events"] if event.get("action") == "tell-kit")
        withheld = deepcopy(book)
        withheld["scenes"][0]["actions"][-1].update(share=[], text="Bess pockets the thimble.")
        silent_first = perform_scene(withheld, initial_state(withheld), 0, 4)
        for seed in (0, 4, 7, 99):
            with self.subTest(seed=seed):
                after = perform_scene(book, first["state"], 1, seed)
                actions = {e["action"]: e for e in after["events"] if e["kind"] == "act"}
                self.assertEqual(set(actions), {"kit-listen", "jo-leave"})
                self.assertEqual(actions["kit-listen"]["motivators"], [response])
                self.assertEqual(actions["kit-listen"]["refs"], [told])
                self.assertNotIn("motivators", actions["jo-leave"])
                self.assertNotIn("three-taps", after["state"]["knowledge"]["jo"])
                silent = perform_scene(withheld, silent_first["state"], 1, seed)
                self.assertEqual({e["action"] for e in silent["events"] if e["kind"] == "act"},
                                 {"kit-leave", "jo-leave"})

        # A conflicting fear can offset the goal without changing what Kit witnessed.
        kit = next(actor for actor in book["cast"] if actor["id"] == "kit")
        kit["characterCard"]["fears"] = ["Misidentify Nell"]
        kit["characterCard"]["responses"].append(
            {"tag": "listen", "fear": "Misidentify Nell", "whenKnown": ["three-taps"], "weight": -2})
        conflicted = perform_scene(book, first["state"], 1, 7)
        self.assertIn("kit-leave", [e.get("action") for e in conflicted["events"]])

    def test_card_schema_rejects_missing_motive_ambiguous_motive_and_invalid_evidence(self):
        book = example()
        rule = {"fear": "An empty house", "whenKnown": ["three-taps"], "tag": "listen", "weight": -0.4}
        card = {"goals": [], "fears": ["An empty house"], "responses": [rule]}
        actor = book["cast"][0]
        actor["characterCard"] = card
        validate_book(book)
        for invalid in (None, {}, dict(card, goals="Listen"), dict(card, fears=[None]),
                        dict(card, voiceProfile={"vocabularyRules": "Use plain words"}),
                        dict(card, responses="invalid")):
            with self.subTest(card=invalid), self.assertRaises(ValueError):
                actor["characterCard"] = invalid
                validate_book(book)
        for invalid in (dict(rule, goal="Listen"), dict(rule, fear="Unknown"), dict(rule, whenKnown=[]),
                        dict(rule, whenKnown=["three-taps", "three-taps"]), dict(rule, whenKnown=["missing"]),
                        dict(rule, weight=float("inf")), dict(rule, weight=True),
                        {k: v for k, v in rule.items() if k != "fear"}):
            with self.subTest(rule=invalid), self.assertRaises(ValueError):
                actor["characterCard"] = dict(card, responses=[invalid])
                validate_book(book)

    def test_both_openings_change_the_next_scenes_legal_choices(self):
        book = example()
        initial = initial_state(book)
        for reel, seed in OPENING_SEEDS.items():
            with self.subTest(reel=reel):
                first = perform_scene(book, initial, 0, seed)
                self.assertEqual(first, perform_scene(book, initial, 0, seed))
                self.assertEqual(first["state"]["locations"]["booth"]["reel"], reel)
                events = first["events"]
                cue, = (e for e in events if e["kind"] == "cue")
                threading, = (e for e in events if e.get("action") == f"thread-{reel}")
                disclosure, = (e for e in events if e.get("action") == "tell-kit")
                self.assertIn(cue["id"], threading["refs"])
                self.assertEqual(first["state"]["knowledge"]["kit"]["three-taps"], disclosure["id"])
                self.assertNotIn("three-taps", first["state"]["knowledge"]["jo"])
                self.assertNotIn("jo", disclosure["witnesses"])

                second = perform_scene(book, first["state"], 1, 0)
                expected = "let-the-song-through" if reel == "sound" else "let-the-silence-stand"
                action, = (e for e in second["events"] if e.get("action") == expected)
                self.assertIn(threading["id"], action["refs"])
                if reel == "sound":
                    self.assertIn(disclosure["id"], action["refs"])
                self.assertEqual({e.get("action") for e in second["events"] if e["kind"] == "act"},
                                 {expected, "count-the-house"})
                self.assertNotIn("three-taps", second["state"]["knowledge"]["jo"])
                ids = [e["id"] for e in events + second["events"]]
                self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(initial, initial_state(book))

    def test_invalid_book_references_are_reported_before_play(self):
        book = example()
        for field, bad in (("actor", "absent-npc"), ("knows", ["invented-fact"]),
                           ("requires", {"unbuilt-projector": "running"})):
            with self.subTest(field=field):
                changed = deepcopy(book)
                changed["scenes"][0]["actions"][0][field] = bad
                with self.assertRaises(ValueError):
                    validate_book(changed)
        duplicate = deepcopy(book)
        duplicate["scenes"][1]["id"] = duplicate["scenes"][0]["id"]
        with self.assertRaises(ValueError):
            validate_book(duplicate)

    def test_a_discarded_disclosure_never_becomes_knowledge_in_another_take(self):
        book = example()
        book["scenes"][0]["actions"].append({"id": "pocket-thimble", "actor": "bess",
            "tag": "name-a-voice", "text": "Bess slips the thimble into her coat pocket."})
        initial = initial_state(book)
        witnessed = None
        withheld = None
        for seed in range(32):
            take = perform_scene(book, initial, 0, seed)
            if take["state"]["locations"]["booth"]["reel"] != "sound":
                continue
            if "three-taps" in take["state"]["knowledge"]["kit"]:
                witnessed = take
            else:
                withheld = take
            if witnessed and withheld:
                break
        self.assertIsNotNone(witnessed)
        self.assertIsNotNone(withheld)
        for take, expected in ((witnessed, True), (withheld, False)):
            sequel = perform_scene(book, take["state"], 1, 0)
            self.assertEqual(any(e.get("action") == "let-the-song-through" for e in sequel["events"]), expected)
            self.assertNotIn("three-taps", sequel["state"]["knowledge"]["jo"])


class BookStudioRestartTests(unittest.TestCase):
    def test_rehearse_choose_resume_append_scene_and_export(self):
        book = example()
        seeds = OPENING_SEEDS
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder)
            book_file = project / "book.json"
            copyfile(EXAMPLE, book_file)
            previews = {reel: json.loads(studio("rehearse", project, "--seed", str(seed), "--json"))
                        for reel, seed in seeds.items()}
            self.assertFalse((project / "campaign.json").exists())
            studio("select", project, "--seed", str(seeds["sound"]), "--take-id", previews["silent"]["takeId"],
                   succeeds=False)
            self.assertFalse((project / "campaign.json").exists())
            studio("select", project, "--seed", str(seeds["sound"]), "--take-id", previews["sound"]["takeId"])
            saved = (project / "campaign.json").read_bytes()
            self.assertEqual(json.loads(saved)["state"], previews["sound"]["state"])
            studio("select", project, "--seed", str(seeds["sound"]), "--take-id", previews["sound"]["takeId"])
            self.assertEqual((project / "campaign.json").read_bytes(), saved)

            # A new, unplayed scene can be written while the selected history stays in place.
            third = deepcopy(book["scenes"][1])
            third.update(id="after-the-show", title="After the show", opening="The last coat slips off its peg.")
            book["scenes"].append(third)
            book_file.write_text(json.dumps(book, ensure_ascii=False), encoding="utf-8")
            second = json.loads(studio("rehearse", project, "--seed", "0", "--json"))
            self.assertEqual((project / "campaign.json").read_bytes(), saved)
            self.assertEqual(second["scene"], "at-the-splice")
            self.assertIn("let-the-song-through", [e.get("action") for e in second["events"]])
            studio("select", project, "--seed", "0", "--take-id", second["takeId"])
            self.assertEqual(json.loads(studio("rehearse", project, "--seed", "0", "--json"))["scene"],
                             "after-the-show")

            output = project / "working-draft.md"
            studio("export", project, "--out", str(output))
            draft = output.read_text(encoding="utf-8")
            for packet in (previews["sound"], second):
                for event in packet["events"]:
                    if event["kind"] == "act":
                        self.assertIn(event["text"], draft)
            unused = next(e for e in previews["silent"]["events"] if e.get("action") == "thread-silent")
            self.assertNotIn(unused["text"], draft)
            self.assertNotIn(third["opening"], draft)
            self.assertNotIn("Jo turns the programme over", draft)
            before = book_file.read_bytes()
            studio("export", project, "--out", str(book_file), succeeds=False)
            self.assertEqual(before, book_file.read_bytes())

    def test_edits_to_selected_history_are_detected_after_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder)
            book_file = project / "book.json"
            copyfile(EXAMPLE, book_file)
            studio("select", project, "--seed", "4")
            campaign_file = project / "campaign.json"
            selected = campaign_file.read_bytes()
            book = example()
            book["scenes"][0]["opening"] += " The bench has disappeared."
            book_file.write_text(json.dumps(book, ensure_ascii=False), encoding="utf-8")
            studio("status", project, succeeds=False)
            self.assertEqual(campaign_file.read_bytes(), selected)
            copyfile(EXAMPLE, book_file)
            fabricated = json.loads(selected)
            fabricated["state"]["knowledge"]["jo"]["three-taps"] = "invented-receipt"
            campaign_file.write_text(json.dumps(fabricated), encoding="utf-8")
            studio("rehearse", project, "--seed", "0", succeeds=False)
            self.assertEqual(book_file.read_bytes(), EXAMPLE.read_bytes())


if __name__ == "__main__":
    unittest.main()
