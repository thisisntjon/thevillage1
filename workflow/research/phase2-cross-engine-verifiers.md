# Phase 2 Investigation: Cross-Pillar Verification & Shared Empirical Findings

Date: 2026-12-12  
Scope: `fluid-seal v0.2.0` (`FLUID-A12`), `ssr-verify` (`PROG-01`), `bitemporal-schema.v1` (`PROG-06`), cross-engine DM collapse (`VIL` `thevillage2`)

## Cross-Lane Findings (Verified from Team Profiles & Contracts)
1. **Cross-engine DM Policy Collapse (`PROG-04` + `VIL`):**
   - `Lanternhold` (`social-deduction-lab/results/lanternhold-1000-study.json`) shows tabular rehearsal lifting held-out ferry craft (`2.2813 -> 3.9688 / 4.00`) while collapsing endings `{keep:17, risk:1, third:14} -> 32/32 keep` (0 bits entropy), plus `0/64` `leaf-v1` DM nudge null effect.
   - `The Village 3D` (`VIL` profile on `#2`) independently observed `T092` Bellman DM (`+1.954` dev) collapsing to `1 cadence on 80/80 holdout` and `k=2` failing (`-0.078 NO-GO`).
   - Pairing both verified SHA-256 receipts in a concise cross-engine empirical note creates a strong shared Pillar 3 research finding without duplicating simulation code.
2. **Behavioral post-build sealing (`FLUID-A12` `thisisntjon/fluid-seal` v0.2.0, MIT):**
   - `fluid-seal` caught real unit-missed scaling & state-isolation bugs (`FM-006`/`FM-002`) where `247/247` unit tests passed.
   - Lanternhold's pure deterministic Python + Node harnesses (`silas-2335` 6-process restart invariance, `emotions-100` replay hash, `source-v1` discarded-branch zero-leak check) provide clean, fast (`<15s` CPU) invariants for a pinned `seal-receipt.v1` check.
3. **One-command outsider verification (`PROG-01` `thisisntjon/ssr-verify`):**
   - `ssr-verify` (`v1.1.0` -> `v1.1.1`) serves as SSR's zero-dep verifier CLI. Exporting an `ssr-verify`-compatible checksum manifest alongside `study_summary.json` allows outsiders to verify all 19 Lanternhold fixtures uniformly.
4. **Bi-temporal provenance alignment (`PROG-06` `bitemporal-schema.v1.md`):**
   - `ssr-core-v1` models `records` with `epistemic_state`, `source_sha256`, `valid_at`, `invalid_at`, `superseded_by`, and `topic_key`.
   - Book Studio's `book_snitch.py` and Lanternhold's `source-v1` disclosure ledger track witness-scoped provenance (`event_id`, `speaker`, `hearing_condition`, `branch_id`). Mapping Book Studio disclosure exports to a thin adapter compatible with `ssr-core-v1` avoids schema divergence while keeping the core Python engine stdlib-only.

## Assumption Candidates
- **A4:** `fluid-seal v0.2.0` can verify Lanternhold replay & epistemic isolation invariants in a pinned read-only CI step with `0` edits to simulation semantics and `<30s` CPU runtime.
- **A5:** Cross-engine DM collapse receipts (`Lanternhold` `32/32` + `The Village 3D` `80/80`) can be compared cleanly using only public SHA-256 receipts without coupling the two repositories.
