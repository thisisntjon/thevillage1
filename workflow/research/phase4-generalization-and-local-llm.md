# Phase 4 Investigation: Generalization Sweep & $0 Local-LLM Lexical Ceiling Ablation

Date: 2026-12-12  
Scope: `social-deduction-lab/{story_training.py,fantasy_rehearsal.py,fantasy_study.py,story_engine.py}`, `last-ferry/server.py`, `SQ` (`:4000` local inference)

## Codebase Root-Cause Findings (Verified Directly)
1. **Why Held-Out Ferry Collapses `32/32` to `keep` (`story_training.py:76-114`):**
   - `Take.choose` scores legal offers over only 6 boolean context flags (`open_question`, `evidence_public`, `help_public`, `asked_owner`, `final_scene`, `owner`) × `move`, applying `option["score"] + 2.5 * tanh(learned / 2.5)` and selecting via **deterministic greedy `argmax`** during evaluation (`exploration is None`).
   - Across `1,000` rehearsals on World 17, policy weights saturate (`tanh -> ±1.0`, shifting move scores by `±2.5`), overwhelming scenario-specific base scores (`option["score"]`) on the unseen `HELD_OUT` ferry premise and collapsing endings `{keep:17, risk:1, third:14} -> 32/32 keep` (0 bits entropy).
   - **Falsifiable CPU experiment (held until `outbox` HARD HOLD lifts; `<=10 min` CPU, `$0` API):** Run an 8-unseen-world × 32-take (`256` episodes) dev sweep comparing baseline saturated tabular weights against (a) L2 weight decay / capped transfer gain (`<= 1.0` instead of `2.5`), (b) expanded role-card pools, and (c) calibrated temperature/entropy checks—measuring whether held-out ending entropy rises `> 0` bits and unique lines exceed `101` without degrading `source-v1` factual precision or breaking `--verify` determinism.
2. **Why Spoken Dialogue Plateaus at `101` Lines (`last-ferry/server.py:128-194`):**
   - All archived Lanternhold studies use deterministic template rendering (`101` unique spoken lines across `12,000` moves; `8` answer lines across `2,219` replies).
   - Meanwhile `last-ferry/server.py` already implements a strict JSON-schema structured-output actor loop (`choose_action`), but hardcodes `http.client.HTTPSConnection("api.openai.com", ...)` and requires paid `OPENAI_API_KEY`.
   - **Falsifiable `$0` local-LLM ablation (gated on `SQ` `:4000` or local Ollama availability):** Add an optional localhost-only `--base-url` (`127.0.0.1` loopback allowlist only, strictly disabled in static web bundles!) to test local open-weight models (`gemma-4-e4b` / `mistral-nemo:12b`) strictly as **constrained dialogue renderers / action selectors under identical `source-v1` epistemic isolation**, then score template vs local-LLM transcripts blind in `BlindBallot.astro` with `CALIB-TRAP`-style anti-slop checks.

## Assumption Candidates
- **A8:** Reducing transfer saturation gain or adding L2 regularization in `story_training.py` breaks the `32/32` held-out collapse (`entropy > 0` bits) while preserving `source-v1` factual credit and byte-exact replay.
- **A9:** Localhost-only open-weight LLM rendering (`$0` API) breaks the `101`-line lexical ceiling without introducing hallucinated facts outside `source-v1` witnessed disclosures (if hallucination rate `> 0%`, kill local-LLM dialogue or enforce strict post-generation citation filter).
