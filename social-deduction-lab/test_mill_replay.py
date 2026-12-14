import json
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen

from evening_replay import checkpoint
from mill_replay import MILL_CALL, replay_mill
from personality_lab import ReplayServer, config
from village_cast import generate_cast


class MillReplayTests(unittest.TestCase):
    def test_workers_inherit_the_selected_afternoon(self):
        seed, day = 9145, 4
        cast = generate_cast(seed)
        settings = config(seed, day, roster=cast)
        profiles = settings["profiles"]
        profiles[4]["humor"] = 2
        world = checkpoint(seed, day, profiles, 40, 1140, roster=cast, minute_of_day=MILL_CALL)
        with patch("mill_replay.run_mill_experiment") as fork:
            replay_mill(seed, day, profiles, roster=cast)
        self.assertEqual(fork.call_args.args[:2], (seed, day))
        workers = fork.call_args.args[2]
        self.assertEqual(len(workers), 8)
        for person, worker in zip(world.people, workers, strict=True):
            self.assertEqual((worker["id"], worker["name"], worker["coins"], worker["practical_trust"]),
                             (person.id, person.name, person.coins, person.practical_trust))
            self.assertEqual((worker["hunger"], worker["energy"]), person.needs(world.now))
            self.assertEqual(worker["profile"], world.effective_profile(person))
            self.assertEqual(worker["travel_minutes"], world.travel_minutes(person, "mill", day))

    def test_http_and_bookmarked_village_produce_same_experiment(self):
        seed = 528902412201589214437
        settings = config(seed)
        expected = replay_mill(seed, 3, settings["profiles"], roster=settings["roster"])
        fields = ("profiles", "roster", "seed")
        body = json.dumps({k: settings[k] for k in fields} | {"day": 3}).encode("utf-8")
        with ReplayServer(settings) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                request = Request(server.url + "/api/mill", data=body, headers={"Content-Type": "application/json"})
                with urlopen(request, timeout=10) as reply:
                    result = json.load(reply)
            finally:
                server.shutdown()
                thread.join(5)
        self.assertEqual(result, json.loads(json.dumps(expected)))
        self.assertEqual(result["seed"], str(seed))
        self.assertCountEqual((i for pair in result["pairs"] for i in pair["workers"]), range(8))
        self.assertEqual([p["humor_style"] for p in result["people"]], [p["humor_style"] for p in settings["people"]])

    def test_uma_and_alma_replay_changes_only_umas_slider_before_their_fork(self):
        settings = config(46247520934399483255944868662, 5)
        profiles = settings["profiles"]
        uma = next(p["id"] for p in settings["people"] if p["name"] == "Uma")

        def batches():
            result = replay_mill(int(settings["seed"]), 5, profiles, roster=settings["roster"])
            return next(p for p in result["pairs"] if uma in p["workers"])["repeat"]["rounds"]

        self.assertEqual(profiles[uma]["humor"], 67)
        funny = batches()
        profiles[uma]["humor"] = 0
        quiet = batches()
        def paid_choices(batch):
            return [(p["action"], p["wallet_after"]) for p in batch["decisions"]]

        self.assertEqual(list(map(paid_choices, funny[:2])), list(map(paid_choices, quiet[:2])))
        alma, speaker = funny[1]["decisions"]
        self.assertEqual((alma["name"], speaker["name"], speaker["quip"]), ("Alma", "Uma", "My broom slept through payday."))
        self.assertEqual(alma["heard_quip"]["response"], "irritated")
        self.assertEqual((funny[2]["decisions"][0]["action"], quiet[2]["decisions"][0]["action"]), ("skip", "clean"))
