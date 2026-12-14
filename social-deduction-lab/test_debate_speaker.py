import json
from random import Random
import unittest

from debate_speaker import DebateSpeaker


NAMES = dict(enumerate(("Mira", "Rowan", "Inez", "Theo", "Sana", "Hugo", "Jun", "Esme")))


def observation(who=0, **changes):
    return {"id": who, "uid": "d2-1", "day": 2, "role": "citizen", "faction": "town",
            "team": [], "checks": [], "living": list(NAMES), "names": NAMES,
            "votes": [{"day": 1, "votes": dict(enumerate((1, 0, None, 0, 1, 4, 1, 2)))}],
            "reveals": {}, "trust": {}, "history": [], "intended_vote": 3, "pressure": 0.35,
            "energy": 72, "hunger": 38, "minutes_left": 10, "mode": "interactive", "prompt": None,
            **changes}


def sample(speaker, obs, strategy):
    for seed in range(800):
        public, private = speaker.choose(obs, Random(seed))
        if private["strategy"] == strategy:
            return public, private
    raise AssertionError(f"{strategy} never selected")


class SpeakerTests(unittest.TestCase):
    def test_personal_learning_roundtrips_and_a_rival_cannot_load_it(self):
        p = DebateSpeaker(0)
        view = observation()
        p.choose(view, Random(2))
        before = p.snapshot()
        p.finish(0, learn=False)
        self.assertEqual(before, p.snapshot())
        p.choose(view, Random(2))
        updates = p.finish(1)
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0]["count"], 1)
        self.assertEqual(updates[0]["after"], 1)
        copy = DebateSpeaker(0, json.loads(json.dumps(p.snapshot())))
        self.assertEqual(copy.choose(view, Random(627)), p.choose(view, Random(627)))
        with self.assertRaises(ValueError):
            DebateSpeaker(1, p.snapshot())

    def test_previous_rewards_change_the_next_choice_with_same_private_information(self):
        view = observation()
        rewarded, unrewarded = DebateSpeaker(0), DebateSpeaker(0)
        for _ in range(9):
            rewarded.choose(view, Random(2))
            unrewarded.choose(view, Random(2))
            rewarded.finish(1)
            unrewarded.finish(0)
        comparisons = [(rewarded.choose(view, Random(seed))[1]["strategy"],
                        unrewarded.choose(view, Random(seed))[1]["strategy"]) for seed in range(40)]
        self.assertTrue(any(a != b for a, b in comparisons))

    def test_misrepresented_ballot_challenged_with_exact_witnessed_fact(self):
        speaker, witness = DebateSpeaker(0), DebateSpeaker(1)
        public, intention = sample(speaker, observation(role="mafioso", faction="mafia", team=[0, 4]), "revise_ballot")
        self.assertTrue(intention["lie"])
        self.assertNotEqual(public["claim"]["value"], 1)
        self.assertFalse(set(public) & {"lie", "strategy", "knowledge", "role_comfort"})
        question, why = sample(witness, observation(1, history=[public], uid="d2-2", prompt=public), "fact_check")
        self.assertEqual(question["ref"], public["uid"])
        self.assertEqual(why["falsified_ref"], public["uid"])
        self.assertEqual(question["evidence"]["value"], 1)
        reply, why = sample(speaker, observation(role="mafioso", faction="mafia", team=[0, 4],
                                                history=[public, question], uid="d2-3", prompt=question), "concede")
        self.assertEqual(reply["move"], "retract")
        self.assertEqual(reply["ref"], question["uid"])
        self.assertEqual(why["falsified_ref"], public["uid"])
        self.assertIn("Rowan", reply["text"])

    def test_both_true_and_invented_checks_can_hesitate_or_answer_promptly(self):
        speaker = DebateSpeaker(0)
        liar = observation(role="mafioso", faction="mafia", team=[0, 1])
        detective = observation(role="detective", checks=[(3, "mafia")])
        cues = {}
        for view, strategy in [(liar, "invent_check"), (detective, "disclose")]:
            beats = set()
            for seed in range(350):
                public, private = speaker.choose(view, Random(seed))
                if private["strategy"] != strategy:
                    continue
                beats.add(public["latency"])
                self.assertEqual(private["lie"], strategy == "invent_check")
                if strategy == "disclose":
                    self.assertIsNone(public["claim"]["night"])  # One check across two nights.
                self.assertTrue(0 <= public["specificity"] <= 1)
            cues[strategy] = beats
        self.assertEqual(cues["disclose"] & cues["invent_check"], {0, 1, 2})

    def test_speeches_cannot_answer_and_hidden_roles_cannot_steer_a_speaker(self):
        talk, _ = sample(DebateSpeaker(1), observation(1), "press")
        view = observation(mode="speeches", history=[talk], prompt=talk)
        for seed in range(30):
            actor = DebateSpeaker(0)
            public, private = actor.choose(view, Random(seed))
            self.assertIsNone(public["ref"])
            self.assertNotIn(public["move"], ("question", "challenge", "answer", "dodge"))
            self.assertEqual((public, private), DebateSpeaker(0).choose(
                {**view, "referee_roles": {3: "godfather", 4: "detective"}}, Random(seed)))


if __name__ == "__main__":
    unittest.main()
