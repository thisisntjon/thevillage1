# Investigation Synthesis — Lanternhold & Book Studio Multi-Phase Upgrade

Date: 2026-12-12  
Triage Depth: **Standard** (multi-component deterministic sim + shared browser widget + cross-lane coordination, bounded blast radius in local repo)

## Cross-Angle Picture
1. **Immediate Unblocked Bottleneck (Phase 1 — Executable Today):**
   - Live `/sim/lanternhold/` (`PR #742`) is shipped and under `MAINTENANCE / HARD HOLD` (no site edits, no pushes, no new rehearsal studies during Lanes 1–2).
   - Inside `thisisntjon/thevillage1`, the highest-ROI unblocked gap is **end-to-end human ballot verifiability & onboarding**: `0` human ballots exist, `BlindBallot.astro` shows static SHA-256 strings without client-side WebCrypto verification or strict zero-PII copyable receipt validation, and the repo lacks a root `PORTFOLIO.md`.
   - **Key technical insight from Phase 1 research:** Existing `choice.reveal.sha256` digests hash internal Python payloads (including `world_seed` and `None` vs `""`), so live WebCrypto verification should hash **exact fetched fixture bytes (`fixture_sha256`)** + **canonical sorted-key receipt JSON (`receipt_sha256`)**, leaving all existing `blind-ballot.v1` JSON fixtures (`13/13` live `SHA256SUMS.txt` parity) 100% intact and backwards-compatible with `the-village-3d` (`PR #743`).
2. **Cross-Pillar Synergies (Phase 2 — Mostly `[AUTO]`):**
   - Sister lane `VIL` (`thevillage2`) independently reproduced **held-out DM policy collapse** (`80/80` vs our `32/32`), creating a strong joint negative-finding paper/note.
   - `FLUID-A12` (`fluid-seal v0.2.0`), `PROG-01` (`ssr-verify`), and `PROG-06` (`bitemporal-schema.v1`) offer ready shared verification primitives.
3. **External Credibility & Collision Gates (Phase 3 — `[JON]`-Gated):**
   - Separate local project `BOOKSIM-01` and sister repo `VIL` created an imminent naming/remote collision with `thisisntjon/thevillage1` (disambiguated in ownership records).
   - Grant packets require public GitHub receipts; the remote was previously private and `11` commits behind (`40de4b8` vs `a987212`), with `4` legacy `.webp` blobs in initial commit `e4ab6bd` and placeholder local author metadata.
   - `29/42` verified CSP-clean web assets (playable Ferry + Quay Cutaway/Silas Split + 100-Crossings Constellation) are ready for a dedicated Wave-2B subroute decision.
4. **Scientific Ceiling Attack (Phase 4 — Post-Hold & Local Compute):**
   - Root cause of `32/32` held-out ferry collapse is pinned to `story_training.py:85-89` (`2.5 * tanh(learned / 2.5)` saturation + deterministic `argmax` over 6 boolean flags).
   - Breaking the `101`-line template ceiling at `$0` API cost requires adding a localhost-only OpenAI-compatible `--base-url` to `last-ferry/server.py` (strictly disabled in static web bundles) once `SQ` (`:4000`) or local Ollama is available.

## Verdict on Original Hypothesis
- **Hypothesis:** Combining cross-team observations from `#1`/`#2` into a phased upgrade plan can materially strengthen *Lanternhold & Book Studio* without violating active Lanes 1–2 or the `outbox` HARD HOLD.
- **Verdict: Confirmed & refined.** Phase 1 delivers verifiable WebCrypto + zero-PII human ballot receipts (`blind-ballot-receipt.v1`), an offline integrity/tally verifier CLI (`ballot_tally.py`), automated Node + Python tests, and root `PORTFOLIO.md` strictly inside `thisisntjon/thevillage1` (`0` site edits, `0` pushes, `0` new rehearsal runs, `0` `blind-ballot.v1` JSON breaks), while gating Phases 2–4 cleanly on their respective cross-lane and `[JON]` approvals.

## Conflicts & Guardrails
- **Hard Privacy Hold:** Local untracked private dir remains strictly `.gitignore`d (`0` tracked, `0` mentions in public docs/fixtures/receipts).
- **Hard Maintenance Hold:** Phases 3 & 4 explicitly hold pushes, site mounts, and new rehearsal studies until unlocked.
