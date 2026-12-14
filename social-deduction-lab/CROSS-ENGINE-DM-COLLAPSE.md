# Cross-Engine Empirical Note: Held-Out DM Policy Collapse

**Date:** `2026-12-12`  
**Scope:** Independent negative findings from two disjoint Pillar 3 narrative-simulation engines (`thisisntjon/thevillage1` Lanternhold vs. `thisisntjon/thevillage2` The Village 3D), compared strictly via public SHA-256 receipts with zero shared simulation code.

## 1. Summary Finding

Two independently built narrative-simulation engines — using different programming languages (`Python 3.11` vs. `Godot 4.7.2 / GDScript 2.0`), different policy learners (tabular online policy gradient with `tanh` saturation vs. 16-feature int64 Bellman DM), different world rules, and different evaluation rubrics — converged on the **same structural failure mode**:

> Optimizing a deterministic drama-manager or ensemble policy against a scalar craft/pacing objective improves in-distribution rubric scores while **collapsing held-out action/ending diversity to a single rigid pattern**, and surgical single-step DM interventions fail to overcome greedy policy saturation.

## 2. Side-by-Side Receipt Comparison

| Dimension | Lanternhold (`thisisntjon/thevillage1`) | The Village 3D (`thisisntjon/thevillage2`) |
| --- | --- | --- |
| **Runtime & Learner** | Python 3.11 stdlib; 4-actor tabular policy (`story_training.py:76-114`, `2.5 * tanh(w / 2.5)` + greedy `argmax`) | Godot 4.7.2 int64 `WorldDmPolicy` (16-feature Bellman DM, policy prefix `1af33a026a48`) |
| **In-Distribution / Scalar Lift** | World 17 craft `1.83 -> 4.00 / 4.00`; held-out ferry craft `2.2813 -> 3.9688 / 4.00` | Sealed holdout (`N = 80`) single-shot **`+1.954`** vs. `hold_back` (`CI [+1.080, +2.889]`), **`+3.104`** vs. `random_legal`, `0` breaches (**GO**) |
| **Held-Out Collapse Finding** | **`32 / 32 keep`** on held-out ferry (`{keep: 17, risk: 1, third: 14}` before rehearsal -> `32/32 keep` after `1,000` rehearsals; `0.00` bits entropy) | **`80 / 80` rigid cadence** (`{festival_lull: 80, storm_gather: 80}` on all `80` sealed holdout seeds; `dm_holdout_action_collapse`) |
| **Secondary Negative Control** | **`0 / 64` `leaf-v1` DM nudge null**: `13` invitations offered (`2` fresh, `11` rehearsed), `13/13` passed, `0` answer/line/ending shifts | **`k=2` policy search NO-GO**: equal-budget `k=2` search scored **`-0.078`** vs. random `k=2` (`CI [-1.588, +1.456]`; `dm_k2_proposal_search_nogo`) |
| **Lexical / Human Validation Limit** | `101` unique spoken lines across `12,000` moves (`97/101` by rehearsal `200`); `0` human reader ballots | `0` human reader ballots on `/sim/the-village/` shared `BlindBallot.astro` |
| **Pinned Public Receipt (SHA-256)** | `last-ferry/static-data/study_summary.json` (`45e6aec567970be75db78d7c04fb7e671ec1143526e66eb5caa5245e68782244`); `lanternhold-1000-study.json` (`fa9041bf9263ef94...`) | `/sim/the-village/veritas_summary.json` (`51f2d061ad2348000ad92e42f3eedf707768befae48973224c3b043ee840642e`) |

## 3. Shared Mechanistic Explanation

1. **Scalar Rubric Saturation Dominates Scenario Variance:** In Lanternhold, `1,000` rehearsals push move-context weights into `tanh` saturation (`±2.5`), drowning scenario-specific base scores under deterministic `argmax`. In The Village 3D, a 16-feature linear Bellman value function finds one globally dominant two-step pacing macro (`festival_lull -> storm_gather`) that scores `+1.954` on average across seeds, making per-seed branching unnecessary to clear the scalar gate.
2. **High Craft Score != Narrative Diversity or Generalization:** Both engines prove that automated craft/pacing scores can rise cleanly (`3.97 / 4.00` and `+1.954` with `0` invariant breaches) while silently collapsing behavioral entropy to zero on unseen seeds.
3. **Why Both Negative Controls Matter:** Without explicit diversity/entropy reporting and fail-closed secondary checks (`0/64` `leaf-v1`, `k=2` `-0.078`), both engines would have appeared unilaterally "solved" on headline scalar metrics alone.

## 4. Falsifiable Follow-Up Gates (Uncoupled)

- **Lanternhold (Phase 4, gated on hold lift):** Test L2 weight decay / capped transfer gain (`<= 1.0`) and expanded role-card pools across `8` unseen world seeds (`256` episodes, `<=10 min` CPU, `$0`); pass gate requires held-out ending entropy `> 0` bits and `--verify` determinism without losing `source-v1` factual precision.
- **Shared Human Evaluation (`BlindBallot.astro`):** Collect zero-PII `blind-ballot-receipt.v1` tallies across both `/sim/lanternhold/` and `/sim/the-village/` via `ballot_tally.py` so human judgment audits scalar craft scores directly.
