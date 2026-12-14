# Phase 2 Detailed Investigation: Upstream Tool Contracts & Public Receipts

Date: 2026-12-12 (UTC 2026-12-13)  
Scope: Real installed/upstream contracts for `fluid-seal v0.2.0`, `ssr-verify v1.1.1`, `thevillage2` public `veritas_summary.json`, and `bitemporal-schema.v1` (`ssr-core-v1`) over `book_snitch.py`

## 1. Local Environment & Upstream Source Reality
- Neither `fluid_seal` nor `ssr_verify` is currently pip-installed in Roach's global Python 3.11 environment (`ImportError`), so Lanternhold MUST remain **100% Python stdlib zero-dependency** while emitting outputs byte-exact to both upstream tools' live contracts (verified directly from public GitHub repos `thisisntjon/fluid-seal` and `thisisntjon/ssr-verify`).
- Checked `thisisntjon/phone#5` (`Today: MVP delivery`, `21` comments, `0` addressed to `05-lanternhold`): `ssr-verify v1.1.1` is published and live, `phone/workflow/PLAN.md` defines the modular split ("Fluid checks runtime behavior; ssr-verify checks publication bundles"), and `OWNERS.md` already disambiguates `PROG-04` vs `BOOKSIM-01`.

## 2. Exact `thisisntjon/fluid-seal` v0.2.0 Contract (`src/fluid_seal/oracle.py`)
- **Adapter CLI interface (`run_adapter`):** invokes `<adapter_cmd> --emit-trace [--mutant <mutant_id>]` and reads a `fluid-trace/v1` JSON object on stdout.
- **3-Legged Oracle Cards applicable to Lanternhold & Book Studio (zero simulation edits):**
  - `FM-001` (`fm001_inert_loop`): `ticks_executed > 0`, non-empty `final_state_hash`, at least one event with `state_delta: True` -> grounded in live `emotions-100` SHA-256 verification and `silas-2335` fork execution.
  - `FM-002` (`fm002_drop_prng_on_save`): `save_resume_checks: [{tick, continuous_hash, resumed_hash, prng_steps_after_reload}]` -> grounded in real `silas-2335` fresh-process checkpoint restarts (`silence`, `watch`, `fog` from identical parent `24746a78ea31489c`).
  - `FM-004` (`fm004_omniscient_leak`): `events` with `kind: "secret_action"`, `actor`, `witnesses`, `belief_deltas` -> grounded in real `silver_map_readthrough.py` (`source-v1`: `before`/`discarded` unwitnessed -> `Inez: 0`, `witnessed` -> `witnesses: ["Inez"], Inez: 1`) and real Book Studio *The Room on Track Two* (`bess` discloses `three-taps` in booth -> `witnesses: ["kit"], belief_deltas: {"kit": 1, "jo": 0}`).
- **Receipt schema:** `fluid-receipt/v1` (`verdict`, `oracle_sha256`, `target`, `language`, `seed`, `baseline_trace_sha256`, `cards_checked`, `baseline`, `knockouts`, `knockouts_killed`).

## 3. Exact `thisisntjon/ssr-verify` v1.1.1 Contract (`src/ssr_verify/checker.py`)
- `ssr-verify check <bundle_dir>` verifies:
  1. `SHA256SUMS.txt` (`<64-hex>  <rel_path>` exact SHA-256 for every listed file).
  2. Frictionless `datapackage.json` (`name`, `title`, `description`, `version`, `created` date-only `YYYY-MM-DD`, `licenses`, `resources[*].{path, bytes, hash: "sha256:<64-hex>", mediatype}`) with strict `enforce_clock_policy=True` (`0` ISO clock times or `HH:MM` tokens inside `datapackage.json`).
  3. Global canary firewall across all `.json`/`.txt`/`.md` files in `<bundle_dir>`.
- Exporting deterministic `last-ferry/static-data/datapackage.json` + `last-ferry/static-data/SHA256SUMS.txt` via `export_static_site_bundle.py` (bringing deterministic bundle files from `19` to `21`) preserves **100% SHA-256 invariance** on all existing `19` JSON fixtures while making `last-ferry/static-data/` directly verifiable by `ssr-verify check`.

## 4. Public Verified Receipts for Cross-Engine DM Collapse Note
- **Lanternhold (`thisisntjon/thevillage1`, `study_summary.json` SHA-256 `45e6aec567970be75db78d7c04fb7e671ec1143526e66eb5caa5245e68782244`):**
  - `lanternhold-1000-study.json` (`fa9041bf9263ef94...`): held-out ferry (`32` takes) craft `2.2813 -> 3.9688 / 4.00`, endings collapsed `{keep: 17, risk: 1, third: 14} -> 32/32 keep` (`0.00` bits entropy).
  - `leaf-v1` DM nudge study (`64` matched pairs): `13` invitations offered (`2` fresh, `11` rehearsed), `0/64` changes (`13/13` passed).
- **The Village 3D (`thisisntjon/thevillage2`, public site `veritas_summary.json` SHA-256 `51f2d061ad2348000ad92e42f3eedf707768befae48973224c3b043ee840642e`):**
  - `t092_bellman_dm_sealed_holdout` (policy prefix `1af33a026a48`, `80` sealed seeds): single-shot GO (`+1.954` vs `hold_back`, CI `[+1.080, +2.889]`; `+3.104` vs `random_legal`, `0` breaches), yet `dm_holdout_action_collapse` locked onto `{festival_lull: 80, storm_gather: 80}` across all `80/80` holdout seeds.
  - `dm_k2_proposal_search_nogo`: equal-budget `k=2` policy search scored `-0.078` vs random `k=2` (CI `[-1.588, +1.456]`) and was rejected fail-closed.

## 5. Book Studio `book_snitch.py` -> `bitemporal-schema.v1` (`ssr-core-v1`)
- `book_snitch.audit_takes(book, takes)` returns `{"status": "clear" | "flagged" | "unverified", "checkedTakes": int, "findings": [...]}`.
- `bitemporal-schema.v1` (`ssr-core-v1`) uses stdlib SQLite 3 (`WAL`, `foreign_keys=ON`, `FTS5` `records_fts`) with tables `sources`, `records`, `relations`, `quarantine_log`, `retrieval_telemetry` and view `v_active_records`.
- Fail-closed mapping: refuse ingestion unless `book_snitch` returns `status == "clear"`; populate `sources` from `book.json` SHA-256, `records` with per-witness `OBSERVED` disclosures (`topic_key=fact_id`, `subject_entity=witness_actor`, `claim_truth='not_assessed'`), and support branch supersession (`invalid_at`, `expired_at`, `superseded_by`) cleanly rebuilding active-only `records_fts`.

## Roadmap Impact
- **Assumption A4 (`fluid-seal`):** Refined — because `fluid_seal` is not globally pip-installed on Roach, `fluid_seal_adapter.py` will emit exact `fluid-trace/v1` for external `fluid-seal hook` execution AND include a zero-dependency stdlib `--verify` self-check implementing the exact `FM-001`/`FM-002`/`FM-004` 3-legged + knockout rules.
- **Phase 3 scope unchanged:** Public push (`HOLD_LOCAL`) and CPU generalization sweep (`HOLD`) remain gated pending explicit Jon selection.
