import unittest
from copy import deepcopy

from personality import SHARED_BELIEF, default_profiles
from village import BASE_POLICY, BREAKFAST, BREAKFAST_MINUTES, DAY, SUPPER, _Village


class VillagePersonalityTest(unittest.TestCase):
    def world(self, trace=False, seed=2):
        return _Village(seed, 2, 12, 1140, (BASE_POLICY,) * 8, trace, True, True, True,
                        "interactive", default_profiles())

    def test_checkpoint_waits_for_clock_and_resumes_without_a_redraw(self):
        observed, compact = self.world(True), self.world()
        observed.advance_until(SUPPER - 1)
        compact.advance_until(SUPPER - 1)
        self.assertEqual(compact.now, SUPPER - 1)
        self.assertEqual(compact.queue[0][0], SUPPER)
        compact.trace = True
        end = DAY + BREAKFAST + BREAKFAST_MINUTES
        compact.advance_until(end)
        observed.advance_until(end)
        self.assertEqual(compact.people, observed.people)
        self.assertEqual(compact.evenings, observed.evenings)
        self.assertEqual(compact.events, [e for e in observed.events if e["minute"] >= SUPPER])
        with self.assertRaises(ValueError):
            compact.advance_until(end - 1)

    def test_supper_happens_in_real_time_and_only_inez_skips(self):
        original = self.world()
        original.advance_until(SUPPER - 1)
        fed, skipped = deepcopy(original), deepcopy(original)
        for w, treatment in ((fed, "eat"), (skipped, "skip")):
            w.trace = True
            w.supper_override = (1, treatment)
            w.advance_until(1140)
        paid = next(e for e in fed.events if e["type"] == "meal" and e["actors"] == [2])
        finished = next(e for e in fed.events if e["type"] == "supper_finished" and e["actors"] == [2])
        declined = next(e for e in skipped.events if e["type"] == "supper_skipped")
        self.assertEqual((paid["minute"], 2), (declined["minute"], paid["cost"]))
        self.assertEqual((finished["minute"] - paid["minute"], finished["place"]), (25, "tavern"))
        self.assertIn(1, fed.people[2].supper)
        self.assertNotIn(1, skipped.people[2].supper)
        self.assertEqual(fed.people[2].coins + 2, skipped.people[2].coins)
        self.assertLess(fed.person_view(fed.people[2])["mood"]["strain"],
                        skipped.person_view(skipped.people[2])["mood"]["strain"])
        self.assertEqual([p.supper for p in fed.people if p.id != 2], [p.supper for p in skipped.people if p.id != 2])
        self.assertEqual(fed.calendar, skipped.calendar)

    def test_cannot_pay_for_supper(self):
        w = self.world(True)
        w.advance_until(SUPPER - 1)
        w.people[2].coins = 0
        w.supper_override = (1, "eat")
        w.advance_until(1145)
        self.assertNotIn(1, w.people[2].supper)
        self.assertTrue(any(e["type"] == "supper_unavailable" and "afford" in e["text"] for e in w.events))

    def test_leaving_midmeal_records_the_interruption_once(self):
        w = self.world(True)
        w.advance_until(SUPPER)
        p = w.people[2]
        while p.active_supper is None:
            w.advance_until(w.queue[0][0])
        before, due = p.coins, p.busy_until
        w.advance_until(due - 16)
        w.move(p, p.home, 1, "rest")
        w.advance_until(due + 5)
        interrupted = [e for e in w.events if e["type"] == "supper_interrupted" and e["actors"] == [p.id]]
        self.assertEqual([e["minutes_eating"] for e in interrupted], [9])
        self.assertEqual(interrupted[0]["place"], "tavern")
        self.assertEqual(p.coins, before)
        self.assertNotIn(1, p.supper)

    def test_a_witnessed_game_remark_and_a_real_roll_can_change_breakfast(self):
        w = self.world(True)
        w.advance_until(DAY + BREAKFAST)
        decisions = [e for e in w.events if e["day"] == 2 and e["type"] == "breakfast_choice"]
        public = [e for e in w.events if e["day"] == 2 and e["type"] == "breakfast"]
        table = [p for p in w.people if p.breakfast[2]["choice"] in ("share", "keep")]
        self.assertEqual(len(public), 8)
        self.assertTrue(table)
        self.assertEqual(sum(p.breakfast[2]["rolls"] for p in table), len(table))
        self.assertTrue(all(p.place == "tavern" and p.mode == "eat" and not p.breakfast[2]["finished"] for p in table))
        self.assertTrue(all("terms" not in e and "witnessed" not in e for e in public))
        witnessed = [e for e in decisions if (e.get("witnessed") or {}).get("uid")]
        self.assertTrue(witnessed)
        for e in witnessed:
            self.assertIn(e["witnessed"], w.people[e["actor"]].memory)
            self.assertEqual(e["witnessed"]["speaker"], e["recipient"])
            self.assertEqual(e["witnessed"]["day"], 1)
            self.assertEqual(e["score"], max(a["score"] for a in e["alternatives"]))
            self.assertGreater(e["terms"]["shared_belief"], 0)
        frame = w.frames[-1]
        w.advance_until(DAY + BREAKFAST + BREAKFAST_MINUTES)
        self.assertTrue(all(p.breakfast[2]["finished"] for p in table))
        self.assertTrue(all(p.breakfast[2]["hunger_after"] < p.breakfast[2]["hunger_before"] for p in table))
        self.assertTrue(all(not frame["agents"][p.id]["breakfast"]["finished"] for p in table))

    def test_breakfast_uses_own_need_and_own_witnesses(self):
        w = self.world()
        w.advance_until(SUPPER - 1)
        p, peer = w.people[2], w.people[4]
        p.memory.clear()
        p.hunger, p.energy, p.t = 10, 100, w.now
        control, _ = w.roll_choice(p, [p, peer], 2)
        self.assertEqual(control["choice"], "share")
        peer.memory.append({"day": 1, "kind": "heard_defend", "speaker": peer.id, "target": p.id})
        peer.hunger = 100
        unchanged, _ = w.roll_choice(p, [p, peer], 2)
        self.assertEqual(control, unchanged)
        p.hunger = 95
        hungry, _ = w.roll_choice(p, [p, peer], 2)
        self.assertEqual(hungry["choice"], "keep")
        own = w.match_inputs(2)["private_context"][2]
        self.assertEqual(own["shared_belief"], SHARED_BELIEF)
        self.assertEqual(own["personality"], p.personality)
        self.assertNotIn("personalities", own)
        self.assertFalse(any("personality" in k or "role" in k for k in w.snapshot_public(2)))

    def test_after_a_midnight_invitation_the_table_is_still_reachable(self):
        worlds = [_Village(27, 2, 40, 0, (BASE_POLICY,) * 8, trace, True, True, True,
                           "interactive", default_profiles()) for trace in (True, False)]
        for w in worlds:
            w.advance_until(350)
            self.assertTrue(all(p.place == p.home and p.mode == "sleep" for p in w.people))
            w.advance_until(BREAKFAST + BREAKFAST_MINUTES)
            self.assertTrue(any(p.breakfast[1]["finished"] for p in w.people))
        self.assertEqual(worlds[0].people, worlds[1].people)


if __name__ == "__main__":
    unittest.main()
