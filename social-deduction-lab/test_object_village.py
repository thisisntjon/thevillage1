import unittest
from copy import deepcopy

from object_world import shared_baseline
from personality import default_profiles
from village import BASE_POLICY, BREAKFAST, BREAKFAST_MINUTES, _Village


def breakfast_world(gain=1, trace=True):
    return _Village(27, 2, 40, 1140, (BASE_POLICY,) * 8, trace, True, True, True,
                    "interactive", default_profiles(), object_influence=gain)


class VillageObjectTests(unittest.TestCase):
    def test_served_portions_move_to_real_plates_then_feed_their_holder(self):
        world = breakfast_world()
        world.advance_until(BREAKFAST)
        diners = [p for p in world.people if p.active_breakfast == 1]
        items = world.object_report()["items"]
        self.assertEqual(sorted(p.id for p in diners), sorted(i["origin"] for i in items.values()))
        for p in diners:
            plate = [i for i, item in items.items() if item["holder"] == p.id]
            self.assertEqual(plate, p.breakfast[1]["object_ids"])
            self.assertEqual(len(plate), p.breakfast[1]["rolls"])
        world.advance_until(BREAKFAST + BREAKFAST_MINUTES)
        for p in diners:
            meal = p.breakfast[1]
            self.assertEqual(meal["consumed_ids"], meal["object_ids"])
            self.assertAlmostEqual(meal["hunger_after"], max(0, meal["hunger_before"] - 15 - 7 * len(meal["consumed_ids"])))
        self.assertEqual({i["state"] for i in world.object_report()["items"].values()}, {"consumed"})

    def test_hungry_villager_interrupted_before_finish_leaves_rolls_on_table(self):
        w = breakfast_world()
        w.advance_until(BREAKFAST + 5)
        person = next(p for p in w.people if p.breakfast[1].get("rolls", 0))
        ids = person.breakfast[1]["object_ids"]
        w.move(person, person.home, 1, "rest")
        hungry = person.needs(BREAKFAST + BREAKFAST_MINUTES)[0]
        w.advance_until(BREAKFAST + BREAKFAST_MINUTES)
        meal = person.breakfast[1]
        self.assertTrue(meal["interrupted"])
        self.assertFalse(meal["finished"])
        self.assertEqual(meal["left_ids"], ids)
        self.assertAlmostEqual(person.needs(w.now)[0], hungry)
        report = w.object_report()
        for item in ids:
            self.assertEqual(report["items"][item]["state"], "left")
            self.assertEqual(report["items"][item]["place"], "tavern")
            self.assertIsNone(report["items"][item]["holder"])
            self.assertFalse(any(e["object_id"] == item and e["action"] == "consume" for e in report["interactions"]))

    def test_receivers_have_local_inference_and_speakers_use_effective_composure(self):
        w = breakfast_world()
        w.advance_until(BREAKFAST)
        gifted = w.object_report()["impacts"]
        self.assertTrue(gifted)
        by_object = {r["object_id"]: r for r in gifted}
        for row in w.events:
            if row["type"] == "object_action":
                self.assertEqual(row["audience"], "public")
                self.assertFalse({"goal", "source_uid", "inference", "trust_delta", "composure_before"} & set(row))
            elif row["type"] == "object_intent":
                self.assertEqual(row["witnesses"], [row["actor"]])
                self.assertNotIn("inference", row)
            elif row["type"] == "object_interpretation":
                self.assertEqual(row["witnesses"], [by_object[row["object_id"]]["recipient"]])
                self.assertNotIn("goal", row)
                self.assertNotIn("source_uid", row)
        w.advance_until(1185)
        contexts = w.match_inputs(1)["private_context"]
        self.assertEqual([c["shared_baseline"] for c in contexts.values()], [shared_baseline()] * 8)
        for p in w.people:
            self.assertEqual(p.personality, default_profiles()[p.id])
            self.assertEqual(contexts[p.id]["effective_composure"], w.effective_profile(p)["composure"])
        w.advance_until(1186)
        game = w.evenings[0]["game"]
        observed = []
        for meeting in game["debate_rounds"]:
            for turn in meeting["turns"]:
                actor = turn["public"]["actor"]
                slider = turn["private"]["temperament"]["personality"]["composure"]
                self.assertEqual(slider, w.effective_profile(w.people[actor])["composure"])
                observed.append(slider > w.people[actor].personality["composure"])
        self.assertIn(True, observed)

    def test_zero_gain_keeps_physics_and_replaying_preserves_history(self):
        control, effect = breakfast_world(0, False), breakfast_world(1, True)
        control.advance_until(BREAKFAST + BREAKFAST_MINUTES)
        effect.advance_until(BREAKFAST + BREAKFAST_MINUTES)
        a, b = control.object_report(), effect.object_report()
        self.assertEqual(a["interactions"], b["interactions"])
        self.assertEqual(a["items"], b["items"])
        self.assertTrue(all(r["trust_delta"] == r["composure_delta"] == 0 for r in a["impacts"]))
        self.assertTrue(any(r["trust_delta"] > 0 and r["composure_delta"] > 0 for r in b["impacts"]))
        checkpoint = deepcopy(effect)
        checkpoint.trace = False
        for village in (effect, checkpoint):
            village.advance_until(1440 + BREAKFAST + BREAKFAST_MINUTES)
        self.assertEqual(effect.object_report(), checkpoint.object_report())
        self.assertEqual(effect.people, checkpoint.people)


if __name__ == "__main__":
    unittest.main()
