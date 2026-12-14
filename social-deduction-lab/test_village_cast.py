from copy import deepcopy
import json
import unittest

from debate_meeting import DebatePopulation
from personality import SHARED_BELIEF, TRAITS, default_profiles
from village import BASE_POLICY, _Village, simulate
from village_cast import generate_cast, validate_cast
from village_match import play_evening


class VillageCastTests(unittest.TestCase):
    def test_seed_reproduces_people_and_different_seeds_change_every_kind_of_detail(self):
        cast = generate_cast(8703)
        self.assertEqual(cast, generate_cast("8703"))
        self.assertEqual(validate_cast(json.loads(json.dumps(cast))[::-1]), cast)
        self.assertEqual(len({p["name"] for p in cast}), 8)
        self.assertEqual(len({p["background"] for p in cast}), 8)
        for field in ("name", "background", "employer", "goal", "personality"):
            self.assertNotEqual([p[field] for p in cast], [p[field] for p in generate_cast(8704)])
        for p in cast:
            self.assertEqual(set(p["personality"]), set(TRAITS))
            self.assertTrue(all(0 <= value <= 100 for value in p["personality"].values()))

    def test_invalid_snapshots_cannot_alias_residents_or_use_unknown_locations(self):
        cast = generate_cast(171)
        for replacements in ({"id": False}, {"id": 1}, {"name": cast[1]["name"]},
                             {"employer": "lake"}, {"price": -4}, {"price": True}, {"personality": {}}):
            with self.subTest(replacements=replacements):
                with self.assertRaises(ValueError):
                    validate_cast([{**cast[0], **replacements}, *cast[1:]])
        copy = validate_cast(cast)
        copy[0]["personality"]["tact"] = -1
        self.assertGreaterEqual(cast[0]["personality"]["tact"], 0)

    def test_simulator_uses_actual_identities_and_separate_role_stream(self):
        cast = generate_cast(888)
        def start(rows, sliders=None):
            return _Village(54, 2, 40, 1140, (BASE_POLICY,) * 8, True, True, True, True,
                            "interactive", sliders, roster=rows)
        world = start(cast)
        classic = start(None, default_profiles())
        self.assertEqual(classic.calendar, world.calendar)
        self.assertEqual(classic.households, world.households)
        opts = world.match_inputs(1)
        for i, (p, row) in enumerate(zip(world.people, cast, strict=True)):
            self.assertEqual((p.name, p.employer, p.goal, p.price),
                             (row["name"], row["employer"], row["goal"], row["price"]))
            self.assertEqual(opts["names"][i], row["name"])
            self.assertEqual(opts["private_context"][i]["personality"], row["personality"])
            self.assertEqual(opts["private_context"][i]["shared_belief"], SHARED_BELIEF)
        edited = {p["id"]: deepcopy(p["personality"]) for p in cast}
        edited[2]["assertiveness"] = 1
        alternative = start(cast, edited)
        self.assertEqual(alternative.people[2].personality["assertiveness"], 1)
        self.assertEqual(alternative.calendar, world.calendar)
        self.assertNotEqual(world.people[2].personality["assertiveness"], 1)
        run = simulate(54, 2, prize=40, invite=1140, trace=True, fear=True, debate_mode="interactive", roster=cast)
        self.assertEqual(run["roster"], cast)
        self.assertEqual([p["background"] for p in run["people"]], [p["background"] for p in cast])
        wages = [e for e in run["events"] if e["type"] == "wage"]
        self.assertTrue(wages)
        for event in wages:
            p = cast[event["actors"][0]]
            self.assertIn(p["name"], event["text"])
            self.assertIn(p["employer"], event["text"])
        world.supper_override = (1, "eat")
        world.advance_until(1079)
        world.people[2].coins = 0
        world.advance_until(1145)
        missing = next(e for e in world.events if e["type"] == "supper_unavailable")
        self.assertIn(cast[2]["name"], missing["text"])

    def test_new_neighbors_learn_their_own_tells_and_keep_their_voice_on_reload(self):
        ids = range(8)
        old = DebatePopulation.load(ids)
        cast = generate_cast(8703)
        new = DebatePopulation.load(ids, cast)
        different = DebatePopulation.load(ids, generate_cast(8704))
        self.assertTrue(any(listener.peers for listener in old.listeners.values()))
        self.assertTrue(all(not listener.peers for listener in new.listeners.values()))
        self.assertEqual(new.speakers[2].values, old.speakers[2].values)
        self.assertEqual(new.speakers[2].matches, 0)
        self.assertNotEqual(new.speakers[2].pace, different.speakers[2].pace)
        self.assertNotEqual(new.speakers[2].comfort, different.speakers[2].comfort)
        play_evening(11, ids, decision_seed=22, max_days=2, debate_mode="interactive",
                     debaters=new, names={row["id"]: row["name"] for row in cast})
        self.assertTrue(any(peer["heard"] for listener in new.listeners.values() for peer in listener.peers.values()))
        restored = DebatePopulation(ids, json.loads(json.dumps(new.snapshot())))
        self.assertEqual(new.snapshot(), restored.snapshot())
        original_voice = (new.speakers[2].pace, new.speakers[2].comfort)
        self.assertEqual((restored.speakers[2].pace, restored.speakers[2].comfort), original_voice)
        cast[2]["personality"]["assertiveness"] = 100
        rebuilt = DebatePopulation.load(ids, cast)
        self.assertEqual((rebuilt.speakers[2].pace, rebuilt.speakers[2].comfort), original_voice)


if __name__ == "__main__":
    unittest.main()
