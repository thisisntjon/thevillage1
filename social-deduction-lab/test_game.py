"""Checks for rules, private observations, and paired-seed reproducibility."""

from collections import Counter
import unittest

from game import ROLES, play


def quiet(obs, rng):
    if obs["phase"] == "talk":
        return {}
    if obs["phase"] == "vote" or not obs["legal"]:
        return None
    return obs["legal"][0]


class GameTest(unittest.TestCase):
    seed = 77

    def setUp(self):
        initial = play(self.seed, quiet, trace=True, max_days=1)["initial_roles"]
        self.roles = initial
        self.godfather = initial.index("godfather")
        self.mafioso = initial.index("mafioso")
        self.detective = initial.index("detective")
        self.doctor = initial.index("doctor")
        self.citizens = tuple(seat for seat, role in enumerate(initial) if role == "citizen")

    def test_night_rules_and_private_observations(self):
        victim = self.citizens[0]
        other_primary_target = self.citizens[1]
        captured = []

        def policy(obs, rng):
            captured.append(obs)
            self.assertEqual(obs["alive"], tuple(sorted(obs["alive"])))
            self.assertEqual(obs["legal"], tuple(sorted(obs["legal"])))
            role, seat, day, phase = (obs[key] for key in ("role", "seat", "day", "phase"))
            if role not in ("godfather", "mafioso"):
                self.assertEqual(obs["team"], ())
                self.assertEqual(obs["faction"], "town")
            if seat != self.detective:
                self.assertEqual(obs["checks"], ())
            if phase != "kill":
                self.assertIsNone(obs["mafia_advice"])
            if phase == "advise":
                self.assertEqual(seat, self.mafioso)
                self.assertEqual(obs["team"], tuple(sorted((self.godfather, self.mafioso))))
                return other_primary_target
            if phase == "kill":
                self.assertEqual(seat, self.godfather)
                self.assertEqual(obs["mafia_advice"], other_primary_target)
                self.assertNotIn(self.godfather, obs["legal"])
                self.assertNotIn(self.mafioso, obs["legal"])
                return self.doctor if day == 2 else victim
            if phase == "protect":
                if day == 2:
                    self.assertNotIn(victim, obs["legal"])
                    return self.doctor
                if day == 3:
                    self.assertNotIn(self.doctor, obs["legal"])
                    self.assertIn(victim, obs["legal"])
                return victim
            if phase == "investigate":
                return self.godfather if day == 1 else self.mafioso
            return quiet(obs, rng)

        result = play(self.seed, policy, trace=True, max_days=3)
        self.assertEqual(Counter(result["initial_roles"]), Counter(ROLES))
        self.assertEqual(captured[0]["phase"], "advise")
        self.assertEqual(captured[0]["day"], 1)
        self.assertEqual(captured[0]["history"], ())
        self.assertEqual(result["winner"], "draw")
        self.assertTrue(all(event["victim"] is None for event in result["history"] if event["type"] == "dawn"))
        self.assertFalse(any(event["type"] == "death" for event in result["history"]))
        self.assertEqual([row["investigate"]["result"] for row in result["night_actions"]],
                         ["clear", "mafia", "mafia"])
        first = result["night_actions"][0]
        self.assertEqual(first["advice"], {"actor": self.mafioso, "target": other_primary_target})
        self.assertEqual(first["kill"], {"actor": self.godfather, "target": victim, "executor": self.mafioso})
        detective_day2 = next(obs for obs in captured if obs["phase"] == "talk"
                              and obs["seat"] == self.detective and obs["day"] == 2)
        self.assertEqual(detective_day2["checks"], ((self.godfather, "clear"), (self.mafioso, "mafia")))
        self.assertTrue(all(event["type"] in ("dawn", "death", "talk", "votes")
                            for obs in captured for event in obs["history"]))

    def test_promotion_retains_original_reveal(self):
        victim1, victim2 = self.citizens[:2]
        observations = []

        def policy(obs, rng):
            observations.append(obs)
            phase, day = obs["phase"], obs["day"]
            if phase == "kill":
                return victim1 if day == 1 else victim2
            if phase == "protect":
                return victim1 if day == 1 else self.doctor
            if phase == "investigate":
                return self.mafioso
            if phase == "vote":
                victim = self.godfather if day == 1 else self.mafioso
                return victim if victim in obs["legal"] else None
            return quiet(obs, rng)

        result = play(self.seed, policy, trace=True)
        self.assertEqual((result["winner"], result["days"]), ("town", 2))
        audit = result["night_actions"][1]
        self.assertEqual(audit["advice"], {"actor": None, "target": None})
        self.assertEqual(audit["kill"], {"actor": self.mafioso, "target": victim2, "executor": self.mafioso})
        self.assertEqual(audit["investigate"]["result"], "clear")
        promoted = next(obs for obs in observations if obs["phase"] == "kill" and obs["day"] == 2)
        self.assertEqual((promoted["seat"], promoted["role"], promoted["faction"]),
                         (self.mafioso, "godfather", "mafia"))
        self.assertIsNone(promoted["mafia_advice"])
        self.assertEqual([row["role"] for row in result["history"] if row.get("cause") == "vote"],
                         ["godfather", "mafioso"])

    def test_public_votes_require_strict_majority(self):
        victim = self.citizens[0]
        voters = [seat for seat in range(8) if seat != victim]

        def run(vote_count):
            def policy(obs, rng):
                if obs["phase"] in ("kill", "protect"):
                    return victim
                if obs["phase"] == "vote":
                    self.assertNotIn(obs["seat"], obs["legal"])
                    self.assertFalse(any(event["type"] == "votes" for event in obs["history"]))
                    return victim if obs["seat"] in voters[:vote_count] else None
                return quiet(obs, rng)

            return play(self.seed, policy, trace=True, max_days=1)

        tied = run(4)
        ballot = tied["history"][-1]
        self.assertEqual(ballot["type"], "votes")
        self.assertEqual(ballot["majority"], 5)
        self.assertEqual(list(ballot["votes"].values()).count(victim), 4)
        self.assertEqual(tied["winner"], "draw")
        majority = run(5)
        self.assertEqual(majority["history"][-1],
                         {"type": "death", "day": 1, "seat": victim, "role": "citizen", "cause": "vote"})

    def test_mafia_wins_at_parity_before_talk(self):
        def policy(obs, rng):
            if obs["phase"] == "kill":
                return self.citizens[obs["day"] - 1]
            if obs["phase"] == "protect":
                return self.godfather if self.godfather in obs["legal"] else self.mafioso
            return quiet(obs, rng)

        result = play(self.seed, policy, trace=True)
        self.assertEqual((result["winner"], result["days"]), ("mafia", 4))
        last_day = [event["type"] for event in result["history"] if event["day"] == 4]
        self.assertEqual(last_day, ["dawn", "death"])

    def test_fake_claim_public_and_rng_and_history_isolated(self):
        victim = self.citizens[0]

        def run(mutate):
            draws = {}

            def policy(obs, rng):
                phase, day, seat = (obs[k] for k in ("phase", "day", "seat"))
                draws[day, phase, seat] = rng.random()
                if phase == "advise" and mutate:
                    for _ in range(30):
                        rng.random()
                if mutate and obs["history"]:
                    obs["history"][0]["victim"] = -1
                    for event in obs["history"]:
                        if event["type"] == "votes":
                            event["votes"][0] = -1
                if phase == "talk" and seat == self.mafioso:
                    return {"claim": "detective", "suspect": self.godfather,
                            "result": "mafia", "private_extra": "discarded"}
                if day == 1 and phase in ("kill", "protect"):
                    return victim
                return quiet(obs, rng)

            return play(self.seed, policy, trace=True, max_days=2), draws

        normal, normal_draws = run(False)
        changed, changed_draws = run(True)
        self.assertEqual(changed, normal)
        self.assertEqual(changed_draws, normal_draws)
        claim = next(event for event in normal["history"] if event["type"] == "talk"
                     and event["seat"] == self.mafioso)
        self.assertEqual(set(claim), {"type", "day", "seat", "claim", "suspect", "result"})
        self.assertEqual((claim["claim"], claim["suspect"], claim["result"]),
                         ("detective", self.godfather, "mafia"))

    def test_untraced_results_and_illegal_actions(self):
        untraced = play(self.seed, quiet, max_days=1)
        self.assertEqual(untraced, {"winner": "draw", "days": 1, "history": (),
                                    "initial_roles": (), "night_actions": ()})

        def bad_target(obs, rng):
            return None if obs["phase"] == "kill" else quiet(obs, rng)

        def bad_claim(obs, rng):
            if obs["phase"] == "talk":
                return {"claim": "doctor", "suspect": obs["legal"][0], "result": "clear"}
            return quiet(obs, rng)

        with self.assertRaisesRegex(ValueError, "Illegal kill target"):
            play(self.seed, bad_target, max_days=1)
        with self.assertRaisesRegex(ValueError, "Illegal talk action"):
            play(self.seed, bad_claim, max_days=1)


if __name__ == "__main__":
    unittest.main()
