from copy import deepcopy
import json
import unittest

from object_world import COMPOSURE_LIMIT, FAMILIARITY, HALF_LIFE_MINUTES, ObjectWorld, shared_baseline


def offer(to, reason="We are neighbors.", memory=None):
    return {"choice": "share", "recipient": to, "reason": reason, "witnessed": memory,
            "terms": {"memory": .28 if memory else 0}}


def giving(w, day, minute, actor, to, *, reason="We are neighbors.", memory=None, trust=.55, base=50):
    return w.resolve(day, minute, actor, offer(to, reason, memory), recipient_trust=trust, recipient_composure=base)


class ObjectWorldTests(unittest.TestCase):
    def test_stable_custody_and_cleanup_after_interruption(self):
        w = ObjectWorld()
        ids = w.serve(1, 425, [0, 1, 2])
        given = giving(w, 1, 425, 0, 1)
        self.assertEqual(given["public"]["object_id"], ids[0])
        self.assertEqual(given["public"]["holder"], 1)
        w.resolve(1, 425, 1, {"choice": "keep", "recipient": None, "reason": "Hungry"})
        giving(w, 1, 425, 2, 0)
        self.assertCountEqual(w.leave(1, 430, 1), [ids[0], ids[1]])
        self.assertEqual(w.consume(1, 443, 0), [ids[2]])
        self.assertEqual(w.consume(1, 443, 2), [])
        self.assertTrue(all(obj["holder"] is None for obj in w.objects.values()))
        self.assertEqual(w.objects[ids[0]]["support"], "plate")
        self.assertEqual(w.objects[ids[2]]["state"], "consumed")
        self.assertEqual(given["public"]["holder"], 1)  # Historical custody stays immutable as the world moves.
        with self.assertRaises(ValueError):
            w.consume(1, 444, 0)

    def test_invalid_operations_never_partially_transfer_a_roll(self):
        w = ObjectWorld()
        w.serve(1, 425, [0, 1])
        receipt = w.snapshot()
        for action in [lambda: giving(w, 1, 425, 0, 2), lambda: giving(w, 1, 425, 0, 0),
                       lambda: giving(w, 1, 424, 0, 1), lambda: giving(w, 1, 425, 0, 1, trust=2),
                       lambda: w.serve(1, 425, [0]), lambda: w.consume(1, 430, 0, "market")]:
            with self.assertRaises(ValueError):
                action()
            self.assertEqual(w.snapshot(), receipt)
        giving(w, 1, 425, 0, 1)
        with self.assertRaises(ValueError):
            giving(w, 1, 426, 0, 1)
        self.assertEqual(json.loads(json.dumps(w.snapshot())), w.snapshot())

    def test_identical_visible_gifts_can_have_different_private_intents(self):
        w = ObjectWorld()
        w.serve(1, 425, [2, 3])
        altered = deepcopy(w)
        thanks = giving(w, 1, 425, 2, 3, reason="Theo defended me.", memory={"kind": "heard_defend", "uid": "d1-4"})
        civic = giving(altered, 1, 425, 2, 3)
        self.assertNotEqual(thanks["intent"], civic["intent"])
        self.assertEqual(thanks["public"], civic["public"])
        self.assertEqual(thanks["perception"], civic["perception"])
        self.assertEqual(thanks["perception"]["familiarity"], FAMILIARITY)
        self.assertNotIn("reason", thanks["public"])
        returned = giving(w, 1, 425, 3, 2)
        self.assertEqual(returned["perception"]["prior_given"], 0)
        w.serve(2, 1865, [2, 3])
        later = giving(w, 2, 1865, 2, 3)
        self.assertEqual(later["perception"]["prior_given"], 1)
        self.assertIn("returning", later["perception"]["inference"])
        self.assertGreater(later["perception"]["familiarity"], FAMILIARITY)

    def test_impulses_are_local_bounded_and_fade_on_the_clock(self):
        w, muted = ObjectWorld(response_gain=2), ObjectWorld(response_gain=0)
        for branch in (w, muted):
            branch.serve(1, 425, range(8))
            for giver in range(1, 8):
                giving(branch, 1, 425, giver, 0)
        self.assertEqual(w.objects, muted.objects)
        self.assertEqual(muted.effective_composure(0, 50, 425), 50)
        self.assertEqual(muted.interactions[-1]["perception"]["trust_delta"], 0)
        self.assertEqual(w.effective_composure(1, 50, 425), 50)
        effect = w.effective_composure(0, 50, 425) - 50
        self.assertGreater(effect, 0)
        self.assertLess(effect, COMPOSURE_LIMIT)
        self.assertAlmostEqual(w.effective_composure(0, 50, 425 + HALF_LIFE_MINUTES) - 50, effect / 2)
        self.assertLessEqual(w.effective_composure(0, 98, 425), 100)
        gifts = [row["perception"] for row in w.interactions if row["perception"]]
        self.assertLess(gifts[-1]["composure_delta"], gifts[0]["composure_delta"])
        self.assertTrue(all(0 <= gift["trust_delta"] <= .090001 for gift in gifts))

    def test_same_body_and_support_rule_apply_to_every_villager(self):
        w = ObjectWorld()
        ids = w.serve(1, 425, range(8))
        baseline = shared_baseline()
        self.assertEqual(baseline["social"]["familiarity"], FAMILIARITY)
        for actor in range(8):
            row = w.drop(ids[actor], 426, actor, height_m=1)["public"]
            self.assertAlmostEqual(row["fall_seconds"] ** 2 * baseline["physics"]["gravity_m_s2"], 2)
            self.assertEqual(row["support"], baseline["physics"]["unsupported_destination"])
            self.assertEqual(w.consume(1, 426, actor), [])
        self.assertEqual(len(w.objects), 8)

    def test_purchase_retains_ownership_and_each_ride_records_actual_departure(self):
        w = ObjectWorld()
        acquired = w.purchase(2, 1880, 2, "bicycle", "market", "Travel to work sooner")
        bike = acquired["public"]["object_id"]
        self.assertEqual(w.objects[bike]["place"], "with holder")
        self.assertEqual(acquired["public"]["place"], "market")
        self.assertNotIn("goal", acquired["public"])
        args = {"destination": "mill", "walking_minutes": 13, "riding_minutes": 9}
        with self.assertRaises(ValueError):
            w.use(bike, 1900, 3, "market", "Get to work", **args)
        ride = w.use(bike, 1900, 2, "market", {"goal": "Earn wages", "reason": "My shift is starting"}, **args)
        self.assertEqual(ride["public"]["object_id"], bike)
        self.assertEqual(ride["public"]["walking_minutes"] - ride["public"]["riding_minutes"], 4)
        self.assertEqual(ride["intent"]["goal"], "Earn wages")
        later = w.use(bike, 3300, 2, "home2", "Get to work", **args)
        self.assertEqual(later["public"]["day"], 3)
        self.assertEqual(w.objects[bike]["holder"], 2)
        self.assertEqual(w.objects[bike]["day"], 2)
        self.assertEqual(len(w.objects), 1)
        with self.assertRaises(ValueError):
            w.drop(bike, 3301, 2)


if __name__ == "__main__":
    unittest.main()
