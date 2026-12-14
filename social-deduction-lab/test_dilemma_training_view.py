import json
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from personality_lab import ReplayServer, config
from study_dilemma import score
from train_dilemma import read_study


class DilemmaTrainingViewTests(unittest.TestCase):
    def test_spectator_replay_matches_frozen_evaluation_and_leaves_other_pairs_alone(self):
        report = read_study()
        saved = report["cases"][0]
        with ReplayServer(config(seed=27)) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = server.url + "/api/dilemma/training"
                with urlopen(url, timeout=10) as response:
                    overview = json.load(response)

                def play(focal):
                    body = json.dumps({"case": saved["id"], "focal": focal}).encode()
                    req = Request(url, data=body, headers={"Content-Type": "application/json"})
                    with urlopen(req, timeout=10) as reply:
                        return json.load(reply)

                joint, focal = play(None), play(1)
                for invalid in (True, 4):
                    with self.assertRaises(HTTPError) as error:
                        play(invalid)
                    self.assertEqual(error.exception.code, 400)
                    error.exception.close()
            finally:
                server.shutdown()
                thread.join(5)
        self.assertEqual(overview["heldout_count"], len(report["cases"]))
        self.assertEqual(joint["untrained"], focal["untrained"])
        for arm in ("untrained", "trained"):
            actual = score(joint[arm]["pairs"])
            for key in ("coins", "both_clean", "split", "both_skip"):
                self.assertEqual(actual[key], saved[arm][key])
        self.assertEqual(score(focal["trained"]["pairs"])["by_worker"][1]["coins"], saved["individual_coins"][1])
        for before, after in zip(focal["untrained"]["pairs"], focal["trained"]["pairs"], strict=True):
            if 1 not in before["workers"]:
                self.assertEqual(before, after)
