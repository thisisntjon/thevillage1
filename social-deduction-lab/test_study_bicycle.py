import unittest

from study_bicycle import study


class BicycleStudyTests(unittest.TestCase):
    def test_paired_counts_reconcile_with_both_lending_rates(self):
        sample = study(8)
        self.assertEqual(study(8), sample)
        pairs = sample["paired_choices"]
        self.assertEqual(sum(pairs.values()), sample["generated_villages"])
        for arm in ("witnessed", "reported"):
            branch = sample["branches"][arm]
            self.assertEqual(branch["lent_again"], pairs["both_lend"] + pairs[f"lend_only_if_{arm}"])
            self.assertLessEqual(branch["accepted_but_kept"], branch["accepted_explanation"])
            self.assertLessEqual(branch["accepted_but_kept"], branch["lenders"] - branch["lent_again"])
        self.assertEqual(sample["hidden_cause_control"], {
            "tested": 8, "differing_events": 0, "differing_assessments": 0, "differing_decisions": 0,
        })
        self.assertEqual(sample["different_incident_or_request"], 0)
        self.assertEqual(sample["visible_clear_bridge_control"]["different_credibility"], 8)
