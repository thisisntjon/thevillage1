"""Unit and cross-language JS<->Python SHA-256 tests for ballot_tally.py."""

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import ballot_tally

REPO_ROOT = Path(__file__).resolve().parent.parent
LAST_FERRY = REPO_ROOT / "last-ferry"
STATIC_DIR = LAST_FERRY / "static-data"


def _make_valid_receipt(fixture_path: Path, selected_label="Option B", note="Cited Theo directly"):
    ballot = json.loads(fixture_path.read_text(encoding="utf-8"))
    fixture_sha = hashlib.sha256(fixture_path.read_bytes()).hexdigest()
    chosen = next(c for c in ballot["choices"] if c["blind_label"] == selected_label)
    core = {
        "schema_version": ballot_tally.RECEIPT_SCHEMA_VERSION,
        "ballot_schema_version": ballot["schema_version"],
        "project_id": ballot["project_id"],
        "ballot_id": ballot["ballot_id"],
        "fixture_date": ballot["date"],
        "fixture_sha256": fixture_sha,
        "vote_date": "2026-12-12",
        "selected_blind_label": selected_label,
        "unblinded_arm_name": chosen["reveal"]["arm_name"],
        "unblinded_choice_sha256": chosen["reveal"]["sha256"],
        "source_labels_hidden_before_vote": True,
        "ballot_integrity": "blind_uncoached",
        "eligible_for_tally": True,
        "reader_note": note,
    }
    return {**core, "receipt_sha256": ballot_tally.compute_receipt_sha256(core)}


class BallotTallyTests(unittest.TestCase):
    def test_valid_receipt_passes_with_pinned_manifest_and_rejects_tamper_duplicates_unblinded_and_pii(self):
        fixture = STATIC_DIR / "silver-map-blind-ballot.json"
        pinned = ballot_tally.load_pinned_fixture_shas()
        valid = _make_valid_receipt(fixture)

        ok, reason = ballot_tally.verify_receipt(valid, pinned_fixture_shas=pinned)
        self.assertTrue(ok, msg=reason)

        # Tampered choice fails cryptographic hash check.
        tampered = dict(valid, selected_blind_label="Option A")
        self.assertEqual(ballot_tally.verify_receipt(tampered, pinned), (False, "receipt_sha256_mismatch"))

        # Revealed-before-vote receipt is rejected even if re-signed.
        unblinded_core = {k: valid[k] for k in ballot_tally.CORE_FIELDS}
        unblinded_core["source_labels_hidden_before_vote"] = False
        unblinded_core["ballot_integrity"] = "revealed_before_vote"
        unblinded_core["eligible_for_tally"] = False
        unblinded = {**unblinded_core, "receipt_sha256": ballot_tally.compute_receipt_sha256(unblinded_core)}
        self.assertEqual(ballot_tally.verify_receipt(unblinded, pinned), (False, "revealed_before_vote"))

        # PII in note is rejected even if re-signed.
        pii_core = {k: valid[k] for k in ballot_tally.CORE_FIELDS}
        pii_core["reader_note"] = "Reach me at alice@example.com about this line"
        pii_rec = {**pii_core, "receipt_sha256": ballot_tally.compute_receipt_sha256(pii_core)}
        self.assertEqual(ballot_tally.verify_receipt(pii_rec, pinned), (False, "pii_in_note"))

        # Directory tally deduplicates exact duplicate receipts and reports clean counts.
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            (tdir / "01-valid.json").write_text(json.dumps(valid), encoding="utf-8")
            (tdir / "02-dup.json").write_text(json.dumps(valid), encoding="utf-8")
            (tdir / "03-tampered.json").write_text(json.dumps(tampered), encoding="utf-8")
            (tdir / "04-pii.json").write_text(json.dumps(pii_rec), encoding="utf-8")
            report = ballot_tally.tally_receipt_paths([tdir], pinned_fixture_shas=pinned)
        self.assertEqual(report["files_scanned"], 4)
        self.assertEqual(report["accepted_count"], 1)
        self.assertEqual(report["rejected_count"], 3)
        reasons = {r["file"]: r["reason"] for r in report["rejected"]}
        self.assertEqual(reasons["02-dup.json"], "duplicate_receipt")
        self.assertEqual(reasons["03-tampered.json"], "receipt_sha256_mismatch")
        self.assertEqual(reasons["04-pii.json"], "pii_in_note")

    def test_cross_language_js_widget_receipt_verifies_byte_exact_in_python(self):
        """Generate a receipt using the actual browser ESM blind-ballot-widget.js via Node 22 and verify in Python."""
        fixture = STATIC_DIR / "silver-map-blind-ballot.json"
        widget_uri = (LAST_FERRY / "blind-ballot-widget.js").resolve().as_uri()
        script = (
            f"import fs from 'node:fs';"
            f"import {{ sha256Hex, buildBallotReceipt }} from {json.dumps(widget_uri)};"
            f"const raw = new Uint8Array(fs.readFileSync({json.dumps(str(fixture))}));"
            f"const data = JSON.parse(new TextDecoder().decode(raw));"
            f"const {{ hex }} = await sha256Hex(raw);"
            f"const {{ receipt }} = await buildBallotReceipt({{"
            f"  ballotData: data, fixtureSha256: hex, selectedLabel: 'Option B',"
            f"  readerNote: 'Inez cited Theo\u2019s reading directly', sourceLabelsHiddenBeforeVote: true, voteDate: '2026-12-12'"
            f"}});"
            f"process.stdout.write(JSON.stringify(receipt));"
        )
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", script],
            capture_output=True, text=True, encoding="utf-8", check=True,
        )
        receipt = json.loads(proc.stdout)
        pinned = ballot_tally.load_pinned_fixture_shas()
        ok, reason = ballot_tally.verify_receipt(receipt, pinned_fixture_shas=pinned)
        self.assertTrue(ok, msg=f"Cross-language JS->Python receipt failed: {reason}")
        self.assertEqual(receipt["ballot_integrity"], "blind_uncoached")
        self.assertTrue(receipt["eligible_for_tally"])


if __name__ == "__main__":
    unittest.main()
