from collections import Counter
import json
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from personality_lab import ReplayServer, config
from study_dilemma import catalog, replay_dilemma


class DilemmaStudyTests(unittest.TestCase):
    def test_recount_every_arrangement_from_the_recorded_moves(self):
        data = catalog()
        histories, tallies = set(), set()
        population = Counter()
        for row in data["arrangements"]:
            moves = row["outcome"]["moves"]
            histories.add(tuple(tuple(pair) for pair in moves))
            receipts = Counter(move for pair in moves for move in pair)
            counts = receipts["CC"], receipts["CS"] + receipts["SC"], receipts["SS"]
            self.assertEqual(sum(counts), 24)
            self.assertEqual(counts, tuple(row["outcome"][k] for k in ("both_clean", "split", "both_skip")))
            self.assertEqual(row["outcome"]["coins"], 6*counts[0] + 5*counts[1] + 2*counts[2])
            self.assertEqual(row["outcome"]["clean_choices"], 2*counts[0] + counts[1])
            tallies.add(counts)
            population.update(receipts)
        summary = data["summary"]
        self.assertEqual(len(data["arrangements"]), 100)
        self.assertEqual((len(histories), len(tallies)), (summary["distinct_histories"], summary["distinct_tallies"]))
        self.assertEqual(sum(population.values()), summary["pair_rounds"])
        self.assertEqual(population["CC"], sum(r["both_clean"] for r in summary["by_round"]))
        self.assertEqual(sum(r["comparisons"] for r in summary["shared_trait_contrasts"].values()), 32)

    def test_browsing_and_editing_a_preset_rerun_the_same_four_workers(self):
        server = ReplayServer(config(seed=2026))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            def post(body):
                req = Request(server.url + "/api/dilemma", data=json.dumps(body).encode(),
                              headers={"Content-Type": "application/json"})
                with urlopen(req, timeout=10) as reply:
                    return json.load(reply)

            with urlopen(server.url + "/api/dilemma", timeout=10) as reply:
                data = json.load(reply)
            preset = data["arrangements"][36]
            self.assertEqual(preset["id"], 37)
            ordinary = post({"arrangement": 37})
            self.assertEqual(preset["outcome"], ordinary["outcome"])
            sliders = preset["profiles"]
            sliders["1"]["humor"] = 68
            edited = post({"arrangement": 37, "profiles": sliders})
            self.assertEqual(ordinary["outcome"]["moves"][0], ["SS", "SS", "CS", "SS"])
            self.assertEqual(edited["outcome"]["moves"][0], ["SS", "SS", "CC", "SS"])
            self.assertEqual(ordinary, post({"arrangement": 37}))
            sliders["1"]["humor"] = False
            for body in ({"arrangement": 37, "profiles": sliders}, {"arrangement": 101}):
                with self.assertRaises(HTTPError) as error:
                    post(body)
                self.assertEqual(error.exception.code, 400)
                error.exception.close()
        finally:
            server.shutdown()
            thread.join(5)
            server.server_close()
