"""Regression tests for Wave 2 Pillar 3 static fixtures, blind-ballot.v1 contract, and ROUTES.md gates."""

import json
import unittest

from audit_static_web import run_audit
from export_static_site_bundle import SCHEMA_VERSION, STATIC_DIR, build_silver_map_blind_ballot


class StaticWebBundleTests(unittest.TestCase):
    def test_static_web_csp_routes_privacy_and_bundle_audit_passes(self):
        report = run_audit()
        self.assertTrue(report["ok"], msg="\n".join(report["errors"]))
        self.assertEqual(report["csp"]["inline_scripts"], 0)
        self.assertEqual(report["csp"]["inline_styles"], 0)
        self.assertEqual(report["csp"]["inline_attrs"], 0)
        self.assertEqual(report["csp"]["style_mutations"], 0)
        self.assertEqual(report["csp"]["loopback_refs_in_static"], 0)
        self.assertEqual(report["csp"]["external_urls"], 0)
        self.assertEqual(report["routes_style_gates"]["uppercase_css_rules"], 0)
        self.assertEqual(report["routes_style_gates"]["anchor_arrows"], 0)
        self.assertEqual(report["routes_style_gates"]["em_dashes"], 0)
        self.assertEqual(report["privacy"]["tracked_book_projects_files"], 0)
        self.assertEqual(report["privacy"]["tracked_local_paths"], 0)
        self.assertTrue(report["license_and_art"]["root_mit_license"])
        self.assertEqual(report["license_and_art"]["legacy_webp_count"], 0)
        self.assertEqual(report["fixtures_verified"], 21)

    def test_blind_ballot_fixtures_conform_strictly_to_blind_ballot_v1(self):
        silver = json.loads((STATIC_DIR / "silver-map-blind-ballot.json").read_text(encoding="utf-8"))
        self.assertEqual(silver["schema_version"], SCHEMA_VERSION)
        self.assertEqual(silver["project_id"], "lanternhold")
        self.assertEqual(silver["ballot_id"], "silver-map-readthrough-w17")
        self.assertEqual([c["blind_label"] for c in silver["choices"]], ["Option A", "Option B", "Option C", "Option D"])
        case_ids = {c["reveal"]["metrics"]["case_id"] for c in silver["choices"]}
        self.assertEqual(case_ids, {"before", "witnessed", "discarded", "archived"})
        factual = {c["reveal"]["metrics"]["case_id"] for c in silver["choices"] if c["reveal"]["metrics"]["factual_credit"]}
        self.assertEqual(factual, {"witnessed"})
        # Deterministic choice order across repeated builds.
        self.assertEqual(silver, build_silver_map_blind_ballot(17))

        pair = json.loads((STATIC_DIR / "fresh-vs-rehearsed-blind-ballot.json").read_text(encoding="utf-8"))
        self.assertEqual(pair["schema_version"], SCHEMA_VERSION)
        self.assertEqual(pair["project_id"], "lanternhold")
        self.assertEqual([c["blind_label"] for c in pair["choices"]], ["Option A", "Option B"])
        arm_keys = {c["reveal"]["metrics"]["arm_key"] for c in pair["choices"]}
        self.assertEqual(arm_keys, {"fresh_0_rehearsals", "rehearsed_1000"})

    def test_study_summary_preserves_negative_and_positive_findings(self):
        summary = json.loads((STATIC_DIR / "study_summary.json").read_text(encoding="utf-8"))
        neg = summary["negative_findings"]
        pos = summary["positive_ablations"]
        self.assertEqual(summary["project_id"], "lanternhold")
        self.assertEqual(neg["unique_line_ceiling"]["unique_spoken_lines"], 101)
        self.assertEqual(neg["false_credit_motive_reply"]["irrelevant_motive_reply_count"], 215)
        self.assertEqual(neg["leaf_v1_null_result"]["matched_pairs"], 64)
        self.assertEqual(neg["leaf_v1_null_result"]["total_dialogue_answer_or_ending_changes"], 0)
        self.assertEqual(neg["held_out_ferry_collapse"]["rehearsed_endings"], {"keep": 32})
        self.assertEqual(pos["night_ledger_memory_ablation"]["actor_memory_ablation_changes"], 134)
        self.assertEqual(pos["night_ledger_memory_ablation"]["peer_memory_ablation_changes"], 0)
        self.assertEqual(pos["borrowed_lore_causal_impact"]["endings_flipped_by_removing_one_borrowed_fact"], 252)

    def test_book_studio_public_sample_demonstrates_epistemic_isolation(self):
        sample = json.loads((STATIC_DIR / "book-studio-sample.json").read_text(encoding="utf-8"))
        self.assertEqual(sample["title"], "The Room on Track Two")
        by_id = {b["branch_id"]: b for b in sample["branches"]}
        self.assertEqual(by_id["silent_print_branch"]["reel_after_scene1"], "silent")
        self.assertEqual(by_id["sound_print_branch"]["reel_after_scene1"], "sound")
        self.assertTrue(by_id["sound_print_branch"]["kit_knows_three_taps"])
        self.assertFalse(by_id["sound_print_branch"]["jo_knows_three_taps"])

    def test_lanternhold_rehearsal_curve_fixture_records_nine_milestones(self):
        curve = json.loads((STATIC_DIR / "lanternhold-curve.json").read_text(encoding="utf-8"))
        self.assertEqual(curve["unique_lines_total"], 101)
        self.assertEqual(curve["unique_lines_by_200"], 97)
        self.assertEqual(len(curve["milestones"]), 9)
        self.assertEqual(curve["milestones"][0]["rehearsals"], 0)
        self.assertEqual(curve["milestones"][-1]["rehearsals"], 1000)
        self.assertEqual(curve["milestones"][-1]["mean_score"], 4.0)

    def test_ssr_verify_datapackage_and_sha256sums_cover_all_fixtures(self):
        dp = json.loads((STATIC_DIR / "datapackage.json").read_text(encoding="utf-8"))
        self.assertEqual(dp["name"], "lanternhold-static-bundle")
        self.assertEqual(len(dp["resources"]), 19)
        sums = [line for line in (STATIC_DIR / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(sums), 20)


if __name__ == "__main__":
    unittest.main()
