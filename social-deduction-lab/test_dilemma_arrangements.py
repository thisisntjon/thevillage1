import json
import unittest
from collections import Counter

from dilemma_arrangements import ACTIVE_TRAITS, arrangements
from personality import default_profiles


class DilemmaArrangementsTests(unittest.TestCase):
    def setUp(self):
        self.base = {i: p for i, p in default_profiles().items() if i < 4}
        self.rows = arrangements(self.base)

    def test_hundred_distinct_reproducible_arrangements_with_above_midpoint_humor(self):
        rows = self.rows
        self.assertEqual([r["id"] for r in rows], list(range(1, 101)))
        self.assertEqual(len({r["name"] for r in rows}), 100)
        self.assertEqual(len({json.dumps(r["profiles"], sort_keys=True) for r in rows}), 100)
        self.assertEqual(Counter(r["family"] for r in rows),
                         {"Reference": 2, "One slider": 32, "Shared sliders": 16, "Two and two": 18,
                          "Four specialties": 24, "One outlier": 8})
        self.assertEqual(arrangements(dict(reversed(tuple(self.base.items())))), rows)
        for row in rows:
            self.assertEqual(set(row["profiles"]), set(range(4)))
            for profile in row["profiles"].values():
                self.assertEqual(set(profile), set(ACTIVE_TRAITS))
                self.assertTrue(all(type(v) is int and 0 <= v <= 100 for v in profile.values()))
                self.assertTrue(56 <= profile["humor"] <= 68)

    def test_individual_contrasts_change_a_single_value_from_the_original(self):
        original = self.rows[0]["profiles"]
        self.assertEqual(original, {i: {t: p[t] for t in ACTIVE_TRAITS} for i, p in self.base.items()})
        variants = {}
        for row in self.rows:
            if row["family"] != "One slider":
                continue
            edits = [(i, t, p[t]) for i, p in row["profiles"].items() for t in ACTIVE_TRAITS
                     if p[t] != original[i][t]]
            self.assertEqual(len(edits), 1)
            i, t, value = edits[0]
            variants.setdefault((i, t), set()).add(value)
        self.assertEqual(variants, {(i, t): {56, 68} if t == "humor" else {0, 100}
                                    for i in range(4) for t in ACTIVE_TRAITS})

    def test_rotation_keeps_same_four_profiles_and_assigns_each_specialty_to_each_seat(self):
        rotations = [r["profiles"] for r in self.rows if r["family"] == "Four specialties"]
        specialties = {tuple(p[t] for t in ACTIVE_TRAITS) for p in rotations[0].values()}
        for i in range(4):
            assigned = Counter(tuple(r[i][t] for t in ACTIVE_TRAITS) for r in rotations)
            self.assertEqual(assigned, dict.fromkeys(specialties, 6))

    def test_editing_a_scenario_keeps_other_people_rows_and_the_cast_independent(self):
        self.rows[1]["profiles"][0]["humor"] = 0
        self.rows[0]["profiles"][1]["humor"] = 10
        self.assertEqual(self.rows[1]["profiles"][1]["humor"], 62)
        self.assertEqual(self.base, {i: p for i, p in default_profiles().items() if i < 4})
        self.assertEqual(self.rows[2]["profiles"][1]["humor"], self.base[1]["humor"])


if __name__ == "__main__":
    unittest.main()
