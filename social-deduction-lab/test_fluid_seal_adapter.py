"""Tests for fluid_seal_adapter.py (fluid-trace/v1 schema and 3-legged knockout verification)."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

import fluid_seal_adapter as fsa

SCRIPT = Path(__file__).with_name("fluid_seal_adapter.py")


class FluidSealAdapterTests(unittest.TestCase):
    def test_emit_trace_conforms_to_fluid_trace_v1_and_passes_all_three_cards(self):
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--emit-trace"],
            capture_output=True, text=True, encoding="utf-8", check=True,
        )
        trace = json.loads(proc.stdout)
        self.assertEqual(trace["schema"], "fluid-trace/v1")
        self.assertEqual(trace["target"], "lanternhold-book-studio")
        self.assertGreater(trace["ticks_executed"], 100)
        self.assertEqual(len(trace["save_resume_checks"]), 3)
        for cid in fsa.CARDS:
            res = fsa.ORACLES[cid](trace)
            self.assertTrue(res.passed, msg=f"{cid} failed: {res}")

    def test_verify_passes_baseline_and_kills_all_three_knockout_mutants(self):
        receipt = fsa.run_self_verification()
        self.assertEqual(receipt["schema"], "fluid-receipt/v1")
        self.assertEqual(receipt["verdict"], "PASS")
        self.assertEqual(receipt["knockouts_killed"], "3/3")
        for ko in receipt["knockouts"]:
            self.assertTrue(ko["killed"], msg=f"Mutant survived: {ko}")


if __name__ == "__main__":
    unittest.main()
