"""Exercise the matched runner without depending on an author's private rehearsal packet."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from book_pair_study import study
from book_sim import initial_state, perform_scene
from book_studio import fingerprint


class PairedRehearsalTests(unittest.TestCase):
    def test_fixed_prefix_and_matched_alternatives_from_an_archived_seed_list(self):
        source = Path(__file__).parent / "examples" / "book-studio" / "book.json"
        original = json.loads(source.read_bytes())
        state = initial_state(original)
        opening = perform_scene(original, state, 0, 0)
        archive = {"packetSha256": sha256(source.read_bytes()).hexdigest(),
                   "design": {"openingSeeds": [0, 7]},
                   "rows": [{"openingSeed": n,
                             "openingLedgerHash": fingerprint(perform_scene(original, state, 0, n)["events"])}
                            for n in range(8)]}
        options = [
            {"id": "ask", "actor": "jo", "tag": "ask", "text": "Jo asks about the house.",
             "requires": {"stage": "ask"}, "set": {"stage": "asked"}},
            {"id": "explain", "actor": "jo", "tag": "ask", "text": "Jo explains that the house is full.",
             "share": ["full"], "requires": {"stage": "ask"}, "set": {"stage": "asked"}},
            {"id": "tell", "actor": "kit", "tag": "tell", "text": "Kit identifies the reel.",
             "share": ["reel-name"], "requires": {"stage": "answer"}, "set": {"stage": "done"}},
            {"id": "wait", "actor": "kit", "tag": "wait", "text": "Kit asks for another minute.",
             "requires": {"stage": "answer"}, "set": {"stage": "done"}},
        ]
        hall = {"id": "the-house", "title": "The house", "opening": "The doors close.", "question": "Will Kit speak?",
                "cast": ["kit", "jo"], "location": "booth", "beats": [
                    {"pressure": "Jo waits."}, {"pressure": "Kit turns.", "cue": {"text": "It grows quiet.",
                     "requires": {"stage": "asked"}, "set": {"stage": "answer"}}}], "actions": options}
        later = {"id": "lights", "title": "Lights", "opening": "Jo reaches the switch.",
                 "question": "What happens next?", "cast": ["jo"], "location": "booth",
                 "beats": [{"pressure": "The screen lights up."}],
                 "actions": [{"id": "seat", "actor": "jo", "tag": "seat", "text": "Jo finds a seat.",
                              "requires": {"stage": "done"}}]}
        spec = {"cards": {"kit": {"goals": ["Identify the reel"], "fears": [],
                                   "responses": [{"tag": "tell", "goal": "Identify the reel",
                                                  "whenKnown": ["full"], "weight": 2}]}},
                "facts": [{"id": "full", "text": "The house is full."}, {"id": "reel-name", "text": "Kit knows the reel."}],
                "initialKnowledge": {"jo": ["full"], "kit": ["reel-name"]},
                "extraConditions": {"booth": {"stage": "ask"}}, "scenes": [hall, later],
                "contrast": {"actor": "jo", "beat": 1, "control": "ask", "treatment": "explain"},
                "outcome": {"actor": "kit", "admit": "tell", "defer": "wait", "fact": "reel-name"}}
        with TemporaryDirectory() as directory:
            project = Path(directory)
            (project / "book.json").write_bytes(source.read_bytes())
            prior, experiment = project / "prior.json", project / "experiment.json"
            prior.write_text(json.dumps(archive), encoding="utf8")
            experiment.write_text(json.dumps(spec), encoding="utf8")
            result = study(project, prior, experiment, 0)
            self.assertEqual(result["design"]["prefixLedgerHash"], fingerprint(opening["events"]))
            self.assertEqual(result["answerCounts"]["treatment"], {"tell": 8})
            self.assertGreater(result["matchedTransitions"]["wait -> tell"], 0)
            for row in result["rows"]:
                treatment = row["treatment"]
                self.assertIn(treatment["cueEvent"], treatment["answerRefs"])
                self.assertEqual(row["free"], row["control" if row["free"]["cue"] == "ask" else "treatment"])
            archive["rows"][0]["openingLedgerHash"] = "changed"
            prior.write_text(json.dumps(archive), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "archived opening ledger"):
                study(project, prior, experiment, 0)
