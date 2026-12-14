from copy import deepcopy
import json
import unittest

from mill_shift import MAX_ROUNDS, PAY, REPEAT_CHANCE, _PartnerMemory, run_mill_experiment
from village_cast import generate_cast


def mill_people(seed):
    return [{"id": p["id"], "name": p["name"], "profile": p["personality"], "coins": 12 + p["id"],
             "hunger": 12 + 8 * p["id"], "energy": 94 - 7 * p["id"], "goal": p["goal"], "price": p["price"],
             "bought": False, "travel_minutes": 10 + p["id"],
             "practical_trust": {i: .45 + i / 45 for i in range(8) if i != p["id"]}}
            for p in generate_cast(seed)]


class MillShiftTests(unittest.TestCase):
    def test_replay_and_treatment_start_from_same_private_state(self):
        people = mill_people(23)
        original = deepcopy(people)
        output = run_mill_experiment(2**90, 2, people)
        self.assertEqual(output, json.loads(json.dumps(output)))
        self.assertEqual(output, run_mill_experiment(2**90, 2, list(reversed(people))))
        self.assertEqual([*range(8)], sorted(i for p in output["pairs"] for i in p["workers"]))
        self.assertEqual(output["seed"], str(2**90))
        for pair in output["pairs"]:
            self.assertEqual(len(pair["final"]["rounds"]), 1)
            final, repeat = (pair[b]["rounds"][0] for b in ("final", "repeat"))
            self.assertEqual(final["continuation_chance"], 0)
            self.assertEqual(repeat["continuation_chance"], REPEAT_CHANCE)
            for first, second in zip(final["decisions"], repeat["decisions"], strict=True):
                for key in ("id", "hunger", "energy", "wallet_before", "partner_probability", "observations",
                            "expected_response_to_clean", "expected_response_to_skip"):
                    self.assertEqual(first[key], second[key])
                for key in set(first["terms"]) - {"next_shift"}:
                    self.assertEqual(first["terms"][key], second["terms"][key])
        self.assertEqual(original, people)

    def test_concealed_slips_do_not_read_partner_state(self):
        people = mill_people(14)
        baseline = run_mill_experiment(53, 1, people)["pairs"][0]
        actor, partner = baseline["workers"]
        peer = people[partner]
        peer["profile"] = dict.fromkeys(peer["profile"], 0)
        peer.update(coins=203, hunger=99, energy=3, bought=True)
        peer["practical_trust"][actor] = 0
        alternative = run_mill_experiment(53, 1, people)["pairs"][0]
        for condition in ("final", "repeat"):
            first, second = (p[condition]["rounds"][0]["decisions"][0] for p in (baseline, alternative))
            for key in ("action", "terms", "reason", "partner_probability", "previous_quip", "observations"):
                self.assertEqual(first[key], second[key], key)

    def test_receipts_settle_all_payoffs_and_advance_each_pair_independently(self):
        actions, lengths = set(), set()
        for seed in range(16):
            people = mill_people(seed)
            output = run_mill_experiment(seed, 3, people)
            for pair in output["pairs"]:
                for branch in ("final", "repeat"):
                    rounds = pair[branch]["rounds"]
                    lengths.add(len(rounds))
                    self.assertLessEqual(len(rounds), MAX_ROUNDS)
                    for n, batch in enumerate(rounds):
                        self.assertEqual((batch["minute"], batch["end_minute"]), (1020 + 12*n, 1032 + 12*n))
                        self.assertEqual(batch["next_shift"], n < len(rounds) - 1)
                        if n == MAX_ROUNDS - 1:
                            self.assertEqual(batch["continuation_chance"], 0)
                        for i, d in enumerate(batch["decisions"]):
                            other = batch["decisions"][1-i]
                            actions.add((d["action"], other["action"]))
                            self.assertEqual(d["payoff"], PAY[d["action"], other["action"]])
                            self.assertEqual(d["wallet_after"], d["wallet_before"] + d["payoff"])
                            self.assertEqual(d["observations"], n)
                            self.assertAlmostEqual(d["clean_advantage"], sum(d["terms"].values()))
                            self.assertEqual(d["action"] == "clean", d["clean_advantage"] > 0)
                            if n == 0:
                                self.assertEqual(d["wallet_before"], people[d["id"]]["coins"])
                                self.assertIsNone(d["previous_partner_action"])
                            else:
                                last = rounds[n-1]["decisions"]
                                self.assertEqual(d["wallet_before"], last[i]["wallet_after"])
                                self.assertEqual(d["previous_partner_action"], last[1-i]["action"])
                                self.assertEqual(d["partner_probability"], last[i]["estimated_after"])
                                self.assertEqual(d["previous_quip"], last[i]["heard_quip"])
                            if other["action"] == "clean":
                                self.assertGreater(d["estimated_after"], d["partner_probability"])
                            else:
                                self.assertLess(d["estimated_after"], d["partner_probability"])
        self.assertEqual(actions, set(PAY))
        self.assertEqual(lengths, set(range(1, MAX_ROUNDS + 1)))

    def test_only_subsequent_responses_train_reciprocity_predictions(self):
        mem = _PartnerMemory(.50)
        mem.observe("skip", "clean")
        self.assertEqual(mem.responses, {"clean": [], "skip": []})
        mem.observe("clean", "skip")
        self.assertEqual(mem.responses, {"clean": [], "skip": [False]})
        mem.observe("skip", "clean")
        self.assertEqual(mem.responses, {"clean": [True], "skip": [False]})
        odds = mem.response_chances(50)
        self.assertGreater(odds["clean"], odds["skip"])
        self.assertGreater(odds["clean"], mem.chance())

    def test_quips_have_a_traceable_bounded_effect_only_after_reveal(self):
        reactions, diverged, flips_without_quip = set(), 0, 0
        for seed in range(24):
            people = mill_people(seed)
            voiced = run_mill_experiment(seed, 2, people)
            silent = run_mill_experiment(seed, 2, people, emit_quips=False)
            for a, b in zip(voiced["pairs"], silent["pairs"], strict=True):
                previous_lines = {}
                for n, (x, y) in enumerate(zip(a["repeat"]["rounds"], b["repeat"]["rounds"], strict=True)):
                    for i, (live, muted) in enumerate(zip(x["decisions"], y["decisions"], strict=True)):
                        self.assertIsNone(muted["heard_quip"])
                        self.assertIsNone(muted["quip"])
                        self.assertEqual(live["id"], muted["id"])
                        if live["quip"]:
                            self.assertNotEqual(live["quip"], previous_lines.get(live["id"]))
                            previous_lines[live["id"]] = live["quip"]
                        if n == 0:
                            self.assertEqual(live["action"], muted["action"])
                            self.assertEqual(live["terms"], muted["terms"])
                        elif live["action"] != muted["action"]:
                            diverged += 1
                        without = live["clean_advantage"] - live["terms"]["last_quip"] > 0
                        if without != (live["action"] == "clean"):
                            self.assertIn(live["previous_quip"]["reason"], live["reason"])
                            flips_without_quip += 1
                        hearing = live["heard_quip"]
                        if hearing is not None:
                            peer = x["decisions"][1-i]
                            self.assertEqual((hearing["speaker_id"], hearing["text"]), (peer["id"], peer["quip"]))
                            self.assertEqual(hearing["shift"], n + 1)
                            self.assertLessEqual(abs(hearing["effect"]), .32)
                            reactions.add(hearing["response"])
        self.assertTrue({"warmed", "irritated"}.issubset(reactions))
        self.assertGreater(diverged, 0)
        self.assertGreater(flips_without_quip, 0)

    def test_slow_traveler_delays_both_contracts_and_all_workers_age(self):
        people = mill_people(12)
        people[3]["travel_minutes"] = 70
        output = run_mill_experiment(8, 1, people)
        self.assertEqual(output["first_minute"], 1030)
        for pair in output["pairs"]:
            for branch in ("final", "repeat"):
                batch = pair[branch]["rounds"][0]
                self.assertEqual(batch["minute"], 1030)
                for d in batch["decisions"]:
                    person = people[d["id"]]
                    travel = person["travel_minutes"]
                    self.assertAlmostEqual(d["hunger"], person["hunger"] + travel*.072 + (70 - travel)*.054, delta=.0051)
                    self.assertAlmostEqual(d["energy"], person["energy"] - travel*.083 - (70 - travel)*.034, delta=.0051)


if __name__ == "__main__":
    unittest.main()
