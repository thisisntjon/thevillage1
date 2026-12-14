import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dilemma_policy import DilemmaPolicy
from study_dilemma import experiment_inputs
import train_dilemma as study


class DilemmaTrainingStudyTests(unittest.TestCase):
    def test_split_excludes_all_training_matrices_and_constituent_profiles(self):
        _, presets = experiment_inputs()
        rows = study.heldout_cases(presets)
        self.assertEqual(rows, study.heldout_cases(presets))
        matrices = {study.matrix_key(row["profiles"]) for row in rows}
        training = {study.matrix_key(row["profiles"]) for row in presets}
        self.assertEqual(len(matrices), 100)
        self.assertFalse(training & matrices)
        self.assertFalse({p for matrix in training for p in matrix} & {p for matrix in matrices for p in matrix})
        for family in study.FAMILIES:
            self.assertEqual(sum(row["family"] == family for row in rows), 25)
        for row in rows:
            self.assertTrue(all(56 <= p["humor"] <= 68 for p in row["profiles"].values()))

    def test_feedback_counts_and_frozen_counterfactuals_reconstruct(self):
        workers, presets = experiment_inputs()
        small = presets[:5]
        policies, info = study.train(workers, small, 5)
        self.assertEqual(info["played_pair_games"], 150)
        self.assertEqual(info["learning_pair_games"], 90)
        self.assertEqual(info["joint_learning_pair_games"], 30)
        for i, receipt in enumerate(info["per_villager"]):
            self.assertEqual(receipt["episodes"], policies[i].episodes)
        cloned = {i: DilemmaPolicy.from_snapshot(p.snapshot()) for i, p in policies.items()}
        cases = study.heldout_cases(presets, 1)
        frozen = study.digest(study.model_snapshot(cloned))
        rows, summary = study.evaluate(workers, cases, cloned)
        self.assertEqual(frozen, study.digest(study.model_snapshot(cloned)))
        for row in rows:
            for i, value in enumerate(row["individual_coins"]):
                actual = study.play_case(workers, row, {i: cloned[i]})
                self.assertEqual(value, study.compact_outcome(actual)["by_worker"][i]["coins"])
        group = summary["group"]
        self.assertEqual(group["trained"]["pair_rounds"], 96)
        self.assertEqual(group["trained"]["coins"] - group["untrained"]["coins"],
                         group["delta_coins_per_game"] * group["trained"]["games"])

    def test_mismatched_report_and_policy_are_rejected(self):
        with TemporaryDirectory() as directory:
            report, policy = (Path(directory) / name for name in ("report", "checkpoint"))
            checkpoint = {"policies": []}
            report.write_text(json.dumps({"checkpoint_digest": study.digest(checkpoint)}))
            policy.write_text(json.dumps(checkpoint))
            with patch.object(study, "REPORT", report), patch.object(study, "CHECKPOINT", policy):
                self.assertEqual(study.read_bundle()[1], checkpoint)
                policy.write_text(json.dumps({"policies": [1]}))
                with self.assertRaisesRegex(ValueError, "different training runs"):
                    study.read_study()
