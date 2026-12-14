"""Check that a live village ballot is a consequence of private, time-bounded debate."""

from collections import Counter
from copy import deepcopy
from unittest.mock import patch
import unittest

from debate_listener import DebateListener
from debate_meeting import DebateEvening, DebatePopulation, FLOOR_MINUTES
from debate_speaker import DebateSpeaker
from game import deal_roles
from village_match import BALLOT_MINUTES, NIGHT_MINUTES, play_evening


PEOPLE = (4, 7, 0, 3, 5, 2, 1, 6)


def meeting(seed=31, decision=9, **options):
    return play_evening(seed, PEOPLE, decision_seed=decision, learn_debate=False,
                        debate_mode=options.pop("mode", "interactive"), **options)


def nested_keys(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from nested_keys(item)
    elif isinstance(value, (tuple, list)):
        for item in value:
            yield from nested_keys(item)


class MeetingTests(unittest.TestCase):
    def test_modes_share_initial_votes_and_clock_muted_votes_are_unchanged(self):
        for budget in (13, 55):
            modes = [meeting(mode=mode, max_minutes=budget, max_days=1)
                     for mode in ("interactive", "speeches", "muted")]
            talk, speeches, muted = [game["debate_rounds"][0] for game in modes]
            self.assertEqual(talk["opening"], speeches["opening"])
            self.assertEqual(talk["opening"], muted["opening"])
            self.assertEqual(muted["turns"], [])
            self.assertEqual(muted["opening"], muted["ballots"])
            floor = min(FLOOR_MINUTES, budget - NIGHT_MINUTES - BALLOT_MINUTES)
            for review in (talk, speeches, muted):
                self.assertEqual(review["ballot_time"], NIGHT_MINUTES + floor + BALLOT_MINUTES)
                remaining = floor
                for turn in review["turns"]:
                    row = turn["public"]
                    self.assertGreater(row["duration"], 0)
                    self.assertEqual(row["time"] - row["start"], row["duration"])
                    remaining -= row["duration"]
                    self.assertGreaterEqual(remaining, 0)
                    self.assertEqual(remaining, row["minutes_left"])
            for turn in speeches["turns"]:
                self.assertIsNone(turn["public"]["ref"])
                self.assertNotIn(turn["public"]["move"], ("question", "challenge", "answer", "dodge"))

    def test_strict_majority_casts_the_last_personal_intent_and_quotes_point_backward(self):
        game = meeting(audit_exchanges=True)
        seen = {}
        for review in game["debate_rounds"]:
            proposed = dict(review["opening"])
            for turn in review["turns"]:
                row = turn["public"]
                self.assertNotIn(row["uid"], seen)
                if row["ref"]:
                    self.assertIn(row["ref"], seen)
                    self.assertLessEqual(seen[row["ref"]]["time"], row["start"])
                if row.get("evidence", {}).get("kind") == "vote":
                    evidence = row["evidence"]
                    actual = next(e["votes"] for e in game["timeline"] if e["type"] == "votes"
                                  and e["day"] == evidence["ballot_day"] and e["time"] <= row["start"])
                    self.assertEqual(actual[evidence["subject"]], evidence["value"])
                seen[row["uid"]] = row
                self.assertEqual({r["listener"] for r in turn["listeners"]}, set(proposed))
                for r in turn["listeners"]:
                    self.assertEqual(r["before"], proposed[r["listener"]])
                    self.assertEqual(r["changed"], r["before"] != r["after"])
                    self.assertEqual(r["uid"], row["uid"])
                    proposed[r["listener"]] = r["after"]
            self.assertEqual(review["ballots"], proposed)
            public_vote = next(e for e in game["timeline"] if e["type"] == "votes" and e["day"] == review["day"])
            self.assertEqual(public_vote["votes"], proposed)
            expected = [k for k, n in Counter(proposed.values()).items() if k is not None and n > len(proposed) / 2]
            self.assertEqual(expected, [review["eliminated"]] if review["eliminated"] is not None else [])

    def test_prediction_prefixes_and_public_floor_never_contain_review_information(self):
        game = meeting(audit_exchanges=True)
        private = {"lie", "knowledge", "role_comfort", "pressure", "checks", "trust", "listener",
                   "listeners", "objective", "intent", "falsified_ref", "private", "without_exchange", "opening"}
        self.assertFalse(private.intersection(nested_keys(game["timeline"])))
        self.assertTrue(any(r["turns"] for r in game["debate_rounds"]))
        for f in game["forecasts"]:
            tape = f["public"]["history"]
            self.assertEqual(tape, game["timeline"][:len(tape)])
            self.assertFalse(private.intersection(nested_keys(f["public"])))
            self.assertFalse(any(row["type"] == "votes" and row["day"] == f["day"] for row in tape))
            self.assertTrue(all(row["time"] <= f["time"] for row in tape))

    def test_swapping_hidden_godfather_and_citizen_keeps_uninformed_choices_identical(self):
        # Control the dawn evidence to isolate the two hidden cards. The normal
        # meeting path still calls the trained opening, speaking and listening policies.
        def same_night(referee):
            referee.history.append({"type": "dawn", "day": referee.day, "victim": None})

        def first_exchanges(seed):
            captured = []
            original = DebateSpeaker.choose

            def record(speaker, obs, rng):
                captured.append(deepcopy(obs))
                return original(speaker, obs, rng)

            with patch.object(DebateEvening, "_night", same_night), patch.object(DebateSpeaker, "choose", record):
                g = play_evening(seed, range(8), decision_seed=10, max_days=1, debate_mode="interactive",
                                 debaters=DebatePopulation.load(range(8)), learn_debate=False)
            return captured[0], g["debate_rounds"][0]["turns"][0]

        roles = list(deal_roles(77))
        roles[1], roles[3] = roles[3], roles[1]
        self.assertEqual(tuple(roles), deal_roles(2071))
        left_obs, left = first_exchanges(77)
        right_obs, right = first_exchanges(2071)
        self.assertEqual(left_obs["id"], 2)
        self.assertEqual(left_obs, right_obs)
        self.assertEqual(left["public"], right["public"])
        self.assertEqual(left["private"], right["private"])
        # The Mafioso knows their partner changed, and the swapped seats know
        # their own cards. The other five observers have identical evidence.
        self.assertEqual([r for r in left["listeners"] if r["listener"] not in (1, 3, 5)],
                         [r for r in right["listeners"] if r["listener"] not in (1, 3, 5)])

    def test_omission_replays_only_the_unrelated_statements_with_fixed_opening(self):
        starts = {}
        original = DebateListener.start_round

        def capture(listener, view, baseline, **options):
            starts[listener.identity] = listener.snapshot(), deepcopy(view), baseline, dict(options)
            return original(listener, view, baseline, **options)

        with patch.object(DebateListener, "start_round", capture):
            normal = meeting(max_days=1)
        audit = meeting(max_days=1, audit_exchanges=True)
        review = audit["debate_rounds"][0]
        self.assertEqual(audit["timeline"], normal["timeline"])
        self.assertEqual(review["turns"], normal["debate_rounds"][0]["turns"])
        lines = [turn["public"] for turn in review["turns"]]
        self.assertTrue(any(line["ref"] for line in lines))
        for uid, scenario in review["without_exchange"].items():
            omitted = {uid}
            for line in lines:
                if line["ref"] in omitted:
                    omitted.add(line["uid"])
            replayed = {}
            for who, (state, view, baseline, options) in starts.items():
                ear = DebateListener(who, state).start_round(view, baseline, **options)
                for line in lines:
                    if line["uid"] not in omitted:
                        ear.hear(line)
                replayed[who] = ear.intent
            self.assertEqual(replayed, scenario["votes"])


if __name__ == "__main__":
    unittest.main()
