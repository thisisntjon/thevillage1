from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evening_replay import ATTENDANCE
from object_calibration import load_gain, save_calibration, validate_gain
from personality import default_profiles
from study_objects import audit_objects, cases, passes
from village import _Village


class ObjectBalanceTests(unittest.TestCase):
    def test_purchased_bicycle_changes_actual_arrival_and_is_never_used_while_shopping_for_it(self):
        weights = json.loads(ATTENDANCE.read_bytes())["weights"]
        world = _Village(27, 4, 40, 1140, weights, True, True, True, True,
                         "interactive", default_profiles(), 1.)
        inez = world.people[2]
        while not inez.bicycle_id:
            world.advance_until(world.queue[0][0])
        prices = [p for p in world.purchases if p["id"] == 2]
        self.assertEqual(len(prices), 1)
        self.assertEqual(prices[0]["coins_before"] - prices[0]["coins_after"], inez.price)
        while not any(e["public"]["action"] == "use" for e in world.object_world.interactions):
            world.advance_until(world.queue[0][0])
        ride = next(e["public"] for e in world.object_world.interactions if e["public"]["action"] == "use")
        self.assertEqual(ride["object_id"], inez.bicycle_id)
        self.assertGreater(ride["minute"], prices[0]["minute"])
        due = ride["minute"] + ride["riding_minutes"]
        self.assertEqual(inez.busy_until, due)
        self.assertLess(ride["riding_minutes"], ride["walking_minutes"])
        world.advance_until(due - 1)
        self.assertIsNotNone(inez.journey)
        world.advance_until(due)
        self.assertEqual(inez.place, ride["destination"])
        self.assertIsNone(inez.journey)

        snapshot = world.object_report()
        self.assertEqual(audit_objects(snapshot), [])
        duplicate = deepcopy(snapshot)
        duplicate["interactions"].append(next(e for e in duplicate["interactions"] if e["action"] == "consume"))
        self.assertTrue(audit_objects(duplicate))
        broken = deepcopy(snapshot)
        next(e for e in broken["interactions"] if e["action"] == "use")["actor"] = 7
        self.assertTrue(audit_objects(broken))

    def test_calibration_uses_separate_seeds_and_explicit_design_bounds(self):
        groups = [set(s for s, _, _ in cases(split, 32)) for split in ("calibration", "holdout", "long_holdout")]
        self.assertEqual(len(set.union(*groups)), 96)
        good = {"violations": 0, "gifts": 4, "median_composure_step": 3, "p95_composure_step": 4}
        self.assertTrue(passes(good))
        for change in ({"violations": 1}, {"gifts": 0}, {"median_composure_step": 0}, {"p95_composure_step": 7}):
            self.assertFalse(passes({**good, **change}))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "setting.json"
            save_calibration(path, {"version": 1, "gain": .5})
            self.assertEqual(load_gain(path), .5)
            with self.assertRaises(ValueError):
                save_calibration(path, {"gain": float("nan")})
            self.assertEqual(load_gain(path), .5)
        for value in (-.1, 3, "1", True, float("nan")):
            with self.assertRaises(ValueError):
                validate_gain(value)
