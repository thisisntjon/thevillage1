# Lanternhold & Book Studio Upgrade Plan (living document)

Format: phased-investigation-workflow (`$phased`). Triage depth: **Standard** — multi-component deterministic sim + shared browser widget + cross-lane coordination, bounded to local repo during active site hold.
Current stage: phase 3 (kill-gate paused after public v1.0.0 CI failure) — awaiting Jon go-ahead for v1.0.1 cross-OS fix + website PR
Last updated: 2026-12-15

## Problem

**Problem:** Although `/sim/lanternhold/` (`PR #742`) and shared `BlindBallot.astro` are live and `thisisntjon/thevillage1` (`v1.0.0`, `0d29575`) is now public under SPDX MIT, four concrete gaps block full MVP closure and downstream scientific value: (1) hosted GitHub Actions `Verify Lanternhold` (`49193588442`, `49193591241`) is currently RED on both `windows-latest` (`6` files) and `ubuntu-latest` (`12` files) due to local CRLF working-tree drift on `results/*.json` and cross-OS `libm` ULP drift in `practice.policyDigest`; (2) live `simoneresearch.com/sim/lanternhold/` still serves the pre-WebCrypto `blind-ballot-widget.js` (`11,326 B`), has `0` links to `github.com/thisisntjon/thevillage1`, and does not yet mount the `29` ready Ferry / Quay Cutaway / Silas Fork / 100-Crossings exhibits (`/ferry/` and `/crossings/` return 404); (3) `0` human reader ballots have been collected via the new `blind-ballot-receipt.v1` + `ballot_tally.py` pipeline; and (4) tabular rehearsal still suffers `32/32` held-out ferry collapse and a `101`-line template ceiling.
**Why now:** Team harvest check-ins (`thisisntjon/phone#2`) exposed the imminent `BOOKSIM-01` GitHub naming collision, revealed that `VIL` (`thevillage2`) independently reproduced held-out DM policy collapse (`80/80` vs our `32/32`), and showed exact reusable patterns (`HEAR`'s strict playtest gate, `BOOKSIM-01`'s WebCrypto SHA-256 verification, `FLUID-A12`'s `fluid-seal`, `PROG-01`'s `ssr-verify`) that we can prepare locally now without disturbing active Lanes 1–2.
**Original hypothesis:** Turning the cross-team observations into a disciplined 4-phase plan — starting immediately with locally unblocked verifiable ballot receipts, WebCrypto checks, offline tallying, and `PORTFOLIO.md` in Phase 1 while cleanly gating pushes, site mounts, and new compute runs in Phases 2–4 — maximizes scientific and portfolio ROI with zero overlap or hold violations.

## Goal

Bring *Lanternhold & Book Studio* (`thisisntjon/thevillage1` + `/sim/lanternhold/`) from a static showcase into a publicly reproducible, cryptographically verifiable, human-evaluable narrative-simulation testbed integrated with SSR's Pillar 1/3 tooling (`ssr-verify`, `fluid-seal`, `BlindBallot.astro`, `bitemporal-schema.v1`) and backed by falsifiable generalization experiments.

## Success criteria (checkable)

1. `blind-ballot-widget.{js,css}` verifies fetched `blind-ballot.v1` fixture bytes live via WebCrypto SHA-256 (with pure-JS fallback) and exports strict zero-PII `blind-ballot-receipt.v1` JSON (copy + download) without modifying any existing `blind-ballot.v1` fixture JSON or breaking `the-village-3d` compatibility, strict CSP (`0` inline scripts/styles/`.style` mutations), WCAG 2.2 AA, or the `72,000 B` HTML+CSS budget.
2. `social-deduction-lab/ballot_tally.py` verifies `receipt_sha256` byte-for-byte, rejects tampered, unblinded (`revealed_before_vote`), duplicate, and PII-containing receipts, and passes automated Python + Node test suites (`0` failures).
3. Root `PORTFOLIO.md` and `workflow/PLAN.md` + `workflow/research/*.md` exist cleanly in `thisisntjon/thevillage1` with `0` local drive paths, `0` private directory leaks, and clear `PROG-04` vs `BOOKSIM-01` disambiguation.
4. Cross-pillar verification bridges (`fluid-seal` invariant check, `ssr-verify` manifest compatibility, joint Lanternhold + `thevillage2` DM-collapse note, `bitemporal-schema.v1` disclosure adapter) are verified locally with pinned receipts (Phase 2).
5. Upon Jon approval post-Lane-2, `thisisntjon/thevillage1` is cleanly disambiguated and pushed with `0` `.webp` blobs in pushed history, green Ubuntu+Windows `verify.yml`, and a settled Wave-2B decision for the `29` unmounted web exhibits (Phase 3).
6. Upon hold lift, bounded `$0` CPU 8-world generalization and localhost-only local-LLM dialogue ablations produce falsifiable `--verify`-checked receipts against the `32/32` collapse and `101`-line ceiling (Phase 4).

## Assumption registry

<!-- Update the moment evidence arrives — during execution, not at evaluation.
     A flipped load-bearing assumption = stop and run the pivot check. -->

- Assumption: A0 — A 4-phase plan starting with local verifiable ballot receipts and `PORTFOLIO.md` delivers high ROI without violating active Lanes 1–2 or `outbox/05-lanternhold.md` HARD HOLD.
  Source: Jon's hypothesis
  Status: verified by investigation (2026-12-12, `workflow/research/SYNTHESIS.md`)
  | Affects: Phase 1, Phase 2, Phase 3, Phase 4

- Assumption: A1 — Live browser `fixture_sha256` (WebCrypto + pure-JS SHA-256 fallback) matches `static-data/manifest.json` digests byte-for-byte on `127.0.0.1`/HTTPS without changing any existing `blind-ballot.v1` JSON fixture.
  Source: research (`export_static_site_bundle.py:228-236, 347-352`)
  Status: verified (2026-12-12; `blind-ballot-receipt.test.cjs` + live strict-CSP browser `WebCrypto SHA-256 manifest match` `591e185dec215ca7`, `19/19` fixtures unchanged)
  | Affects: Phase 1, Phase 3

- Assumption: A2 — Upgraded `blind-ballot-widget.{js,css}` stays 100% backwards-compatible with both `lanternhold` and `the-village-3d` ballots, passes strict CSP (`0` `.style` mutations), `<= 72,000 B` HTML+CSS, and `0` desktop/mobile overflow.
  Source: research (`BlindBallot.astro`, `test/browser/lanternhold.test.mjs`)
  Status: verified (2026-12-12; `audit_static_web.py ok=true`, `fantasy.html+CSS=34,770 B`, live Chromium `1280x900` & `375x812`: `0` console/CSP/network errors, `0` overflow)
  | Affects: Phase 1, Phase 3

- Assumption: A3 — `ballot_tally.py` reliably separates valid `blind_uncoached` receipts from tampered, revealed-before-vote, duplicate, and PII-bearing receipts deterministically using Python stdlib only.
  Source: research (`HEAR` playtest gate lessons)
  Status: verified (2026-12-12; `test_ballot_tally.py` incl. live Node 22 -> Python cross-language SHA-256 parity, `227/227` Python + `24/24` Node PASS)
  | Affects: Phase 1, Phase 2

- Assumption: A4 — `fluid-seal v0.2.0` (`fluid-trace/v1` `FM-001/002/004` + knockouts) can verify Lanternhold replay & `source-v1` branch-isolation invariants in `<30s` CPU with `0` simulation edits and zero pip dependencies (compatible with external `fluid-seal hook` AND standalone `--verify`).
  Source: research (`workflow/research/phase-2.md`, `thisisntjon/fluid-seal` `oracle.py`)
  Status: verified (2026-12-12; `fluid_seal_adapter.py --verify` PASS, `3/3` knockouts killed, `baseline_trace_sha256=ab514fc6fac634da`, `<5s` CPU, `0` sim logic changes)
  | Affects: Phase 2

- Assumption: A5 — Lanternhold (`32/32`) and `thevillage2` (`T092` `80/80`) held-out DM collapse receipts can be compared using public SHA-256 receipts alone (`45e6aec56797...` & `51f2d061ad23...`) without repo coupling.
  Source: research (`workflow/research/phase-2.md`, public `/sim/the-village/veritas_summary.json` & `SHA256SUMS.txt`)
  Status: verified (2026-12-12; `social-deduction-lab/CROSS-ENGINE-DM-COLLAPSE.md` committed with `0` local paths and `0` repo coupling)
  | Affects: Phase 2

- Assumption: A6 — Clean-mirror/history scrub of commit `e4ab6bd` removes all `4` `.webp` blobs while keeping all `233` Python + `24` Node tests and `verify.yml` green on Ubuntu + Windows.
  Source: research (`git log --all --stat -- '*.webp'`, GitHub Actions `49193588442`)
  Status: partially refuted / fix identified (2026-12-14; clean MIT `0d29575` / `v1.0.0` pushed public with `0` `.webp` blobs and `0` private files, but hosted CI failed Step 10 on CRLF `results/*.json` hashes + cross-OS `libm` ULP drift in `practice.policyDigest`; zero-weakening fix designed using LF checkout + saved `lanternhold-1000-cast.json` checkpoint)
  | Affects: Phase 3

- Assumption: A7 — Dedicated Wave-2B subroutes keep the remaining `29` static Ferry/Quay/Silas/100-Crossings assets well under `72,000 B` HTML+CSS, `8,600 B` gz initial JS, and `0` `public-date-policy.mjs` clock-time violations.
  Source: research (`audit_static_web.py`: Ferry `31,604 B`, Emotions-100 `14,674 B`, loader `1,014 B` gz; `simoneresearch` `scripts/checks/public-date-policy.mjs`)
  Status: refined by investigation (2026-12-14; site worktree must rebase onto `simoneresearch` `main >= a7fec60a`, and site-mounted Ferry/Emotions/Silas static HTML/JSON must represent in-world harbor beats without raw `HH:MM` tokens so `public-date-policy.mjs` passes with zero weakening)
  | Affects: Phase 3

- Assumption: A8 — Bounded policy saturation / L2 regularization in `story_training.py:85-89` increases held-out ending entropy `> 0` bits across 8 unseen worlds without degrading `source-v1` factual precision.
  Source: research (`story_training.py:76-114`)
  Status: unverified (2026-12-12; held under HARD HOLD)
  | Affects: Phase 4

- Assumption: A9 — Localhost-only open-weight LLM rendering (`$0` API via `SQ` `:4000` or local Ollama) exceeds `101` unique spoken lines without hallucinating outside `source-v1` witnessed disclosures.
  Source: research (`last-ferry/server.py:128-194`, `SQ`/`BOOKSIM-01` profiles)
  Status: unverified (2026-12-12; gated on local inference + hold lift)
  | Affects: Phase 4

## Phasing

<!-- Vertical slices; riskiest assumption retired first. Phase 1 detailed, later
     phases deliberately coarse — each phase's own investigation re-plans it. -->

### Phase 1 — Verifiable Human-Ballot & Agent-Onboarding Substrate  [status: done]
Upgrade the shared `blind-ballot-widget.{js,css}` with live client-side WebCrypto SHA-256 fixture verification (plus pure-JS SHA-256 fallback) and strict zero-PII copyable/downloadable `blind-ballot-receipt.v1` export (`ballot_integrity: "blind_uncoached"` vs `"revealed_before_vote"`, cryptographic `receipt_sha256`), build a stdlib-only offline receipt verifier & tally CLI (`social-deduction-lab/ballot_tally.py`), write canonical root `PORTFOLIO.md`, and verify everything through Node + Python unit tests, `audit_static_web.py`, and live strict-CSP Chromium visual QA (`1280px` + `375px`). Zero edits to `simoneresearch`, zero pushes, zero new rehearsal runs, zero changes to existing `blind-ballot.v1` JSON fixtures.

**Phase 1 concrete plan:**
1. Create root `PORTFOLIO.md` (repo identity, module map, pinned receipts & SHA-256 inventory, negative findings, `PROG-04` vs `BOOKSIM-01` disambiguation; zero local drive paths or private dir details).
2. Extract pure canonical receipt/hash helpers into a tiny zero-dep ES module or exported functions inside `last-ferry/blind-ballot-widget.js` (`canonicalJson`, `sha256Hex` using `crypto.subtle` with pure-JS fallback, `buildBallotReceipt`, `detectLikelyPii`) so both browsers and Node unit tests exercise the exact same code!
3. Upgrade `last-ferry/blind-ballot-widget.js` & `blind-ballot-widget.css`:
   - Hash raw fetched `Response` bytes via `sha256Hex(bytes)` -> display live `WebCrypto SHA-256` verification pill (automatically cross-checked against `static-data/manifest.json` when `<body data-manifest>` is present, and still showing live verified fixture digest on manifest-free hosts like `/sim/the-village/`!).
   - On blind submit (only when revealed had not been clicked first!), build signed `blind-ballot-receipt.v1` with `receipt_sha256`, `fixture_sha256`, `ballot_integrity: "blind_uncoached"`, `eligible_for_tally: true`, and zero clock times (`YYYY-MM-DD` only).
   - Provide both **Copy receipt JSON** (with live status confirmation) and **Download receipt JSON**, plus an optional **Inspect / verify hashes** button on revealed cards.
   - Maintain 100% WCAG 2.2 AA contrast in light/dark themes, `0` `.style` mutations, `0` `text-transform: uppercase`, `0` em dashes, and `0` horizontal overflow at `375px`.
4. Build `social-deduction-lab/ballot_tally.py` (stdlib-only CLI verifying `receipt_sha256`, `schema_version`, `eligible_for_tally`, PII-free `reader_note`, optional fixture SHA-256 allowlist, and deduplication) + `social-deduction-lab/test_ballot_tally.py` + `last-ferry/blind-ballot-receipt.test.cjs` (testing JS<->Python cross-language SHA-256 receipt parity!).
5. Update `audit_static_web.py` (add `PORTFOLIO.md` to local-path guard, ensure `ballot_widget_js_gzip_bytes` and `fantasy_html_css_raw <= 72,000 B`), re-run `export_static_site_bundle.py --verify`, run all Python + Node + CSP suites, and run live strict-CSP browser visual QA on `fantasy.html` (`1280px` & `375px`).

**Produces:** `PORTFOLIO.md`, `workflow/PLAN.md`, `workflow/research/*.md`, upgraded `last-ferry/blind-ballot-widget.{js,css}`, `social-deduction-lab/ballot_tally.py`, `social-deduction-lab/test_ballot_tally.py`, `last-ferry/blind-ballot-receipt.test.cjs`, refreshed `astro-pack-manifest.json`, and verified browser QA screenshots.
**Verifies:** Assumptions A0, A1, A2, A3; Success Criteria 1, 2, 3.

### Phase 2 — Cross-Pillar Verification & Shared Empirical Artifacts  [status: done]
Integrate Lanternhold with SSR's shared verification spine strictly inside `thisisntjon/thevillage1` (zero external pip installs, zero simulation edits, zero website edits):
1. Build `social-deduction-lab/fluid_seal_adapter.py` + `test_fluid_seal_adapter.py`: emits exact `fluid-trace/v1` (`--emit-trace [--mutant]`) for `FM-001` (non-vacuous `emotions-100`/`silas-2335`), `FM-002` (`silas-2335` 6-process checkpoint determinism), and `FM-004` (`source-v1` discarded-branch zero-leak + Book Studio *The Room on Track Two* witness isolation), plus standalone `--verify` 3-legged + knockout suite (`fluid-receipt/v1`, `<30s` CPU). Wire into `.github/workflows/verify.yml`.
2. Extend `export_static_site_bundle.py`, `audit_static_web.py`, and `test_static_web_bundle.py` to deterministically generate & verify `ssr-verify v1.1.1`-compatible `last-ferry/static-data/datapackage.json` and `last-ferry/static-data/SHA256SUMS.txt` (`21` deterministic bundle files, zero clock-time violations in `datapackage.json`, zero changes to existing `19` JSON hashes).
3. Write `social-deduction-lab/CROSS-ENGINE-DM-COLLAPSE.md` comparing Lanternhold's `32/32` held-out ferry collapse + `0/64` `leaf-v1` null against `thevillage2`'s `T092` `80/80` holdout collapse + `k=2` `-0.078` NO-GO using public SHA-256 receipts only (guarded against local paths in `audit_static_web.py`).
4. Build stdlib-only `social-deduction-lab/bitemporal_adapter.py` + `test_bitemporal_adapter.py` implementing `bitemporal-schema.v1` (`ssr-core-v1` SQLite WAL + FTS5) over fail-closed `book_snitch.py` verified Book Studio branches, proving Jo's epistemic isolation and clean branch-supersession eviction from `v_active_records`/`records_fts`.
**Produces:** `fluid_seal_adapter.py`, `test_fluid_seal_adapter.py`, `last-ferry/static-data/{datapackage.json,SHA256SUMS.txt}`, `CROSS-ENGINE-DM-COLLAPSE.md`, `bitemporal_adapter.py`, `test_bitemporal_adapter.py`, updated `verify.yml` and `audit_static_web.py`.
**Verifies:** Assumptions A4, A5; Success Criterion 4.

### Phase 3 — Clean-History MIT Release, Cross-OS CI Green & Website Sync  [status: in_progress — kill-gate paused]
1. **Done (2026-12-14):** Archived pre-rewrite refs to local backup bundle, built clean single-root MIT `main` @ `0d29575` (`262` files, `0` `.webp` objects, `0` private files, `0` local paths), tagged `v1.0.0`, pushed to `thisisntjon/thevillage1`, and flipped repo **PUBLIC** under Jon's `CLEAN_MIT_PUSH_AND_FLIP_PUBLIC` approval.
2. **Kill-gate fix queued (awaiting Jon yes on `v1.0.1` vs. retag `v1.0.0`):** Normalize local `social-deduction-lab/results/*.json` working-tree line endings to LF matching `.gitattributes`, load frozen `results/lanternhold-1000-cast.json` in `fantasy_rehearsal._ready_cast(17, 1000)` (same cross-OS pattern as `fantasy_study.py --verify`) so `practice.policyDigest` is byte-identical across `glibc` and `ucrtbase`, re-export `last-ferry/static-data/`, and verify hosted `verify.yml` passes on **both** `ubuntu-latest` and `windows-latest`.
3. **Website PR queued (after green CI):** Rebase isolated site worktree onto `simoneresearch` `main` (`>= a7fec60a`, zero locked shell files), sync upgraded WebCrypto `blind-ballot-widget.{js,css}` to `public/sim/shared/`, add the public `github.com/thisisntjon/thevillage1` link to `/sim/lanternhold/`, and mount `/sim/lanternhold/ferry/` and `/sim/lanternhold/crossings/` with LF-pinned `SHA256SUMS.txt` and clock-token-clean static JSON/HTML, passing full `npm.cmd run check` before opening ONE review PR (no merge/deploy).
**Produces:** Green Ubuntu+Windows CI on public MIT `thisisntjon/thevillage1` (`v1.0.1` or retagged `v1.0.0`), synced live-ready WebCrypto `BlindBallot` + `/ferry/` + `/crossings/` PR on `simoneresearch`, and final `PROG-04` closeout receipt on active Today.
**Verifies:** Assumptions A6, A7; Success Criterion 5.

### Phase 4 — Post-Hold Generalization Sweep & $0 Local-LLM Lexical Ceiling Ablation  [status: pending]
*(Gated on `outbox` HARD HOLD lift and Roach `:4000` / local Ollama availability.)* Run the bounded `<=10 min`, `$0` CPU 8-world generalization sweep (`256` runs) testing transfer saturation caps / L2 regularization and expanded role-card pools in `story_training.py` against the `32/32` held-out collapse; add optional localhost-only OpenAI-compatible `--base-url` (strictly disabled in static web bundles) to `last-ferry/server.py` and run a `$0` template vs local-LLM dialogue ablation under identical `source-v1` epistemic constraints, judged blind via `BlindBallot.astro`.
**Produces:** Deterministic `--verify`-checked generalization report + blind ballot comparing template (`101`-line ceiling) vs local-LLM dialogue under epistemic isolation.
**Verifies:** Assumptions A8, A9; Success Criterion 6.

## Phase log

### Phase 1 — 2026-12-12
- **Completed vs plan:** Shipped `PORTFOLIO.md`, `workflow/PLAN.md`, `workflow/research/*.md`, live WebCrypto SHA-256 + pure-JS fallback fixture verification and strict zero-PII copy/download `blind-ballot-receipt.v1` export in `last-ferry/blind-ballot-widget.{js,css}`, stdlib offline `social-deduction-lab/ballot_tally.py`, `test_ballot_tally.py` (cross-language Node->Python SHA-256 parity), and `last-ferry/blind-ballot-receipt.test.cjs`.
- **Verification:** `227/227` Python, `24/24` Node, `4/4` `test_server`, `19/19` `--verify` fixtures unchanged, `audit_static_web.py` `ok: true` (`fantasy.html+CSS=34,770 B`, `ballot_widget_js_gz=7,074 B`, `0` CSP/style/path violations), and live strict-CSP Chromium QA (`1280x900` + `375x812`: `0` errors, `0` overflow, PII guard & `Verify bytes` confirmed).
- **Surprise / design note:** Existing `choice.reveal.sha256` hashes internal Python fields (`world_seed`, `None` vs `""`), so hashing raw fetched fixture bytes (`fixture_sha256`) + canonical receipt bytes (`receipt_sha256`) achieved full live WebCrypto verification with `0` breaking edits to `blind-ballot.v1` JSON fixtures (`the-village-3d` compatible).
- **Carry-over / debt:** `last-ferry/blind-ballot-widget.{js,css}` is now intentionally ahead of live `simoneresearch/public/sim/shared/` (held locally under `outbox/05-lanternhold.md` HARD HOLD; sync queued for Phase 3).

### Phase 2 — 2026-12-12
- **Completed vs plan:** Built `fluid_seal_adapter.py` + `test_fluid_seal_adapter.py` (`fluid-trace/v1` `--emit-trace [--mutant]` + standalone `--verify`, wired into `.github/workflows/verify.yml`), added `ssr-verify v1.1.1`-compatible `last-ferry/static-data/datapackage.json` + `SHA256SUMS.txt` (`21/21` deterministic bundle files, zero changes to existing `19` JSON hashes), wrote `social-deduction-lab/CROSS-ENGINE-DM-COLLAPSE.md` using public SHA-256 receipts only, and built stdlib SQLite WAL+FTS5 `social-deduction-lab/bitemporal_adapter.py` + `test_bitemporal_adapter.py` over fail-closed `book_snitch.py`.
- **Verification:** `233/233` Python tests, `24/24` Node tests, `4/4` `test_server`, `100/100` ferry variants, `6/6` Silas replays, `64+32` `fantasy_study`, `64` `leaf_nudge` pairs, `21/21` `export_static_site_bundle.py --verify`, `fluid_seal_adapter.py --verify` (`PASS`, `3/3` knockouts killed), and `audit_static_web.py` (`PASS`, `0` CSP/privacy/local-path violations).
- **Surprise / design note:** Neither `fluid_seal` nor `ssr_verify` is globally pip-installed on Roach, so matching their exact upstream contracts via zero-dependency stdlib modules preserved 100% offline CI portability; also in *The Room on Track Two*, Bess still shares `three-taps` with Kit on seed `0`, so bi-temporal eviction tests verify an authentic `book_snitch`-clear withheld-thimble branch instead.
- **Carry-over / gates:** Both `HOLD_LOCAL` (clean-history MIT push) and `HOLD` (bounded CPU generalization sweep) were respected because `[CHOOSE]` brackets were unselected; Phase 3 and Phase 4 await explicit Jon go-ahead.

### Phase 3 (Partial — Kill-Gate Pause) — 2026-12-14 / 2026-12-15
- **Completed vs plan:** Archived prior local refs to a verified backup bundle, scrubbed remaining internal paths from tracked research notes, built single-root MIT `main` @ `0d29575` (`262` files, `277` git objects, `0` `.webp`, `0` private files, `0` secrets), passed all local pre-push checks (`233/233` Python, `24/24` Node, `4/4` server, `100` variants, `6` Silas replays, `64+32` `fantasy_study`, `64` `leaf_nudge`, `fluid-seal` 3/3, `audit_static_web.py` PASS), pushed `main` + `v1.0.0`, and flipped `thisisntjon/thevillage1` **PUBLIC**.
- **Kill gate triggered:** GitHub Actions `Verify Lanternhold` failed Step 10 (`232/233` Python tests, `1` failure in `test_static_web_csp_routes_privacy_and_bundle_audit_passes`) on runs `49193588442` (`main`) and `49193591241` (`v1.0.0`): `6` files drifted on `windows-latest` and `12` on `ubuntu-latest`. Stopped immediately before editing `simoneresearch`.
- **Root causes verified (read-only):** (1) `30` local working-tree text files (including `social-deduction-lab/results/*.json`) still had CRLF bytes despite `.gitattributes` `i/lf`, so `export_static_site_bundle.py` embedded CRLF SHA-256 hashes; (2) `fantasy_rehearsal.py:190` hashed live 1,000-rehearsal float weights (`practice.policyDigest`) which drift by ~1 ULP between `glibc` and `ucrtbase` `tanh`/`exp` (while story transcripts/endings matched identically, verified by `fresh-vs-rehearsed-blind-ballot.json` passing on Ubuntu).
- **Carry-over / gates:** Zero test weakening; waiting on Jon's go-ahead for `v1.0.1` (recommended forward commit) vs. retagging `v1.0.0`, followed by rebasing the clean site worktree onto `simoneresearch` `main @ a7fec60a` for the website review PR.

## Research

- `workflow/research/SYNTHESIS.md` — cross-phase investigation synthesis (2026-12-12)
- `workflow/research/phase1-ballot-verifiability.md` — WebCrypto SHA-256, `blind-ballot-receipt.v1`, and `the-village-3d` compatibility (2026-12-12)
- `workflow/research/phase2-cross-engine-verifiers.md` — `fluid-seal`, `ssr-verify`, `bitemporal-schema.v1`, and cross-engine DM collapse (2026-12-12)
- `workflow/research/phase-2.md` — upstream `fluid-seal`, `ssr-verify`, `thevillage2` public receipt, and `bitemporal-schema.v1` contracts (2026-12-12)
- `workflow/research/phase3-public-release-and-wave2b.md` — `BOOKSIM-01` homonym audit, `.webp` history scope, and 29 unmounted web assets (2026-12-12)
- `workflow/research/phase4-generalization-and-local-llm.md` — `story_training.py` saturation root cause and `$0` localhost local-LLM hook (2026-12-12)
