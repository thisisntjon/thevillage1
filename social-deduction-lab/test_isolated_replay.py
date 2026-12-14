"""Exercise the individual replay transport and process cleanup."""

import json
from random import Random
import unittest
from unittest.mock import patch

from game import play_individual
from individuals import Individual
from isolated_replay import DEAL_FIELDS, FACTIONS, SeatProcess, WorkerError, render_receipt, restore_observation, run_isolated
from policy import baseline


def roster():
    return [(identity, {faction: tuple((identity - 3) * 0.13 + column * 0.07
                                      for column in range(len(baseline(faction)))) for faction in FACTIONS})
            for identity in range(8)]


class IsolatedReplayTests(unittest.TestCase):
    def test_observation_round_trip_preserves_votes_and_rules(self):
        observation = {"team": (2, 5), "alive": (0, 2, 5), "legal": (0, 5), "checks": ((0, "clear"),),
                       "history": ({"type": "votes", "votes": {0: None, 2: 0, 5: 0}},),
                       "contract": {"rules": ("A strict majority is required.",)}}
        decoded = restore_observation(json.loads(json.dumps(observation)))
        self.assertEqual(decoded, observation)

    def test_traced_match_matches_in_process_individuals(self):
        seated = roster()
        Random(18415).shuffle(seated)
        direct = tuple(Individual(identity, weights) for identity, weights in seated)
        expected = play_individual(8013, direct, decision_seed=24522, trace=True)
        events = []

        class RecordingProcess(SeatProcess):
            def on_deal(self, view):
                super().on_deal(view)
                events.append(("deal", self.identity, view))

            def __call__(self, observation, rng):
                events.append(("decide", self.identity, observation["seat"]))
                return super().__call__(observation, rng)

            def on_result(self, reward):
                super().on_result(reward)
                events.append(("result", self.identity, reward))

        with patch("isolated_replay.SeatProcess", RecordingProcess):
            actual, processes = run_isolated(seated, 8013, decision_seed=24522)
        self.assertEqual(actual, expected)
        self.assertEqual([entry[0] for entry in processes], [entry[0] for entry in seated])
        self.assertEqual(len({entry[1] for entry in processes}), 8)
        self.assertGreater(sum(entry[2] for entry in processes), 8)
        self.assertEqual([event[0] for event in events], ["deal"] * 8 + ["decide"] * sum(entry[2] for entry in processes) + ["result"] * 8)
        for seat, (_, identity, view) in enumerate(events[:8]):
            self.assertEqual(set(view), DEAL_FIELDS)
            self.assertEqual((identity, view["seat"], view["role"]), (seated[seat][0], seat, actual["initial_roles"][seat]))
        self.assertEqual([(identity, reward) for _, identity, reward in events[-8:]],
                         [(identity, reward) for (identity, _), reward in zip(seated, actual["rewards"], strict=True)])
        night_one_victim = actual["history"][0]["victim"]
        self.assertEqual(processes[night_one_victim][2], 0)
        self.assertNotIn("Earned", render_receipt(processes, 8013, 18415, 24522))
        private = render_receipt(processes, 8013, 18415, 24522, rewards=actual["rewards"])
        for seat, (identity, pid, requests) in enumerate(processes, 1):
            reward = actual["rewards"][seat - 1]
            self.assertIn(f"P{seat} | NPC {identity + 1} | PID {pid} | {requests} decisions | Earned {reward:g}", private)

    def test_stopped_worker_fails_and_reaps(self):
        identity, weights = roster()[0]
        with SeatProcess(identity, weights) as worker:
            worker.process.kill()
            worker.process.wait(timeout=3)
            with self.assertRaises(WorkerError):
                worker({}, Random(0))
        self.assertIsNotNone(worker.process.poll())
        self.assertTrue(worker.process.stdin.closed)
        self.assertTrue(worker.process.stdout.closed)

    def test_result_failure_reaps_all_seat_processes(self):
        processes = []

        class BrokenResultProcess(SeatProcess):
            def __init__(self, identity, weights):
                super().__init__(identity, weights)
                processes.append(self.process)

            def on_result(self, reward):
                if self.identity == 0:
                    self.process.kill()
                    self.process.wait(timeout=3)
                super().on_result(reward)

        with patch("isolated_replay.SeatProcess", BrokenResultProcess), self.assertRaises(WorkerError):
            run_isolated(roster(), 8013, decision_seed=24522)
        self.assertEqual(len(processes), 8)
        self.assertTrue(all(process.poll() is not None and process.stdin.closed and process.stdout.closed
                            for process in processes))


if __name__ == "__main__":
    unittest.main()
