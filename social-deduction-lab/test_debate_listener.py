import json
import unittest

from debate_listener import DebateListener


def view(**changes):
    return {"id": 0, "day": 2, "role": "citizen", "faction": "town", "team": [],
            "checks": [], "living": [0, 1, 2, 3], "votes": [], "reveals": {}, "trust": {},
            "names": {0: "Mira", 1: "Rowan", 2: "Inez", 3: "Theo"}, "history": [], **changes}


def line(uid, who, move, subject, stance, *, ref=None, claim=None, **more):
    return {"uid": uid, "day": 2, "actor": who, "to": 0, "subject": subject, "move": move,
            "text": "A public remark", "ref": ref, "claim": claim, "stance": stance,
            "latency": 1, "specificity": .72, **more}


def report(subject, value="mafia"):
    return {"kind": "check", "subject": subject, "value": value, "night": 1}


class DebateListenerTests(unittest.TestCase):
    def test_a_specific_exchange_turns_ballot_and_can_be_replayed_without_it(self):
        obs = view()
        profile = DebateListener(0)
        saved = json.loads(json.dumps(profile.snapshot()))
        belief = profile.start_round(obs, 2)
        claim = line("a", 1, "accuse", 3, 1, claim=report(3))
        question = line("b", 3, "question", 1, 0, ref="a")
        retract = line("c", 1, "retract", 1, 1, ref="b")
        choice = belief.hear(claim)
        self.assertEqual((choice["before"], choice["after"]), (2, 3))
        self.assertTrue(choice["believed"])
        self.assertFalse(belief.hear(question)["changed"])
        receipt = belief.hear(retract)
        self.assertEqual((receipt["before"], receipt["after"]), (3, 1))
        self.assertAlmostEqual(choice["deltas"][3], -receipt["deltas"][3])
        self.assertEqual(DebateListener(0, saved).start_round(obs, 2).intent, 2)

    def test_the_detective_and_target_can_dispute_the_same_counterfeit_check(self):
        claim = line("a", 1, "accuse", 3, 1, claim=report(3))
        for obs in (view(role="detective"), view(id=3)):
            listener = DebateListener(obs["id"]).start_round(obs, 2)
            receipt = listener.hear(claim)
            self.assertEqual(receipt["after"], 1)
            self.assertFalse(receipt["believed"])
        listener = DebateListener(0).start_round(view(faction="mafia", role="mafioso", team=[0, 2]), 1)
        self.assertFalse(listener.hear(claim)["believed"])

    def test_a_challenge_needs_a_witnessed_claim_and_verifiable_evidence(self):
        votes = [{"day": 1, "votes": {1: 2}}]
        original = line("a", 1, "accuse", 3, 1, claim={"kind": "vote", "subject": 1, "value": 3, "day": 1})
        valid = line("b", 3, "challenge", 1, 1, ref="a",
                     evidence={"kind": "vote", "subject": 1, "value": 2, "day": 1})
        listener = DebateListener(0).start_round(view(votes=votes), None)
        self.assertFalse(listener.hear(valid)["verified_contradiction"])
        self.assertFalse(listener.hear(original)["believed"])
        self.assertTrue(listener.hear(dict(valid, uid="c"))["verified_contradiction"])
        wrong = dict(valid, uid="d", evidence={**valid["evidence"], "value": None})
        self.assertFalse(listener.hear(wrong)["verified_contradiction"])
        self.assertFalse(listener.hear(dict(valid, uid="e", actor=0))["changed"])

    def test_labels_arrive_only_with_witnessed_facts_and_never_cross_matches(self):
        profile = DebateListener(0)
        belief = profile.start_round(view(), None)
        claim = line("d2-1", 1, "promise", 3, 1,
                     claim={"kind": "promise", "subject": 1, "value": 3, "day": 2})
        belief.hear(claim)
        self.assertEqual(profile.verify([], {}), [])
        rows = profile.verify([{"day": 2, "votes": {"1": 3}}], {})
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["known_at_speech"], rows[0]["label"]), (False, 1))
        self.assertEqual(profile.verify([{"day": 2, "votes": {"1": 3}}], {}), [])
        belief.hear(line("d2-2", 3, "accuse", 1, 1, claim=report(1)))
        self.assertEqual(profile.verify([], {1: "mafioso"}), [])
        profile.new_match()
        self.assertEqual(profile.verify([], {3: "citizen"}), [])
        self.assertEqual(profile.snapshot()["peers"]["1"]["kinds"]["promise"]["n"], 1)

    def test_cues_can_gain_or_lose_credibility_for_one_familiar_neighbor(self):
        observer = DebateListener(0)
        for n in range(32):
            observer.new_match()
            careful = n % 2 == 0
            belief = observer.start_round(view(), None)
            belief.hear(line("a", 1, "accuse", 2, 1, claim=report(2),
                             latency=2 if careful else 0, specificity=.12 if careful else .91))
            # In this fixture the hesitant speaker was actually the Detective.
            observer.verify([], {1: "detective" if careful else "citizen"})
        saved = json.loads(json.dumps(observer.snapshot()))
        def prediction(who, delay, specificity, enabled):
            listener = DebateListener(0, saved).start_round(view(), None, use_tells=enabled)
            return listener.hear(line("a", who, "accuse", 2, 1, claim=report(2),
                                      latency=delay, specificity=specificity))
        careful = prediction(1, 2, .12, True)
        prompt = prediction(1, 0, .91, True)
        self.assertGreater(careful["p_tells"], careful["p_plain"])
        self.assertLess(prompt["p_tells"], prompt["p_plain"])
        no_tell = prediction(1, 2, .12, False)
        self.assertEqual(careful["p_plain"], no_tell["p_plain"])
        self.assertGreater(careful["deltas"][2], no_tell["deltas"][2])
        stranger = prediction(3, 2, .12, True)
        self.assertEqual(stranger["p_plain"], stranger["p_tells"])

    def test_vote_record_baseline_ignores_private_trust_and_past_learning(self):
        profiles = [DebateListener(0), DebateListener(0)]
        claim = line("a", 1, "accuse", 2, 1, claim=report(2))
        for n in range(7):
            profiles[1].new_match()
            profiles[1].start_round(view(), None).hear(claim)
            profiles[1].verify([], {1: "detective"})
        public_votes = [{"day": 1, "votes": {1: 3}}]
        preds = []
        for i, profile in enumerate(profiles):
            profile.new_match()
            obs = view(votes=public_votes, reveals={3: "mafioso"}, trust={1: -.6 + i})
            pred = profile.start_round(obs, None).hear(claim)
            [label] = profile.verify(public_votes, {1: "detective", 3: "mafioso"})
            self.assertEqual(label["p_voting"], pred["p_voting"])
            preds.append(pred)
        self.assertEqual(preds[0]["p_voting"], preds[1]["p_voting"])
        self.assertGreater(preds[1]["p_plain"], preds[0]["p_plain"])
        without_votes = DebateListener(0).start_round(view(), None).hear(claim)
        self.assertGreater(preds[0]["p_voting"], without_votes["p_voting"])

    def test_receipt_cites_preclaim_experience_and_discounts_repetition(self):
        observer = DebateListener(0)
        for role in ("citizen", "detective", "detective"):
            observer.new_match()
            prior = observer.start_round(view(), None)
            prior.hear(line("a", 1, "accuse", 2, 1, claim=report(2)))
            observer.verify([], {1: role})
        observer.new_match()
        votes = [{"day": 1, "votes": {1: 3}}]
        belief = observer.start_round(view(votes=votes, reveals={3: "mafioso"}, trust={1: .2}), None)
        event = line("first", 1, "accuse", 2, 1, claim=report(2))
        first, repeat = belief.hear(event), belief.hear(dict(event, uid="again"))
        a = first["assessment"]
        self.assertEqual((a["verified_hits"], a["verified_count"], a["trust"]), (2, 3, .2))
        self.assertGreater(a["voting_log_odds_shift"], 0.)
        self.assertEqual([a[k] for k in ("p_voting", "p_plain", "p_tells")],
                         [first[k] for k in ("p_voting", "p_plain", "p_tells")])
        self.assertIn("held the Detective role in 2 of the 3", first["reason"])
        self.assertIn(f"{a['used_probability']:.0%}", first["reason"])
        self.assertEqual(repeat["assessment"]["previous_endorsements"], 1)
        self.assertIn("50% of the usual weight", repeat["reason"])


if __name__ == "__main__":
    unittest.main()
