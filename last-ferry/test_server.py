"""Exercise the browser entry point and its sibling simulation package from a checkout."""

import json
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from server import FerryHandler


@contextmanager
def local_preview():
    with ThreadingHTTPServer(("127.0.0.1", 0), FerryHandler) as preview:
        worker = Thread(target=preview.serve_forever)
        worker.start()
        try:
            yield f"http://127.0.0.1:{preview.server_port}"
        finally:
            preview.shutdown()
            worker.join()


class CheckoutPreviewTest(unittest.TestCase):
    def test_local_preview_and_archived_silver_map(self):
        with local_preview() as base:
            with urlopen(base + "/", timeout=10) as response:
                self.assertIn(b"Fantasy rehearsal hall", response.read())
            with urlopen(base + "/lanternhold-hero.svg", timeout=10) as response:
                self.assertEqual(response.headers.get_content_type(), "image/svg+xml")
                self.assertIn(b"<svg", response.read())
            path = "/api/fantasy?world=17&take=3&chapter=2&rehearsals=1000"
            with urlopen(base + path, timeout=30) as response:
                production = json.load(response)
            self.assertEqual(production["baselineStory"]["ending"]["key"], "risk")
            self.assertEqual(production["story"]["ending"]["key"], "third")
            self.assertNotIn("factual_answers", production["story"]["metrics"])

    def test_silver_map_readthrough_and_versioned_performance(self):
        with local_preview() as base:
            with urlopen(base + "/api/fantasy/answers?world=17", timeout=10) as response:
                exhibit = json.load(response)
            cases = {case["id"]: case for case in exhibit["cases"]}
            self.assertEqual((exhibit["asker"], exhibit["speaker"]), ("Theo", "Inez"))
            self.assertEqual({key for key, case in cases.items() if case["factualCredit"]}, {"witnessed"})
            self.assertEqual(cases["before"]["text"], cases["discarded"]["text"])
            self.assertEqual(exhibit["archived"]["id"], "archived")
            self.assertFalse(exhibit["archived"]["factualCredit"])
            path = "/api/fantasy?world=17&take=3&chapter=2&rehearsals=1000&answers=source-v1"
            with urlopen(base + path, timeout=30) as response:
                result = json.load(response)
            self.assertEqual(result["practice"]["answerRules"], "source-v1")
            self.assertEqual(result["practice"]["runKind"], "evaluation")
            self.assertIn("factual_answers", result["story"]["metrics"])
            self.assertTrue(any(actor["learnedFacts"] for actor in result["castLearning"]))
            self.assertEqual(result["comparison"]["after"]["notebookUses"], [])
            for bad in ("chapter=1&answers=source-v1", "chapter=2&answers=typo",
                        "chapter=2&answers=source-v1&answers=source-v1"):
                with self.subTest(bad=bad), self.assertRaises(HTTPError) as raised:
                    urlopen(base + "/api/fantasy?" + bad, timeout=10)
                self.assertEqual(raised.exception.code, 400)

    def test_leaf_invitation_is_optional_on_a_matched_silver_map_take(self):
        with local_preview() as base:
            path = "/api/fantasy?world=17&take=0&chapter=2&rehearsals=0&answers=source-v1"
            with urlopen(base + path, timeout=10) as response:
                control = json.load(response)
            with urlopen(base + path + "&nudge=leaf-v1", timeout=10) as response:
                treatment = json.load(response)
            self.assertEqual(control["practice"]["policyDigest"], treatment["practice"]["policyDigest"])

            def cues(production):
                return [event for scene in production["story"]["scenes"] for event in scene["events"]
                        if event["kind"] == "dm_nudge"]

            self.assertEqual(cues(control), [])
            treatment_cues = cues(treatment)
            self.assertEqual(len(treatment_cues), 1)
            cue = treatment_cues[0]
            self.assertEqual(treatment["story"]["cast"][cue["target"]]["name"], "Theo")
            self.assertIsInstance(cue["accepted"], bool)
            for bad in ("chapter=1&nudge=leaf-v1", "chapter=2&nudge=leaf-v1",
                        "chapter=2&answers=source-v1&nudge=unknown",
                        "chapter=2&answers=source-v1&nudge=leaf-v1&nudge=leaf-v1"):
                with self.subTest(bad=bad), self.assertRaises(HTTPError) as raised:
                    urlopen(base + "/api/fantasy?" + bad, timeout=10)
                self.assertEqual(raised.exception.code, 400)

    def test_static_assets_and_fixture_manifest_served_safely(self):
        with local_preview() as base:
            with urlopen(base + "/harbor-hero.svg", timeout=10) as response:
                self.assertEqual(response.headers.get_content_type(), "image/svg+xml")
                self.assertIn(b"<svg", response.read())
            with urlopen(base + "/emotions-100.js", timeout=10) as response:
                self.assertEqual(response.headers.get_content_type(), "text/javascript")
                self.assertIn(b"emotions-100-view.json", response.read())
            with urlopen(base + "/static-data/manifest.json", timeout=10) as response:
                manifest = json.load(response)
            self.assertEqual(manifest["default_production_id"], "w17-c2-t3-r1000")
            with urlopen(base + "/static-data/study_summary.json", timeout=10) as response:
                summary = json.load(response)
            self.assertEqual(summary["negative_findings"]["unique_line_ceiling"]["unique_spoken_lines"], 101)
            with self.assertRaises(HTTPError) as raised:
                urlopen(base + "/static-data/../server.py", timeout=10)
            self.assertEqual(raised.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
