import unittest

from village import BASE_POLICY, simulate


class VillageTest(unittest.TestCase):
    def test_same_invitation_view_precedes_personal_decisions(self):
        usual = simulate(8, 1)
        changed = [BASE_POLICY] * 8
        changed[0] = (*BASE_POLICY[:-1], 20.0)
        alternate = simulate(8, 1, policies=changed)
        original, intervention = usual["evenings"][0], alternate["evenings"][0]
        self.assertEqual(original["public"], intervention["public"])
        self.assertTrue(original["accepted"][0])
        self.assertFalse(intervention["accepted"][0])
        self.assertTrue(all(isinstance(value, (int, float)) for value in original["public"].values()))

    def test_all_accepting_does_not_start_without_all_arriving(self):
        day = simulate(8, 1)["evenings"][0]
        self.assertTrue(all(day["accepted"]))
        self.assertEqual(sum(day["arrived"]), 7)
        self.assertFalse(day["started"])
        self.assertIsNone(day["game"])
        self.assertEqual(day["payouts"], [0] * 8)

    def test_prize_can_pay_for_next_morning_purchase_before_work(self):
        played = simulate(0, 3, prize=8, invite=1140, trace=True)
        control = simulate(0, 3, prize=0, invite=1140)
        jun = 6
        evening = played["evenings"][1]
        purchase = next(p for p in played["purchases"] if p["id"] == jun)
        self.assertEqual(evening["payouts"][jun], 8)
        self.assertLess(evening["cash_after_game"][jun] - 8, purchase["cost"])
        self.assertEqual(purchase["day"], 3)
        self.assertLess(purchase["time"], 480)
        self.assertLess(evening["game_end_minute"], purchase["minute"])
        self.assertFalse(any(e["type"] == "wage" and jun in e["actors"] and
                             evening["game_end_minute"] < e["minute"] < purchase["minute"]
                             for e in played["events"]))
        self.assertFalse(any(p["id"] == jun for p in control["purchases"]))

    def test_supper_cost_and_trace_do_not_change_the_simulation(self):
        played = simulate(0, 3, trace=True)
        compact = simulate(0, 3)
        for key in compact:
            self.assertEqual(compact[key], played[key])
        evening = played["evenings"][2]
        self.assertTrue(evening["started"])
        self.assertEqual(evening["missed_supper"], list(range(8)))
        self.assertTrue(all(e["witnesses"] == e["actors"] for e in played["events"] if e["audience"] == "private"))
        minutes = [frame["minute"] for frame in played["frames"]]
        self.assertEqual(minutes, sorted(set(minutes)))
        game_start = next(frame for frame in played["frames"] if frame["minute"] == evening["game_start_minute"])
        self.assertTrue(all(p["place"] == "hall" and p["action"] == "game" for p in game_start["agents"]))
        for resident in played["final"]:
            self.assertTrue(all(e["observer"] == resident["id"] for e in resident["memory"] if "observer" in e))


if __name__ == "__main__":
    unittest.main()
