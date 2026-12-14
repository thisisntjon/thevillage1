# Phase 1 Investigation: Verifiable Human Ballots & Agent Onboarding

Date: 2026-12-12  
Scope: `last-ferry/blind-ballot-widget.{js,css}`, `social-deduction-lab/{export_static_site_bundle.py,audit_static_web.py,ballot_tally.py}`, root `PORTFOLIO.md`

## Codebase Findings (Verified Directly)
1. **Shared `BlindBallot.astro` contract across two live routes:**
   - `simoneresearch` mounts `public/sim/shared/blind-ballot-widget.{js,css}` on both `/sim/lanternhold/` (`project_id: "lanternhold"`, 4-reply Silver-Map + 2-arm Fresh vs Rehearsed) and `/sim/the-village/` (`project_id: "the-village-3d"`, `ballot-dm-vs-organic.v1.json` + `ballot-two-chapter-pact.v1.json`).
   - Existing live Playwright+axe tests (`test/browser/lanternhold.test.mjs`) enforce WCAG 2.2 AA (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`, `best-practice`, `label-content-name-mismatch`, `landmark-unique`, `heading-order`, `aria-allowed-role`, `color-contrast`) across both `light` and `dark` schemes at `1440px` and `375px` with zero horizontal overflow.
2. **Critical hashing discovery (`export_static_site_bundle.py:228-236, 347-352`):**
   - `choice.reveal.sha256` hashes Python-side structured objects whose keys include `world_seed` and `source_event_id: None` (which is normalized to `""` inside `reveal.metrics`), meaning browsers cannot recompute `choice.reveal.sha256` solely from `choice.transcript` without breaking existing `blind-ballot.v1` JSON fixtures and live `SHA256SUMS.txt` (`13/13` byte-exact parity).
   - **Clean solution:** Compute live in-browser WebCrypto SHA-256 (`crypto.subtle.digest("SHA-256", rawResponseBytes)`, with a zero-dependency pure-JS SHA-256 fallback for non-secure contexts/Node tests) over the **exact fetched fixture bytes** (`fixture_sha256`), verify it against `manifest.json` when available, AND compute a deterministic canonical **`receipt_sha256`** over the sorted-key `blind-ballot-receipt.v1` payload. Zero changes to existing `blind-ballot.v1` JSON fixtures are required.
3. **Human-evaluation gate lessons from sister lanes (`HEAR` & `BOOKSIM-01`):**
   - `HEAR` (`thevillage3`) found that loose tally rules let replays, coached sessions, or forfeits pollute human counts. Mirroring that discipline, `blind-ballot-receipt.v1` must enforce `eligible_for_tally: true` ONLY when `source_labels_hidden_before_vote === true`, `ballot_integrity === "blind_uncoached"`, and `selected_blind_label` is non-empty.
   - `ballot_tally.py` (stdlib-only Python CLI) should verify `receipt_sha256` byte-for-byte, reject `eligible_for_tally !== true`, reject obvious PII patterns (email addresses / phone numbers in `reader_note`), deduplicate by `receipt_sha256`, and emit a deterministic tally JSON report.
4. **Onboarding & homonym clarity:**
   - Multiple `#2` lanes standardized on root `PORTFOLIO.md`. Adding a public-safe `PORTFOLIO.md` (zero local machine paths, zero private dir details) clarifies `thisisntjon/thevillage1` (Lanternhold & Book Studio, MIT) vs sister/homonym projects.

## Assumption Candidates
- **A1:** Live browser `fixture_sha256` (WebCrypto + pure-JS fallback) matches `static-data/manifest.json` SHA-256 byte-for-byte without modifying any `blind-ballot.v1` JSON fixture.
- **A2:** Upgraded `blind-ballot-widget.{js,css}` keeps `0` CSP violations, `0` `.style` mutations, `fantasy.html + CSS <= 72,000 B`, and full compatibility with both `lanternhold` and `the-village-3d` ballots.
- **A3:** `ballot_tally.py` cleanly separates valid blind receipts from tampered, revealed-before-vote, duplicate, or PII-bearing receipts with 100% deterministic JSON output.
