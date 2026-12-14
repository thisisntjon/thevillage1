import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from evening_replay import ATTENDANCE, INEZ, MORNING_END, replay_evening, spectator_event
from personality import default_profiles
from personality_lab import ReplayServer, config, load_cast
from village import DAY, simulate
from village_match import play_evening


def own_breakfast(branch):
    return next(e for e in branch["events"] if e["type"] == "breakfast" and e["actor"] == INEZ)


class EveningReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cast = default_profiles()
        cls.supper = replay_evening(27, 2, cls.cast, "supper", 90)
        cls.assertion = replay_evening(27, 2, cls.cast, "assertiveness", 90)

    def test_same_source_and_no_op_reproduces_every_minute(self):
        self.assertEqual(self.supper["checkpoint"], self.assertion["checkpoint"])
        noop = replay_evening(27, 2, self.cast, "assertiveness", self.cast[INEZ]["assertiveness"])
        left, right = noop["branches"]
        self.assertEqual(left, right)
        self.assertEqual(self.assertion["branches"][0], left)
        opened = [branch["frames"][0] for branch in self.assertion["branches"]]
        self.assertEqual(set(opened[0]), set(opened[1]))
        self.assertEqual([k for k in opened[0] if opened[0][k] != opened[1][k]], ["assertiveness"])
        self.assertEqual(self.cast, default_profiles())

    def test_unedited_path_is_the_actual_seeded_village(self):
        weights = json.loads(ATTENDANCE.read_bytes())["weights"]
        full = simulate(27, 4, prize=40, invite=1140, policies=weights, trace=True, fear=True,
                        debate_mode="interactive", personalities=self.cast)
        start, end = self.assertion["start"], self.assertion["end"]
        expected = [row for e in full["events"] if start < e["minute"] <= end and (row := spectator_event(e))]
        self.assertEqual(expected, self.assertion["branches"][0]["events"])
        self.assertEqual(end, 2 * DAY + MORNING_END)

    def test_same_deal_and_no_change_to_another_villager_before_the_meeting(self):
        with patch("village_match.play_evening", wraps=play_evening) as matches:
            replay_evening(27, 2, self.cast, "assertiveness", 90)
        left, right = (call.kwargs for call in matches.call_args_list[-2:])
        for key in ("seed", "decision_seed", "participants", "memory"):
            self.assertEqual(left[key], right[key])
        for resident in range(8):
            before, after = (m["private_context"][resident] for m in (left, right))
            if resident == INEZ:
                self.assertEqual({**before, "personality": {**before["personality"], "assertiveness": 90}}, after)
            else:
                self.assertEqual(before, after)

    def test_no_quorum_and_unavailable_meals_are_real_outcomes(self):
        quiet = replay_evening(1, 1, self.cast, "supper", 90, prize=0, invite=1020)
        for branch in quiet["branches"]:
            kinds = {e["type"] for e in branch["events"]}
            self.assertIn("no_game", kinds)
            self.assertNotIn("game_result", kinds)
            self.assertEqual(branch["frames"][-1]["minute"], DAY + MORNING_END)
        early = replay_evening(27, 2, self.cast, "supper", 90, invite=1080)
        self.assertFalse(any(b["eaten"] for b in early["branches"]))
        failed = [e for e in early["branches"][0]["events"] if e["type"] == "supper_unavailable"]
        self.assertEqual(len(failed), 1)

    def test_observed_supper_and_breakfast_outcomes(self):
        ate, skipped = self.supper["branches"]
        self.assertEqual(ate["frames"][0], skipped["frames"][0])
        self.assertEqual([b["eaten"] for b in (ate, skipped)], [True, False])
        self.assertEqual([own_breakfast(b)["recipient"] for b in (ate, skipped)], [0, None])
        for branch in (ate, skipped):
            finish = next(e["minute"] for e in branch["events"]
                          if e["type"] == "breakfast_finished" and INEZ in e["actors"])
            self.assertTrue(all(f["breakfast"] == (f["minute"] >= finish) for f in branch["frames"]))
            for event in branch["events"]:
                self.assertNotIn(event["audience"], ("referee", "spectator"))
                if event["audience"] == "private":
                    self.assertIn(INEZ, event["actors"])
        low, high = self.assertion["branches"]
        self.assertEqual([own_breakfast(b)["recipient"] for b in (low, high)], [0, 3])
        ballots = [next(e["text"] for e in b["events"] if e["type"] == "game_votes") for b in (low, high)]
        self.assertIn("Mira 4", ballots[0])
        self.assertIn("Inez 5", ballots[1])

    def test_browser_routes_and_saved_cast(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "cast.json"
            with ReplayServer(config(profiles=default_profiles()), cast_path=path) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    def post(route, values, **headers):
                        req = Request(server.url + route, data=json.dumps(values).encode(),
                                      headers={"Content-Type": "application/json", **headers})
                        with urlopen(req, timeout=10) as response:
                            return json.load(response)

                    with urlopen(server.url + "/api/config", timeout=10) as reply:
                        source = json.load(reply)
                    self.assertEqual(len(source["profiles"]), 8)
                    source["profiles"]["2"]["tact"] = 88
                    self.assertTrue(post("/api/cast", {"profiles": source["profiles"]})["saved"])
                    self.assertEqual(load_cast(path)[2]["tact"], 88)
                    body = {**source, "mode": "supper", "seed": "9223372036854775891", "day": 1}
                    result = post("/api/replay", body)
                    self.assertEqual(result["seed"], body["seed"])
                    for invalid, status, headers in [({**body, "day": 0}, 400, {}),
                                                     (body, 403, {"Origin": "https://elsewhere.invalid"})]:
                        with self.assertRaises(HTTPError) as caught:
                            post("/api/replay", invalid, **headers)
                        self.assertEqual(caught.exception.code, status)
                        caught.exception.close()
                    with self.assertRaises(HTTPError) as caught:
                        post("/api/cast", {"profiles": {}})
                    caught.exception.close()
                    self.assertEqual(load_cast(path)[2]["tact"], 88)
                finally:
                    server.shutdown()
                    thread.join(5)


if __name__ == "__main__":
    unittest.main()
