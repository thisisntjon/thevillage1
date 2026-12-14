"""Offline zero-dependency verifier and tally CLI for blind-ballot-receipt.v1 JSON receipts.

Validates cryptographic receipt_sha256 parity (matching blind-ballot-widget.js canonicalJson),
strict blind-uncoached eligibility (rejecting revealed-before-vote or skipped submissions),
optional fixture SHA-256 pinning against last-ferry/static-data/manifest.json, duplicate
suppression, and zero-PII enforcement on optional reader notes.

Usage:
    python -B social-deduction-lab/ballot_tally.py path/to/receipts_dir
    python -B social-deduction-lab/ballot_tally.py receipt1.json receipt2.json --pin-manifest
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
DEFAULT_MANIFEST = REPO_ROOT / "last-ferry" / "static-data" / "manifest.json"

RECEIPT_SCHEMA_VERSION = "blind-ballot-receipt.v1"
BALLOT_SCHEMA_VERSION = "blind-ballot.v1"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CLOCK_TIME_RE = re.compile(r"\b(?:[01]\d|2[0-3]):[0-5]\d\b")
PII_PATTERNS = (
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"(?:^|[^\d])(?:\+?\d[\d\s().-]{8,}\d)(?:$|[^\d])"),
    re.compile(r"https?://", re.IGNORECASE),
)

CORE_FIELDS = (
    "schema_version",
    "ballot_schema_version",
    "project_id",
    "ballot_id",
    "fixture_date",
    "fixture_sha256",
    "vote_date",
    "selected_blind_label",
    "unblinded_arm_name",
    "unblinded_choice_sha256",
    "source_labels_hidden_before_vote",
    "ballot_integrity",
    "eligible_for_tally",
    "reader_note",
)


def canonical_json_bytes(obj) -> bytes:
    """Match blind-ballot-widget.js canonicalJson(value) byte-for-byte."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def compute_receipt_sha256(core: dict) -> str:
    return hashlib.sha256(canonical_json_bytes(core)).hexdigest()


def contains_likely_pii(text: str) -> bool:
    cleaned = str(text or "").strip()
    if not cleaned:
        return False
    return any(pat.search(cleaned) for pat in PII_PATTERNS)


def load_pinned_fixture_shas(manifest_path: Path = DEFAULT_MANIFEST) -> set[str]:
    if not manifest_path.is_file():
        return set()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    shas = set()
    for meta in manifest.get("artifacts", {}).values():
        sha = str(meta.get("sha256", ""))
        if SHA256_RE.match(sha):
            shas.add(sha)
    return shas


def verify_receipt(data: dict, pinned_fixture_shas: set[str] | None = None) -> tuple[bool, str]:
    """Validate one parsed blind-ballot-receipt.v1 JSON object.

    Returns (is_valid, reason). When valid, reason is "ok".
    """
    if not isinstance(data, dict):
        return False, "not_a_json_object"
    for field in (*CORE_FIELDS, "receipt_sha256"):
        if field not in data:
            return False, f"missing_field:{field}"
    if data["schema_version"] != RECEIPT_SCHEMA_VERSION:
        return False, "invalid_schema_version"
    if data["ballot_schema_version"] != BALLOT_SCHEMA_VERSION:
        return False, "invalid_ballot_schema_version"
    if not isinstance(data["project_id"], str) or not data["project_id"]:
        return False, "missing_project_id"
    if not isinstance(data["ballot_id"], str) or not data["ballot_id"]:
        return False, "missing_ballot_id"
    if not DATE_ONLY_RE.match(str(data["fixture_date"])):
        return False, "invalid_fixture_date"
    if not DATE_ONLY_RE.match(str(data["vote_date"])):
        return False, "invalid_vote_date"
    if not SHA256_RE.match(str(data["fixture_sha256"])):
        return False, "invalid_fixture_sha256"
    if not SHA256_RE.match(str(data["receipt_sha256"])):
        return False, "invalid_receipt_sha256"
    if data["unblinded_choice_sha256"] and not SHA256_RE.match(str(data["unblinded_choice_sha256"])):
        return False, "invalid_unblinded_choice_sha256"
    if not isinstance(data["selected_blind_label"], str) or not data["selected_blind_label"]:
        return False, "empty_selection"
    if not isinstance(data["reader_note"], str) or len(data["reader_note"]) > 240:
        return False, "invalid_reader_note"
    if CLOCK_TIME_RE.search(data["reader_note"]):
        return False, "clock_time_in_note"
    if contains_likely_pii(data["reader_note"]):
        return False, "pii_in_note"
    if data["source_labels_hidden_before_vote"] is not True or data["ballot_integrity"] != "blind_uncoached":
        return False, "revealed_before_vote"
    if data["eligible_for_tally"] is not True:
        return False, "ineligible_ballot"

    core = {field: data[field] for field in CORE_FIELDS}
    expected_sha = compute_receipt_sha256(core)
    if data["receipt_sha256"] != expected_sha:
        return False, "receipt_sha256_mismatch"

    if pinned_fixture_shas is not None and data["fixture_sha256"] not in pinned_fixture_shas:
        return False, "unpinned_fixture_sha256"

    return True, "ok"


def tally_receipt_paths(paths: list[Path], pinned_fixture_shas: set[str] | None = None) -> dict:
    """Verify and deterministically tally a list of receipt JSON files or directories."""
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(sorted(p.rglob("*.json")))
        elif p.is_file():
            files.append(p)

    seen_hashes: set[str] = set()
    accepted = []
    rejected = []
    by_ballot: dict[str, dict[str, Counter]] = {}

    for f in sorted(files):
        label = f.name
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            rejected.append({"file": label, "reason": "invalid_json"})
            continue

        ok, reason = verify_receipt(raw, pinned_fixture_shas=pinned_fixture_shas)
        if not ok:
            rejected.append({"file": label, "reason": reason})
            continue

        rsha = raw["receipt_sha256"]
        if rsha in seen_hashes:
            rejected.append({"file": label, "reason": "duplicate_receipt", "receipt_sha256": rsha})
            continue

        seen_hashes.add(rsha)
        accepted.append({
            "file": label,
            "project_id": raw["project_id"],
            "ballot_id": raw["ballot_id"],
            "vote_date": raw["vote_date"],
            "selected_blind_label": raw["selected_blind_label"],
            "unblinded_arm_name": raw["unblinded_arm_name"],
            "receipt_sha256": rsha,
        })
        bucket = by_ballot.setdefault(raw["ballot_id"], {"by_arm": Counter(), "by_blind_label": Counter()})
        bucket["by_arm"][raw["unblinded_arm_name"]] += 1
        bucket["by_blind_label"][raw["selected_blind_label"]] += 1

    return {
        "schema_version": "blind-ballot-tally.v1",
        "files_scanned": len(files),
        "accepted_count": len(accepted),
        "rejected_count": len(rejected),
        "ballots": {
            bid: {
                "total": sum(counts["by_arm"].values()),
                "by_arm": dict(sorted(counts["by_arm"].items())),
                "by_blind_label": dict(sorted(counts["by_blind_label"].items())),
            }
            for bid, counts in sorted(by_ballot.items())
        },
        "accepted": accepted,
        "rejected": rejected,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, help="Receipt JSON file(s) or directory(ies).")
    parser.add_argument(
        "--pin-manifest",
        action="store_true",
        help="Require fixture_sha256 to match last-ferry/static-data/manifest.json.",
    )
    args = parser.parse_args(argv)
    pinned = load_pinned_fixture_shas() if args.pin_manifest else None
    report = tally_receipt_paths(args.paths, pinned_fixture_shas=pinned)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["rejected_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
