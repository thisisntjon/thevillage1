# PORTFOLIO.md — Lanternhold & Book Studio (`thisisntjon/thevillage1`)

**Project ID:** `PROG-04` (`05-lanternhold`, Wave 2, Pillar 3)  
**Repository:** `https://github.com/thisisntjon/thevillage1` (**PUBLIC**, SPDX `MIT`, `main @ 0d29575`, tag `v1.0.0`)  
**Hosted CI Status:** **RED on `v1.0.0`** (`49193588442` / `49193591241`, `232/233` Python pass; cross-OS CRLF + `policyDigest` ULP fix identified, awaiting `v1.0.1` approval)  
**Live Exhibit:** `https://simoneresearch.com/sim/lanternhold/` (`PR #742`, `13` LF SHA-256 assets + shared `BlindBallot.astro`; WebCrypto ballot upgrade, GitHub repo link, and `/ferry/` + `/crossings/` subroutes pending Step 2 PR)  
**Last Updated:** `2026-12-15`

> **Identity & Homonym Notice:** This repository (`thisisntjon/thevillage1`) is the **Python 3.11 + Node 22 Lanternhold, The Last Ferry, Night Ledger & Book Studio** testbed. Do not confuse it with sister Godot repos `thisisntjon/thevillage2` (*The Village 3D*, `VIL-069`), `thisisntjon/thevillage3` (*Hearsay*, `HEAR-01`), or the separate local Godot/MoE `BOOKSIM-01` project. Any untracked local private manuscript workspace stays strictly excluded via `.gitignore` (`0` tracked files, `0` public fixture mentions).

---

## 1. Module Map (Fast AI Onboarding)

| Module | Owned Files | Purpose & Test Gate |
| --- | --- | --- |
| **M1: Simulation & Ablation Lab** | `social-deduction-lab/{story_engine,story_training,fantasy_world,fantasy_rehearsal,fantasy_study,leaf_nudge_study,silver_map_readthrough,village,isolated_replay}.py` | Deterministic 4-actor Lanternhold rehearsals (`0..1,000`), `source-v1` epistemic replies, `leaf-v1` DM null study, Night Ledger memory ablation (`python -B -m unittest discover -q`). |
| **M2: Book Studio Continuity** | `social-deduction-lab/book_{intake,sim,studio,director,snitch,continuity,pair_study}.py`, `bitemporal_adapter.py`, `examples/book-studio/book.json` | Witness-scoped scene continuity, earshot isolation, timed departures, fail-closed `book_snitch.py`, and stdlib `ssr-core-v1` SQLite WAL+FTS5 bi-temporal adapter verified on fictional public sample *The Room on Track Two*. |
| **M3: Ferry Sandbox & Static Web Pack** | `last-ferry/{engine,variants,quay-stage,emotions-100,lanternhold-visuals,evidence-strip,blind-ballot-widget,ferry-loader}.{js,css}`, `social-deduction-lab/{export_static_site_bundle,audit_static_web,ballot_tally,fluid_seal_adapter}.py` | Playable *The Last Ferry* (`100` personality variants + `silas-2335` 6-process checkpoint fork), `100`-Crossing Harbor Constellation, shared `blind-ballot.v1` widget, strict-CSP + `ssr-verify v1.1.1` static exporter (`21` files incl. `datapackage.json` & `SHA256SUMS.txt`), `fluid-seal` behavioral check (`FM-001/002/004`), and offline ballot tally CLI. |
| **M4: Phased Roadmap & Cross-Engine Notes** | `workflow/PLAN.md`, `workflow/research/*.md`, `social-deduction-lab/CROSS-ENGINE-DM-COLLAPSE.md`, `ASTRO-INTEGRATION-PACK.md` | Living phased plan, assumption registry, research findings, cross-engine DM collapse note (Lanternhold vs. The Village 3D), and drop-in site integration guide. |

---

## 2. Verified Empirical Record (Positive Ablations & Negative Findings)

All numbers below are backed by deterministic replay scripts and pinned JSON receipts (`last-ferry/static-data/study_summary.json`):

| Finding | Measured Result | Control / Negative Limit | Verification Command |
| --- | --- | --- | --- |
| **Night Ledger Memory Ablation** | `134 / 173` (`77.5%`) breakfast choices changed when clearing actor's cited hall memory | `0 / 173` (`0.0%`) changed when clearing peers' memories | `python -B -m unittest discover -q` |
| **Borrowed-Lore Causal Impact** | `252 / 1,000` endings flipped by removing 1 borrowed fact (`0` continuity errors across `1,106` borrowed lines) | `4` non-bargain facts flipped `0` endings | `social-deduction-lab/results/lanternhold-1000-sweep.json` |
| **Silver-Map Notebook Lift** | Learned notebooks lifted two-road compromises from `1 / 32` (craft-only) to `13 / 32` | `101`-line ceiling (`97/101` by rehearsal `200`; `8` lines across `2,219` answers) | `python -B fantasy_study.py --verify` |
| **Held-Out Ferry Generalization** | Craft rose `2.2813 -> 3.9688 / 4.00` on `32` held-out takes | **Negative:** endings collapsed `{keep:17, risk:1, third:14} -> 32/32 keep` | `python -B fantasy_study.py --verify` |
| **`leaf-v1` DM Nudge Study** | `13` invitations offered (`2` fresh, `11` rehearsed) | **Negative:** `0 / 64` matched pairs changed answers, lines, or endings (`13/13` passed) | `python -B leaf_nudge_study.py --verify` |
| **Legacy False-Credit Bug** | Fixed in `source-v1` (`silver-map-readthrough-w17` blind ballot) | **Negative:** `215` generic chalk-sign lines earned false answer credit under legacy rules | `last-ferry/static-data/silver-map-blind-ballot.json` |
| **Last Ferry 100 Variants & Silas Fork** | `91` distinct transcripts, `41` distinct endings; `6/6` fresh-process Silas replays (`24746a78ea31489c`) | `0` human reader ballots logged yet (`4.0/4` craft heuristic unvalidated) | `node run-variants.cjs --check` & `node silas-fork.cjs verify` |

---

## 3. Standard Verification Commands

```powershell
# Last Ferry + Silas fork + local server checks
cd last-ferry
node --test
node run-variants.cjs --check
node silas-fork.cjs verify
python -B -m unittest test_server

# Lanternhold + Book Studio + Static CSP/Privacy/Fixture + Ballot Tally gates
cd ..\social-deduction-lab
python -B -m unittest discover -q
python -B fantasy_study.py --verify
python -B leaf_nudge_study.py --verify
python -B export_static_site_bundle.py --verify
python -B audit_static_web.py
python -B fluid_seal_adapter.py --verify
```

---

## 4. Hard Engineering & Privacy Invariants

1. **Zero Private-Manuscript Leakage:** Local untracked user drafts stay excluded in `.gitignore` (`git ls-files book-projects` must stay empty; `audit_static_web.py` hard-fails on any tracked private file or static-bundle mention).
2. **Strict Static CSP:** Shipped web files enforce `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'` with `0` inline `<script>`/`<style>`, `0` `.style` mutations, `0` external URLs, `0` `text-transform: uppercase`, `0` em dashes, and date-only (`YYYY-MM-DD`) receipts.
3. **Zero Unlicensed Rasters:** All 4 legacy `.webp` files are purged from clean-history `main` (`0` `.webp` objects across all reachable commits, `legacy_webp_count = 0`); hero art uses original CSP-safe SVGs (`harbor-hero.svg`, `lanternhold-hero.svg`).
4. **No Public API Proxy:** `last-ferry/server.py` stays localhost-only (`127.0.0.1`) and is never shipped in `astro-pack-manifest.json`.
5. **Local Quality Gate Counts (on `0d29575`):** `233` Python unit tests, `24` Node tests, `4` localhost server tests, `100` ferry variants, `6` fresh-process Silas replays, `64+32` `fantasy_study`, `64` matched `leaf_nudge` pairs, `21/21` deterministic static bundle files (`datapackage.json` + `SHA256SUMS.txt`), `3/3` `fluid-seal` knockouts, and `audit_static_web.py` PASS. Hosted Linux+Windows CI currently fails `1/233` Python tests due to local CRLF hashes in `results/*.json` and `libm` ULP float drift in `practice.policyDigest` (zero-weakening fix planned in `workflow/PLAN.md` Phase 3).
