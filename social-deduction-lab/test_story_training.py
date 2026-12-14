from math import nextafter
from random import Random
import unittest

import story_training as study


class PerformerTests(unittest.TestCase):
    def test_credit_follows_this_actors_own_sampled_move_and_feedback(self):
        options = [{"move": move, "context": {"owner": True}, "score": 0.}
                   for move in ("press", "disclose")]
        actors = study._actors()
        rng = Random(99)
        for _ in range(80):
            for seat in (0, 1, 2):
                take = study.Take(actors[seat], rng)
                pick = take.choose(seat, options, rng)
                take.finish(float(pick == seat) if seat < 2 else 1.)
        for seat in (0, 1):
            take = study.Take(actors[seat])
            self.assertEqual(take.choose(seat, options, rng), seat)
        self.assertTrue(any(w != 0 for w in actors[0].weights.values()))
        self.assertTrue(all(w == 0 for w in actors[2].weights.values()))
        self.assertEqual(actors[3].snapshot(), study.Performer(3).snapshot())
        with self.assertRaises(ValueError):
            study.Take(actors[0]).choose(1, options, rng)

    def test_originals_match_zero_weights_and_heldout_evaluation_is_frozen(self):
        cast = study._cast_at(0)
        self.assertEqual(study._frozen(study.HELD_OUT, 27, cast), study.run_story(study.HELD_OUT, 27))
        trained = study._cast_at(study.DEFAULT_STAGE)
        snap = study._snapshot(trained)
        for seed in (27, 811):
            a = study._frozen(study.HELD_OUT, seed, trained)
            self.assertEqual(a, study._frozen(study.HELD_OUT, seed, trained))
        self.assertEqual(study._snapshot(trained), snap)
        self.assertEqual(len({study.digest(worker["weights"]) for worker in snap}), 4)

    def test_rehearsals_resume_at_the_exact_same_policy(self):
        mid = study.rehearse(0, 12)
        self.assertEqual(mid["cast_digest"], study.digest(study._snapshot(study._cast_at(12))))
        split = study.rehearse(12, 12)
        whole = study.rehearse(0, 24)
        self.assertEqual(split["story"], whole["story"])
        self.assertEqual(split["cast_digest"], whole["cast_digest"])
        self.assertEqual(whole["cast_digest"], study.digest(study._snapshot(study._cast_at(24))))
        crossing = study.rehearse(23, 2)
        resumed = study.rehearse(24, 1)
        self.assertEqual(crossing["story"], resumed["story"])
        self.assertEqual(crossing["cast_digest"], resumed["cast_digest"])
        for start, count in ((-1, 1), (480, 1), (0, 25), (0, 0), (True, 3)):
            with self.assertRaises(ValueError):
                study.rehearse(start, count)

    def test_milestone_restores_roundoff_and_rejects_policy_drift(self):
        cast = study._cast_at(24)
        saved = study._snapshot(cast)
        move, original = next(iter(cast[0].weights.items()))
        cast[0].weights[move] = nextafter(original, 1.0 if original < 1.0 else 0.0)
        restored = study._restore_replayed_milestone(cast, saved)
        self.assertEqual(study._snapshot(restored), saved)
        cast[0].weights[move] = original + 1e-9
        with self.assertRaisesRegex(ValueError, "weight differs"):
            study._restore_replayed_milestone(cast, saved)
        cast[0].weights[move] = original
        cast[0].choices += 1
        with self.assertRaisesRegex(ValueError, "state differs"):
            study._restore_replayed_milestone(cast, saved)

    def test_first_take_and_published_scores_are_reproducible(self):
        report = study.load_story_study()
        self.assertNotIn(report["heldout_id"], report["training_ids"])
        self.assertEqual(report["primary_seed"], 27)
        self.assertEqual([case["seed"] for case in report["cases"]], list(study.TEST_SEEDS))
        self.assertEqual(sum(report["paired"].values()), report["test_count"])
        for case in (report["cases"][0], report["cases"][-1]):
            match = study.heldout_comparison(case["seed"])
            for arm in ("untrained", "trained"):
                self.assertEqual(study.story_score(match[arm]), case[arm]["score"])
                self.assertEqual(match[arm]["metrics"], case[arm]["metrics"])
                self.assertEqual(match[arm]["ending"]["key"], case[arm]["ending"])
        for worker in report["cast"]:
            self.assertEqual(worker["rehearsals"], study.DEFAULT_STAGE)
            self.assertGreater(worker["choices"], 0)
