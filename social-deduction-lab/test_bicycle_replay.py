import json
from threading import Thread
import unittest
from urllib.request import Request, urlopen

from bicycle_replay import BEFORE_ERRANDS, bicycle_case, replay_bicycle, square_commute
from evening_replay import checkpoint
from personality import default_profiles
from personality_lab import ReplayServer, config
from village_cast import generate_cast


class BicycleReplayTests(unittest.TestCase):
    def test_inez_lends_the_bicycle_she_actually_bought(self):
        case = bicycle_case(27, 4, default_profiles())
        self.assertEqual(case["lender"]["name"], "Inez")
        self.assertEqual(case["bicycle"]["id"], "purchase-3-2")
        self.assertIn("day 3", case["bicycle"]["source"])

    def test_first_day_uses_workshop_bicycle_and_actual_neighbors_shift_and_trust(self):
        seed, day = 75, 1
        cast = generate_cast(seed)
        case = bicycle_case(seed, day, None, roster=cast)
        world = checkpoint(seed, day, None, 40, 1140, minute_of_day=BEFORE_ERRANDS, roster=cast)
        lender = world.people[case["lender"]["id"]]
        borrower = world.people[case["borrower"]["id"]]
        self.assertNotEqual(lender.id, borrower.id)
        self.assertEqual(case["lender"]["trust"], lender.practical_trust[borrower.id])
        self.assertEqual(case["lender"]["profile"], world.effective_profile(lender))
        self.assertTrue(all(p.bicycle_id is None for p in world.people))
        self.assertIn("workshop", case["bicycle"]["source"].lower())
        a = case["appointment"]
        tomorrow = world.calendar[day]
        self.assertEqual(a["work_start"], world.calendar[day - 1]["jobs"][lender.id][0])
        self.assertGreaterEqual(a["loan_at"], BEFORE_ERRANDS)
        self.assertEqual(a["next_depart_at"] + square_commute(lender.employer, tomorrow["weather"])[1],
                         tomorrow["jobs"][lender.id][0])

    def test_bookmark_and_post_use_same_cast_and_edited_profile(self):
        seed, day = 61878104324331934658654322886, 5
        settings = config(seed, day)
        with ReplayServer(settings) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urlopen(f"{server.url}/api/config?seed={seed}&day={day}&view=bicycle", timeout=10) as reply:
                    active = json.load(reply)
                for profile in active["profiles"].values():
                    profile["forgiveness"] = 0
                payload = {k: active[k] for k in ("seed", "day", "roster", "profiles", "object_influence")}
                req = Request(server.url + "/api/bicycle", data=json.dumps(payload).encode(),
                              headers={"Content-Type": "application/json"})
                with urlopen(req, timeout=10) as reply:
                    replay = json.load(reply)
            finally:
                server.shutdown()
                thread.join(5)
        expected = replay_bicycle(seed, day, active["profiles"], roster=active["roster"],
                                  object_influence=active["object_influence"])
        self.assertEqual(replay["seed"], str(seed))
        self.assertEqual(expected, replay)
        self.assertNotEqual(replay["branches"]["reported"]["assessment"]["blame"],
                            replay_bicycle(seed, day, None, roster=active["roster"])["branches"]["reported"]["assessment"]["blame"])
