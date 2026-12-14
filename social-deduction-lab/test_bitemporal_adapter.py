"""Unit tests for bitemporal_adapter.py (ssr-core-v1 SQLite WAL + FTS5 over book_snitch)."""

from copy import deepcopy
from pathlib import Path
import sqlite3
import unittest

import bitemporal_adapter as ba
from book_sim import initial_state, perform_scene
from book_studio import read_json

EXAMPLE = Path(__file__).parent / "examples" / "book-studio" / "book.json"


def _run_branch(book, opening_seed):
    s1 = perform_scene(book, initial_state(book), 0, opening_seed)
    s2 = perform_scene(book, s1["state"], 1, 0)
    return [s1, s2]


class BitemporalAdapterTests(unittest.TestCase):
    def test_sound_branch_preserves_kit_witness_and_isolates_absent_jo(self):
        book = read_json(EXAMPLE)
        sound_takes = _run_branch(book, opening_seed=4)
        conn = sqlite3.connect(":memory:")
        summary = ba.ingest_book_branch(
            conn,
            book,
            sound_takes,
            branch_id="sound_print_branch",
            source_uri="social-deduction-lab/examples/book-studio/book.json",
            valid_at="2026-12-12",
            created_at="2026-12-12",
        )
        self.assertEqual(summary["schema_version"], "ssr-core-v1")
        self.assertEqual(summary["snitch_status"], "clear")
        self.assertEqual(summary["records_inserted"], 2)  # bess init + kit witnessed disclosure

        bess_rows = ba.query_active_knowledge(conn, "bess", "three-taps")
        kit_rows = ba.query_active_knowledge(conn, "kit", "three-taps")
        jo_rows = ba.query_active_knowledge(conn, "jo", "three-taps")
        self.assertEqual(len(bess_rows), 1)
        self.assertEqual(len(kit_rows), 1)
        self.assertEqual(len(jo_rows), 0)
        self.assertEqual(kit_rows[0]["claim_truth"], "not_assessed")
        self.assertEqual(kit_rows[0]["epistemic_state"], "OBSERVED")

        # Active FTS5 finds thimble disclosure only for witnessed actors, never Jo.
        fts_hits = conn.execute(
            "SELECT record_id, scope FROM records_fts WHERE records_fts MATCH 'thimble'"
        ).fetchall()
        self.assertEqual(len(fts_hits), 2)
        self.assertFalse(any("actor:jo" in r["scope"] for r in fts_hits))

    def test_superseding_branch_evicts_superseded_rows_from_active_view_and_fts(self):
        book = read_json(EXAMPLE)
        sound_takes = _run_branch(book, opening_seed=4)
        # Authored branch where Bess pockets the thimble without sharing three-taps (valid clear branch).
        withheld_book = deepcopy(book)
        tell_action = next(a for a in withheld_book["scenes"][0]["actions"] if a["id"] == "tell-kit")
        tell_action.update(text="Bess pockets the brass thimble without mentioning Nell.", share=[])
        withheld_takes = _run_branch(withheld_book, opening_seed=0)
        conn = sqlite3.connect(":memory:")
        ba.ingest_book_branch(
            conn, book, sound_takes,
            branch_id="sound_print_branch",
            source_uri="social-deduction-lab/examples/book-studio/book.json",
            valid_at="2026-12-11", created_at="2026-12-11",
        )
        summary2 = ba.ingest_book_branch(
            conn, withheld_book, withheld_takes,
            branch_id="withheld_thimble_branch",
            source_uri="social-deduction-lab/examples/book-studio/book.json",
            valid_at="2026-12-12", created_at="2026-12-12",
            supersedes_branch_id="sound_print_branch",
        )
        self.assertEqual(summary2["records_superseded"], 2)
        # In withheld_thimble_branch, Bess never disclosed three-taps -> Kit has 0 active rows!
        self.assertEqual(len(ba.query_active_knowledge(conn, "kit", "three-taps")), 0)
        self.assertEqual(len(ba.query_active_knowledge(conn, "bess", "three-taps")), 1)
        # Historical audit trail remains preserved in records table as SUPERSEDED.
        hist = conn.execute("SELECT COUNT(*) FROM records WHERE epistemic_state = 'SUPERSEDED'").fetchone()[0]
        self.assertEqual(hist, 2)
        # FTS5 holds strictly active rows (only Bess's active role card).
        self.assertEqual(summary2["active_fts_rows"], 1)

    def test_tampered_branch_fails_closed_into_quarantine_log(self):
        book = read_json(EXAMPLE)
        tampered = deepcopy(_run_branch(book, opening_seed=4))
        tampered[0]["state"]["knowledge"]["jo"]["three-taps"] = "forged:e99"
        conn = sqlite3.connect(":memory:")
        with self.assertRaises(ValueError):
            ba.ingest_book_branch(
                conn, book, tampered,
                branch_id="tampered_branch",
                source_uri="social-deduction-lab/examples/book-studio/book.json",
            )
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0], 0)
        q_rows = conn.execute("SELECT decision, item_id FROM quarantine_log").fetchall()
        self.assertEqual(len(q_rows), 1)
        self.assertEqual(q_rows[0]["decision"], "QUARANTINE")
        self.assertEqual(q_rows[0]["item_id"], "tampered_branch")


if __name__ == "__main__":
    unittest.main()
