"""Counterfactual and private-seat checks for the individual game entry."""

from copy import deepcopy
from random import Random
import unittest

from game import deal_roles, play, play_individual


BASE_DEAL = 77
DECISION_SEED = 190_234


def silent(obs):
    if obs["phase"] == "talk":
        return {}
    if obs["phase"] == "vote" or not obs["legal"]:
        return None
    return obs["legal"][0]


def matched_public_actions(obs):
    phase, day = obs["phase"], obs["day"]
    if phase in ("kill", "protect"):
        return 4 if day == 1 else 6
    if phase in ("advise", "investigate"):
        return 7
    return silent(obs)


def town_win_actions(obs):
    day, phase = obs["day"], obs["phase"]
    if phase == "kill":
        return 1 if day == 1 else 4
    if phase == "protect":
        return 0 if day == 1 else 6
    if phase == "vote":
        target = 3 if day == 1 else 5
        return target if target in obs["legal"] else None
    return silent(obs)


class Recorder:
    def __init__(self, seat, decision=silent):
        self.seat = seat
        self.decision = decision
        self.journal = []

    def __call__(self, obs, rng):
        if self.seat != obs["seat"]:
            raise AssertionError("Dispatcher routed a decision to the wrong private seat")
        self.journal.append((deepcopy(obs), rng.random()))
        return self.decision(obs)


def make_players(decision=silent):
    return tuple(Recorder(seat, decision) for seat in range(8))


class BlindTest(unittest.TestCase):
    def compare_deals(self, seed2, swap, matching_seats):
        base_roles = list(deal_roles(BASE_DEAL))
        left, right = swap
        base_roles[left], base_roles[right] = base_roles[right], base_roles[left]
        self.assertEqual(list(deal_roles(seed2)), base_roles)
        first, second = (make_players(matched_public_actions) for _ in range(2))

        left_result = play_individual(BASE_DEAL, first, decision_seed=DECISION_SEED,
                                      trace=True, max_days=2)
        right_result = play_individual(seed2, second, decision_seed=DECISION_SEED,
                                       trace=True, max_days=2)
        self.assertNotEqual(left_result["initial_roles"], right_result["initial_roles"])
        self.assertEqual(left_result["history"], right_result["history"])
        for seat in matching_seats:
            # Compare every known channel, not merely the public history.
            # Journals contain the complete observation and its first RNG draw.
            self.assertEqual(first[seat].journal, second[seat].journal)
        self.assertNotEqual(first[left].journal, second[left].journal)
        return first

    def test_hidden_role_swaps_keep_known_views_and_rng_identical(self):
        observers = self.compare_deals(337, (0, 2), (1, 3, 4, 5, 6, 7))
        godfather = observers[3]
        self.assertEqual([(obs["day"], obs["mafia_advice"]) for obs, _ in godfather.journal
                          if obs["phase"] == "kill"], [(1, 7), (2, 7)])
        self.assertTrue(all(obs["mafia_advice"] is None for agent in observers for obs, _ in agent.journal
                            if obs["phase"] != "kill"))

        observers = self.compare_deals(2071, (1, 3), (0, 2, 4, 6, 7))
        detective = observers[2]
        self.assertEqual([(obs["day"], obs["checks"]) for obs, _ in detective.journal if obs["phase"] == "vote"],
                         [(1, ((7, "clear"),)), (2, ((7, "clear"), (7, "clear")))])

    def test_per_seat_memory_and_pending_ballots_are_private(self):
        def mutate_contract_and_vote(obs):
            if obs["phase"] == "vote":
                obs["contract"]["payoff"]["win"] = 99
                return obs["legal"][0]
            return matched_public_actions(obs)

        players = make_players(mutate_contract_and_vote)
        result = play_individual(BASE_DEAL, players, decision_seed=DECISION_SEED,
                                 trace=True, max_days=1)
        self.assertEqual(len({id(player.journal) for player in players}), 8)
        self.assertTrue(all(agent.journal for agent in players))
        views = [obs for agent in players for obs, _ in agent.journal]
        self.assertTrue(all(obs["contract"]["payoff"]["win"] == 1.0 for obs in views))
        self.assertTrue(all("rewards" not in obs and "initial_roles" not in obs
                            and "decision_seed" not in obs and "seed" not in obs for obs in views))
        self.assertEqual(views[0]["contract"]["role_counts"]["citizen"], 4)
        self.assertIn("individually", views[0]["contract"]["scoreboard"]["entry"])
        ballots = [obs for obs in views if obs["phase"] == "vote"]
        self.assertEqual(len(ballots), 8)
        self.assertTrue(all(obs["history"] == ballots[0]["history"] for obs in ballots))
        self.assertFalse(any(event["type"] == "votes" for event in ballots[0]["history"]))
        published = next(event for event in result["history"] if event["type"] == "votes")
        self.assertEqual(published["votes"], {obs["seat"]: obs["legal"][0] for obs in ballots})

    def test_reward_covers_removed_players_and_does_not_require_trace(self):
        traced = play_individual(BASE_DEAL, make_players(town_win_actions), decision_seed=DECISION_SEED, trace=True)
        blind = play_individual(BASE_DEAL, make_players(town_win_actions), decision_seed=DECISION_SEED)
        self.assertEqual(traced["winner"], "town")
        self.assertEqual(blind["winner"], "town")
        self.assertEqual(blind["rewards"], (1.0, 1.0, 1.0, 0.0, 1.0, 0.0, 1.0, 1.0))
        self.assertEqual(blind["rewards"], traced["rewards"])
        self.assertTrue(any(row.get("cause") == "night" and row["seat"] == 1 for row in traced["history"]))
        self.assertEqual((blind["history"], blind["initial_roles"], blind["night_actions"]), ((), (), ()))
        draw = play_individual(BASE_DEAL, make_players(), decision_seed=DECISION_SEED, max_days=1)
        self.assertEqual(draw["rewards"], (0.5,) * 8)

    def test_first_night_victim_receives_own_brief_and_result(self):
        lifecycle = []

        class HookRecorder(Recorder):
            def on_deal(self, view):
                self.brief = deepcopy(view)
                view["contract"]["payoff"]["win"] = 99
                lifecycle.append(("deal", self.seat))

            def __call__(self, obs, rng):
                lifecycle.append(("decision", self.seat))
                return super().__call__(obs, rng)

            def on_result(self, reward):
                self.payoff = reward
                lifecycle.append(("result", self.seat))

        ordinary = make_players(town_win_actions)
        hooked = tuple(HookRecorder(seat, town_win_actions) for seat in range(8))
        plain = play_individual(BASE_DEAL, ordinary, decision_seed=DECISION_SEED, trace=True)
        result = play_individual(BASE_DEAL, hooked, decision_seed=DECISION_SEED, trace=True)
        self.assertEqual(plain, result)
        self.assertEqual(lifecycle[:8], [("deal", seat) for seat in range(8)])
        self.assertEqual(lifecycle[-8:], [("result", seat) for seat in range(8)])

        first_victim = hooked[1]
        self.assertFalse(first_victim.journal)
        self.assertEqual(first_victim.brief["role"], "citizen")
        self.assertEqual(first_victim.payoff, 1.0)
        for seat, (ordinary_player, player) in enumerate(zip(ordinary, hooked)):
            self.assertEqual(player.journal, ordinary_player.journal)
            self.assertEqual(set(player.brief), {"seat", "role", "faction", "team", "contract"})
            self.assertEqual(player.brief["seat"], seat)
            self.assertEqual(player.brief["role"], result["initial_roles"][seat])
            self.assertEqual(player.brief["team"], (3, 5) if seat in (3, 5) else ())
            self.assertEqual(player.brief["faction"], "mafia" if seat in (3, 5) else "town")
            self.assertEqual(player.brief["contract"]["payoff"]["win"], 1.0)
            self.assertEqual(type(player.payoff), float)
            self.assertEqual(player.payoff, result["rewards"][seat])

    def test_changing_decision_seed_changes_rng_without_changing_the_deal(self):
        first, second = (make_players(matched_public_actions) for _ in range(2))
        left = play_individual(BASE_DEAL, first, decision_seed=DECISION_SEED, trace=True, max_days=1)
        right = play_individual(BASE_DEAL, second, decision_seed=DECISION_SEED + 1, trace=True, max_days=1)
        self.assertEqual(left, right)
        for a, b in zip(first, second):
            self.assertEqual([obs for obs, _ in a.journal], [obs for obs, _ in b.journal])
            self.assertNotEqual([draw for _, draw in a.journal], [draw for _, draw in b.journal])

    def test_rejects_shared_callables_and_keeps_legacy_rng(self):
        single = Recorder(0)
        with self.assertRaisesRegex(ValueError, "distinct"):
            play_individual(BASE_DEAL, (single,) * 8, decision_seed=DECISION_SEED)
        with self.assertRaisesRegex(ValueError, "distinct"):
            play_individual(BASE_DEAL, tuple(single.__call__ for _ in range(8)), decision_seed=DECISION_SEED)
        with self.assertRaisesRegex(ValueError, "eight"):
            play_individual(BASE_DEAL, make_players()[:7], decision_seed=DECISION_SEED)

        received = []

        def legacy(obs, rng):
            received.append((obs, rng.random()))
            return silent(obs)

        result = play(BASE_DEAL, legacy, trace=True, max_days=1)
        self.assertNotIn("rewards", result)
        self.assertEqual(result["initial_roles"], deal_roles(BASE_DEAL))
        self.assertTrue(all("contract" not in obs for obs, _ in received))
        first, draw = received[0]
        key = f"social-deduction:decision:{BASE_DEAL}:{first['day']}:{first['phase']}:{first['seat']}"
        self.assertEqual(draw, Random(key).random())


if __name__ == "__main__":
    unittest.main()
