"""Stdlib-only bitemporal-schema.v1 (ssr-core-v1) adapter for verified Book Studio branches.

Enforces fail-closed continuity gating via book_snitch.audit_takes() before writing any
records into an ssr-core-v1 SQLite WAL + FTS5 database, preserving strict per-witness
epistemic isolation and clean bi-temporal branch supersession.

Zero external dependencies (Python 3.11+ stdlib sqlite3 only).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

from book_snitch import audit_takes

SCHEMA_VERSION = "ssr-core-v1"

SSR_CORE_DDL = """
PRAGMA journal_mode = WAL;
PRAGMA busy_timeout = 15000;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sources (
    source_sha256 TEXT PRIMARY KEY CHECK(length(source_sha256) = 64),
    source_uri TEXT NOT NULL,
    byte_length INTEGER NOT NULL CHECK(byte_length >= 0),
    is_primary_source INTEGER NOT NULL DEFAULT 1 CHECK(is_primary_source IN (0, 1)),
    claim_truth TEXT NOT NULL DEFAULT 'not_assessed' CHECK(claim_truth = 'not_assessed'),
    archived_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS records (
    record_id TEXT PRIMARY KEY,
    record_type TEXT NOT NULL CHECK(record_type IN (
        'CLAIM', 'CARD', 'PERSON_PROFILE', 'REPO_CARD',
        'ASSET', 'TABU_RULE', 'BORROWING_RECEIPT', 'QUESTION'
    )),
    memory_network TEXT NOT NULL DEFAULT 'WORLD' CHECK(memory_network IN (
        'WORLD', 'EXPERIENCE', 'OBSERVATION', 'OPINION'
    )),
    claim_truth TEXT NOT NULL DEFAULT 'not_assessed' CHECK(claim_truth = 'not_assessed'),
    epistemic_state TEXT NOT NULL DEFAULT 'REPORTED' CHECK(epistemic_state IN (
        'REPORTED', 'OBSERVED', 'DERIVED', 'REPLICATED',
        'CONTESTED', 'SUPERSEDED', 'UNKNOWN'
    )),
    title TEXT NOT NULL,
    statement TEXT NOT NULL,
    scope TEXT NOT NULL DEFAULT '',
    falsifier TEXT NOT NULL DEFAULT '',
    verbatim_quote TEXT NOT NULL DEFAULT '',
    caveats_json TEXT NOT NULL DEFAULT '[]',
    entailment_verdict TEXT NOT NULL DEFAULT 'ENTAILED' CHECK(entailment_verdict IN (
        'ENTAILED', 'ABSTAINED', 'QUARANTINED', 'LOCAL_FIXTURE'
    )),
    entailment_verifier TEXT NOT NULL DEFAULT 'book_snitch.py',
    source_sha256 TEXT REFERENCES sources(source_sha256),
    source_uri TEXT NOT NULL,
    topic_key TEXT,
    subject_entity TEXT,
    valid_at TEXT NOT NULL,
    invalid_at TEXT,
    created_at TEXT NOT NULL,
    expired_at TEXT,
    superseded_by TEXT REFERENCES records(record_id),
    ttl_days INTEGER NOT NULL DEFAULT 180 CHECK(ttl_days >= 1 AND ttl_days <= 3650),
    payload_json TEXT NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_records_active ON records(record_type, invalid_at, expired_at);
CREATE INDEX IF NOT EXISTS idx_records_topic ON records(topic_key) WHERE topic_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_records_subject ON records(subject_entity) WHERE subject_entity IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_records_bitemporal ON records(valid_at, invalid_at);

CREATE VIRTUAL TABLE IF NOT EXISTS records_fts USING fts5(
    record_id UNINDEXED,
    record_type,
    title,
    statement,
    scope,
    falsifier,
    verbatim_quote,
    tokenize='porter unicode61'
);

CREATE TABLE IF NOT EXISTS relations (
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    relation_type TEXT NOT NULL,
    valid_at TEXT NOT NULL,
    invalid_at TEXT,
    created_at TEXT NOT NULL,
    expired_at TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (source_id, target_id, relation_type, valid_at)
);

CREATE TABLE IF NOT EXISTS quarantine_log (
    quarantine_id TEXT PRIMARY KEY,
    item_id TEXT NOT NULL,
    decision TEXT NOT NULL CHECK(decision IN ('ABSTAIN', 'QUARANTINE')),
    reason TEXT NOT NULL,
    source_uri TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS retrieval_telemetry (
    record_id TEXT PRIMARY KEY REFERENCES records(record_id),
    retrieval_count INTEGER NOT NULL DEFAULT 0,
    positive_nad_count INTEGER NOT NULL DEFAULT 0,
    last_retrieved_at TEXT
);

CREATE VIEW IF NOT EXISTS v_active_records AS
SELECT * FROM records WHERE invalid_at IS NULL AND expired_at IS NULL;
"""


def _canonical_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def init_core_db(conn: sqlite3.Connection) -> sqlite3.Connection:
    conn.row_factory = sqlite3.Row
    conn.executescript(SSR_CORE_DDL)
    return conn


def rebuild_active_fts(conn: sqlite3.Connection) -> int:
    """Strictly rebuild records_fts from active (non-superseded, non-expired) rows only."""
    conn.execute("DELETE FROM records_fts")
    cur = conn.execute(
        """
        INSERT INTO records_fts (record_id, record_type, title, statement, scope, falsifier, verbatim_quote)
        SELECT record_id, record_type, title, statement, scope, falsifier, verbatim_quote
        FROM records
        WHERE invalid_at IS NULL AND expired_at IS NULL
        """
    )
    return cur.rowcount


def ingest_book_branch(
    conn: sqlite3.Connection,
    book: dict[str, Any],
    takes: list[dict[str, Any]],
    *,
    branch_id: str,
    source_uri: str,
    valid_at: str = "2026-12-12",
    created_at: str = "2026-12-12",
    supersedes_branch_id: str | None = None,
) -> dict[str, Any]:
    """Fail-closed ingest of a Book Studio branch into ssr-core-v1 SQLite tables.

    Refuses ingestion and writes a quarantine_log row if book_snitch.audit_takes() flags any issue.
    """
    init_core_db(conn)
    audit = audit_takes(book, takes)
    if audit["status"] != "clear":
        qid = "quar:" + hashlib.sha256(_canonical_bytes({"branch_id": branch_id, "audit": audit})).hexdigest()[:16]
        with conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO quarantine_log
                (quarantine_id, item_id, decision, reason, source_uri, payload_json, created_at)
                VALUES (?, ?, 'QUARANTINE', ?, ?, ?, ?)
                """,
                (
                    qid,
                    branch_id,
                    f"book_snitch status={audit['status']} findings={len(audit['findings'])}",
                    source_uri,
                    json.dumps(audit, sort_keys=True, ensure_ascii=False),
                    created_at,
                ),
            )
        raise ValueError(f"Book Studio branch {branch_id!r} failed book_snitch audit ({audit['status']})")

    book_bytes = _canonical_bytes(book)
    source_sha = hashlib.sha256(book_bytes).hexdigest()
    facts_by_id = {f["id"]: f["text"] for f in book.get("facts", [])}
    scenes_by_id = {s["id"]: s for s in book.get("scenes", [])}

    inserted_ids: list[str] = []
    relations_added = 0

    with conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO sources
            (source_sha256, source_uri, byte_length, is_primary_source, claim_truth, archived_at)
            VALUES (?, ?, ?, 1, 'not_assessed', ?)
            """,
            (source_sha, source_uri, len(book_bytes), created_at),
        )

        # If this branch supersedes a previous branch, close out prior branch rows bi-temporally.
        superseded_count = 0
        if supersedes_branch_id:
            prior_rows = conn.execute(
                """
                SELECT record_id FROM records
                WHERE invalid_at IS NULL AND expired_at IS NULL
                  AND json_extract(payload_json, '$.branch_id') = ?
                """,
                (supersedes_branch_id,),
            ).fetchall()
            for row in prior_rows:
                conn.execute(
                    """
                    UPDATE records
                    SET epistemic_state = 'SUPERSEDED', invalid_at = ?, expired_at = ?
                    WHERE record_id = ?
                    """,
                    (valid_at, created_at, row["record_id"]),
                )
                superseded_count += 1

        # Ingest initial cast knowledge (explicitly declared on role cards, not inferred).
        for member in book.get("cast", []):
            actor = member["id"]
            for fact_id in member.get("knows", []):
                rec_id = f"book:{branch_id}:init:{actor}:{fact_id}"
                fact_text = facts_by_id.get(fact_id, fact_id)
                payload = {
                    "branch_id": branch_id,
                    "origin": "initial_role_card",
                    "actor": actor,
                    "fact_id": fact_id,
                }
                conn.execute(
                    """
                    INSERT OR REPLACE INTO records (
                        record_id, record_type, memory_network, claim_truth, epistemic_state,
                        title, statement, scope, falsifier, verbatim_quote, caveats_json,
                        entailment_verdict, entailment_verifier, source_sha256, source_uri,
                        topic_key, subject_entity, valid_at, invalid_at, created_at, expired_at,
                        superseded_by, ttl_days, payload_json
                    ) VALUES (
                        ?, 'CLAIM', 'WORLD', 'not_assessed', 'OBSERVED',
                        ?, ?, ?, ?, ?, '[]',
                        'LOCAL_FIXTURE', 'book_snitch.py', ?, ?,
                        ?, ?, ?, NULL, ?, NULL,
                        NULL, 365, ?
                    )
                    """,
                    (
                        rec_id,
                        f"{actor} starts knowing {fact_id}",
                        fact_text,
                        f"book:{book['title']}|branch:{branch_id}|actor:{actor}",
                        f"Absent from initial_state knowledge[{actor!r}]",
                        fact_text,
                        source_sha,
                        source_uri,
                        fact_id,
                        actor,
                        valid_at,
                        created_at,
                        json.dumps(payload, sort_keys=True, ensure_ascii=False),
                    ),
                )
                inserted_ids.append(rec_id)

        # Ingest witnessed disclosures (share) and private observations (observe) per event.
        for take in takes:
            scene = scenes_by_id[take["scene"]]
            actions_by_id = {a["id"]: a for a in scene.get("actions", [])}
            for ev in take.get("events", []):
                if ev.get("kind") != "act":
                    continue
                action = actions_by_id.get(ev.get("action", ""))
                if not action:
                    continue
                speaker = ev["actor"]
                witnesses = list(ev.get("witnesses", []))

                for fact_id in action.get("share", []):
                    fact_text = facts_by_id.get(fact_id, fact_id)
                    for witness in witnesses:
                        if witness == speaker:
                            continue
                        rec_id = f"book:{branch_id}:{ev['id']}:{witness}:{fact_id}"
                        payload = {
                            "branch_id": branch_id,
                            "scene_id": take["scene"],
                            "event_id": ev["id"],
                            "action_id": action["id"],
                            "speaker": speaker,
                            "witness": witness,
                            "witnesses": witnesses,
                            "earshot": list(scene.get("earshot", [])),
                            "fact_id": fact_id,
                        }
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO records (
                                record_id, record_type, memory_network, claim_truth, epistemic_state,
                                title, statement, scope, falsifier, verbatim_quote, caveats_json,
                                entailment_verdict, entailment_verifier, source_sha256, source_uri,
                                topic_key, subject_entity, valid_at, invalid_at, created_at, expired_at,
                                superseded_by, ttl_days, payload_json
                            ) VALUES (
                                ?, 'CLAIM', 'OBSERVATION', 'not_assessed', 'OBSERVED',
                                ?, ?, ?, ?, ?, '[]',
                                'LOCAL_FIXTURE', 'book_snitch.py', ?, ?,
                                ?, ?, ?, NULL, ?, NULL,
                                NULL, 365, ?
                            )
                            """,
                            (
                                rec_id,
                                f"{witness} witnessed {speaker} disclose {fact_id}",
                                fact_text,
                                f"book:{book['title']}|branch:{branch_id}|scene:{take['scene']}|actor:{witness}",
                                f"book_snitch flags unwitnessed_fact if {witness} not in witnesses",
                                ev.get("text", ""),
                                source_sha,
                                source_uri,
                                fact_id,
                                witness,
                                valid_at,
                                created_at,
                                json.dumps(payload, sort_keys=True, ensure_ascii=False),
                            ),
                        )
                        inserted_ids.append(rec_id)
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO relations
                            (source_id, target_id, relation_type, valid_at, invalid_at, created_at, expired_at, metadata_json)
                            VALUES (?, ?, 'DISCLOSED_TO', ?, NULL, ?, NULL, ?)
                            """,
                            (
                                f"actor:{speaker}",
                                rec_id,
                                valid_at,
                                created_at,
                                json.dumps({"event_id": ev["id"], "branch_id": branch_id}, sort_keys=True),
                            ),
                        )
                        relations_added += 1

        fts_count = rebuild_active_fts(conn)

    return {
        "schema_version": SCHEMA_VERSION,
        "branch_id": branch_id,
        "source_sha256": source_sha,
        "snitch_status": audit["status"],
        "records_inserted": len(inserted_ids),
        "records_superseded": superseded_count,
        "relations_added": relations_added,
        "active_fts_rows": fts_count,
    }


def query_active_knowledge(conn: sqlite3.Connection, actor: str, topic_key: str | None = None) -> list[dict[str, Any]]:
    """Query active (non-superseded) epistemic records for a specific actor."""
    if topic_key is None:
        rows = conn.execute(
            "SELECT * FROM v_active_records WHERE subject_entity = ? ORDER BY record_id",
            (actor,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM v_active_records WHERE subject_entity = ? AND topic_key = ? ORDER BY record_id",
            (actor, topic_key),
        ).fetchall()
    return [dict(r) for r in rows]
