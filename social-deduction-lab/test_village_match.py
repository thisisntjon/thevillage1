"""Regression checks for the evening clock, privacy, and witnessed memory."""

from copy import deepcopy
from random import Random
import unittest

from game import SEATS
from individuals import Individual
from policy import baseline, decide
from village_match import _Evening, _weights, play_evening


ROSTER = (35, 12, 27, 34, 16, 33, 39, 30)


class VillageMatchTest(unittest.TestCase):
    def test_forecasts_only_contain_public_prefix_and_relevant_ballot(self):
        game = play_evening(77, ROSTER, decision_seed=3, max_minutes=110)
        events = game["timeline"]
        self.assertEqual(set(game["rewards"]), set(ROSTER))
        self.assertEqual(game["duration"], events[-1]["time"])
        self.assertEqual([row["time"] for row in events], sorted(row["time"] for row in events))
        self.assertEqual(game["forecasts"][0]["stage"], "dawn")
        for row in game["forecasts"]:
            prefix = row["public"]["history"]
            self.assertEqual(prefix, events[:len(prefix)])
            self.assertNotIn("winner", row["public"])
            self.assertTrue(all(item["time"] <= row["time"] and item["type"] != "result" for item in prefix))
            self.assertEqual(row["winner"], game["winner"])
            self.assertFalse(any(item["type"] == "votes" and item["day"] == row["day"] for item in prefix))
            next_ballot = next((item for item in events[len(prefix):] if item["type"] == "votes"), None)
            elimination = (next((item["seat"] for item in events if item["type"] == "death"
                                  and item["cause"] == "vote" and item["day"] == next_ballot["day"]), -1)
                           if next_ballot is not None else -1)
            self.assertEqual(row["target"], elimination)

        for event in events:
            self.assertFalse(set(event) & {"initial_roles", "night_actions", "trust", "memory",
                                           "checks", "mafia_advice", "heard_by"})
            if "seat" in event:
                self.assertIn(event["seat"], ROSTER)
            if event["type"] == "talk":
                self.assertGreater(event["duration"], 1)
                self.assertEqual(event["time"] - event["start"], event["duration"])
                self.assertTrue(event["text"].endswith("."))

    def test_short_evening_truncates_floor_and_dawn_label_handles_no_vote(self):
        expensive = play_evening(77, ROSTER, decision_seed=3, max_minutes=110)
        short = play_evening(77, ROSTER, decision_seed=3, max_minutes=12)
        dawn = play_evening(77, ROSTER, decision_seed=3, max_minutes=6)
        self.assertLessEqual(short["duration"], 12)
        self.assertLessEqual(dawn["duration"], 6)
        self.assertEqual(dawn["winner"], "draw")
        self.assertEqual(dawn["forecasts"][0]["target"], -1)
        self.assertEqual([row["stage"] for row in dawn["forecasts"]], ["dawn"])
        first_day_speeches = lambda game: sum(row["type"] == "talk" and row["day"] == 1 for row in game["timeline"])
        self.assertLess(first_day_speeches(short), first_day_speeches(expensive))
        self.assertEqual(expensive, play_evening(77, ROSTER, decision_seed=3, max_minutes=110))

    def test_only_witnesses_receive_promise_and_contradiction_memory(self):
        game = _Evening(77, 3, ROSTER, tuple(Individual(i, {"town": baseline("town"), "mafia": baseline("mafia")})
                                             for i in SEATS), {}, 100, 12, None)
        game.day = 1
        game._record_talk(0, (1, 2, 3, 4, 5, 6, 7), {"suspect": 4})
        game.witnessed[1, 0] = frozenset((0, 2))
        game.promises[1, 0] = 4
        game.talk_sources[1, 0] = {"type": "talk", "day": 1, "time": 9, "seat": ROSTER[0],
                                   "suspect": ROSTER[4], "promise": ROSTER[4], "claim": None, "result": None}
        game.clock = 20
        game._check_promises({0: 7, 2: None, 3: 4})
        game._check_reveal({"type": "death", "day": 1, "seat": 4, "role": "citizen", "cause": "vote"})
        self.assertEqual(game.memory, {ROSTER[2]: {ROSTER[0]: -0.53}})
        rows = game.memory_events[ROSTER[2]]
        self.assertEqual(set(game.memory_events), {ROSTER[2]})
        self.assertEqual([row["kind"] for row in rows], ["promise_broken", "accusation_contradicted"])
        self.assertEqual(rows[0]["fact"]["vote"], ROSTER[7])
        self.assertEqual(rows[1]["fact"]["seat"], ROSTER[4])
        self.assertEqual(game._observation(2, "vote", SEATS)["trust"], {0: -0.53})
        self.assertTrue(game._observation(2, "vote", SEATS)["history"])
        self.assertFalse(game._observation(3, "vote", SEATS)["history"])
        self.assertFalse(game._observation(3, "vote", SEATS)["trust"])

    def test_private_witness_records_and_trust_change_choice(self):
        memory = {ROSTER[2]: {ROSTER[0]: -0.45}}
        copy = deepcopy(memory)
        weights = _weights(None)
        players = tuple(Individual(identity % 8, weights[identity % 8]) for identity in ROSTER)
        evening = _Evening(77, 3, ROSTER, players, deepcopy(memory), 110, 12, None)
        game = evening.run(12)
        self.assertEqual(memory, copy)
        speeches = {(row["day"], row["time"], row["seat"]): row for row in game["timeline"] if row["type"] == "talk"}
        self.assertTrue(game["memory_events"])
        for observer, rows in game["memory_events"].items():
            for row in rows:
                source = row["source"]
                event = speeches[source["day"], source["time"], source["seat"]]
                speaker = ROSTER.index(event["seat"])
                self.assertIn(ROSTER.index(observer), evening.witnessed[event["day"], speaker])
                self.assertEqual(row["observer"], observer)
                self.assertNotEqual(row["observer"], row["speaker"])
        vote = {"seat": 1, "role": "citizen", "faction": "town", "phase": "vote",
                "day": 1, "alive": SEATS, "legal": (0, 2, 3, 4, 5, 6, 7),
                "checks": (), "history": (), "team": ()}
        below = sum(decide(dict(vote, trust={0: 1.5}), Random(seed), baseline("town")) == 0 for seed in range(48))
        above = sum(decide(dict(vote, trust={0: -1.5}), Random(seed), baseline("town")) == 0 for seed in range(48))
        self.assertGreater(above, below + 20)


if __name__ == "__main__":
    unittest.main()
