# Astro Drop-In Integration Pack for `/sim/lanternhold/`

**Date:** 2026-12-15  
**Target route:** `/sim/lanternhold/` (Wave 2, Pillar 3: Deterministic & Epistemic Simulation + Verified Memory)  
**Source repo:** `https://github.com/thisisntjon/thevillage1` (public `MIT` license, `v1.0.0` @ `0d29575`, `THIRD_PARTY_NOTICES.md`)  
**Current live mount:** `13` core assets live on `simoneresearch.com/sim/lanternhold/` (`PR #742`); upgraded WebCrypto `blind-ballot-widget.{js,css}` and `29` playable Ferry / Quay Cutaway / Silas Fork / 100-Crossings assets are staged here for the Wave-2B subroute PR (`/sim/lanternhold/ferry/` and `/sim/lanternhold/crossings/`).

## 1. Public-Safe Asset Allowlist

Copy only the files listed in `last-ferry/static-data/astro-pack-manifest.json` into `public/sim/lanternhold/`. Never copy `server.py`, `*.cjs`, `test_*`, `experiments/`, or any local private folder.

Verified static CSP header:
`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'`

## 2. Reusable Components Ready for Astro

1. **Animated Bracken Quay Cutaway & Split-Reality Fork (`quay-stage.js` + `quay-stage.css`):**
   - Renders a 5-plane illustrated SVG harbor cutaway with bobbing ferry buoyancy, multi-layer animated waves, rising funnel smoke, illustrated traveler silhouettes, real vector prop icons (medicine vial, wax-sealed envelope, brass pump pin, iron key), `<animateMotion>` parcel handoff beads, volumetric Loading Shed acoustic soundwaves + 3-bar meter, and crimson sightline barrier.
   - Tracks `FerryEngine` live via `ferry:state` events and includes a 5th **Split: Silence vs Signal** dual-universe Silas checkpoint view branching from identical parent SHA-256 `24746a78ea31489c`.
2. **100-Crossing Harbor Constellation & Morphing Soul Glyphs (`emotions-100.js` + `emotions-100.css`):**
   - Plots all 100 deterministic personality trials as clickable micro-ferry vector glyphs with live outcome/trait filter pills (`Key crosses`, `Key stays ashore`, `Signal lantern lit`, `Only 2 aboard`, `Silas empathy 70+`, `Editorial picks`) and 4 smoothly morphing 4-axis (`Empathy / Anxiety / Resolve / Humor`) traveler Soul Glyphs.
3. **Lanternhold & Book Studio Illustrated Exhibits (`lanternhold-visuals.js` + `lanternhold-visuals.css`):**
   - **Silver-Map Council Table (`data-silver-map-stage`):** Toggles Fresh (0) vs Rehearsed (1,000) with an animated gold memory thread etching the second road and Rowan's shield-to-boots swap.
   - **1,000-Rehearsal Trajectory Curve (`data-rehearsal-curve`):** Interactive 9-milestone SVG chart (`static-data/lanternhold-curve.json`) highlighting the Rehearsal-200 `97/101` unique-line ceiling alongside score convergence.
   - **Book Studio 35mm Projection Booth Cutaway (`data-booth-cutaway`):** Animated spinning reels, flickering projector beam, 3 pulsing thimble-tap soundwaves, and downstairs floor barrier isolating Jo in *The Room on Track Two*.
4. **Shared `blind-ballot.v1` Browser Widget with WebCrypto SHA-256 & Wax-Seal Reveal (`blind-ballot-widget.js` + `blind-ballot-widget.css`):**
   - Zero-dependency ES module serving both `lanternhold` (4-reply Silver-Map Readthrough, 2-arm Fresh vs Rehearsed) and `the-village` (`thevillage2`) ballots with live WebCrypto SHA-256 fixture verification (plus pure-JS SHA-256 fallback), strict zero-PII copy/download `blind-ballot-receipt.v1` export (`ballot_tally.py` compatible), an animated SVG wax-seal crack reveal, and color-coded SHA-256 provenance bar.
5. **Honest Evidence & Ablation SVG Strip (`evidence-strip.js` + `evidence-strip.css`):**
   - Driven live from `static-data/study_summary.json` (Night Ledger `134` vs `0` epistemic ablation, `101`-line ceiling, `215` legacy false-credit replies, `0/64` `leaf-v1` null effect, `32/32` held-out ferry collapse, and borrowed-lore causal funnel).
6. **Lazy Loader (`ferry-loader.js`, `< 1.1 KB` gzip):**
   - Keeps initial page JS well under `8,600 B` gzip and loads the full Ferry + Quay Cutaway bundle (`engine.js`, `variants.js`, `quay-stage.js`, `app.js`, `trials.js`) or Lanternhold stage (`fantasy-stage.js`) on click or viewport intersection.
7. **Editorial Vector Hero Illustrations (`harbor-hero.svg`, `lanternhold-hero.svg`):**
   - Zero-raster, strict-CSP multi-plane woodcut/gouache SVG backdrops replacing all deleted legacy `.webp` files.

## 3. Pre-Vetted `ROUTES.md`-Clean Copy Blocks

All copy below obeys `ROUTES.md` Section 3 (date-only `2026-12-11`, zero clock times, zero em dashes, zero `text-transform: uppercase`, zero decorative arrows in `<a>` tags, zero local machine paths).

### `/sim/lanternhold/` Intro Copy
> Lanternhold tests whether characters with private memories, limited sightlines, and competing motives produce traceable, counterfactual choices under bounded dungeon-master cues. Play The Last Ferry live in the browser with an interactive quay cutaway and epistemic sightlines, fork the Silas checkpoint across three arms from identical parent bytes, vote blind on Silver-Map replies using the shared `blind-ballot.v1` widget, and inspect the negative results alongside the causal ablations.

### `/work/` Card Summary
> **Lanternhold & Book Studio** (`2026-12-11`): Deterministic narrative-simulation testbed with live browser quay cutaway, epistemic sightline inspector, `blind-ballot.v1` reader readthroughs, and SHA-256 verified ablations (`134` vs `0` memory shifts, `252` borrowed-lore flips, `101`-line ceiling, `0/64` `leaf-v1` null result).

### `/evidence/` Ledger Entry
> **Lanternhold & The Last Ferry (`2026-12-15`)**: Verified deterministic multi-agent simulation archive (`233` Python tests, `24` Node tests, `100` ferry variants, `6` fresh-process Silas checkpoint replays, `1,000` fantasy rehearsals, `21` `ssr-verify` static bundle files, `3/3` `fluid-seal` behavioral knockouts). Reports positive causal ablations (`134` vs `0` Night Ledger memory shifts; `252` endings flipped by removing one borrowed fact) beside negative findings (`101` unique spoken lines, `215` false-credit replies, `0/64` `leaf-v1` DM changes, `32/32` held-out ferry collapse, `0` human ballots).

### `/hire/` Proof Bullet
> Built a zero-dependency deterministic narrative simulation and browser evaluation bench (`thisisntjon/thevillage1`, MIT) featuring strict epistemic isolation, cross-process SHA-256 checkpoint forking, CSP-clean interactive SVG cutaway instrumentation, and published negative controls (`0/64` DM nudge null effect, `32/32` transfer collapse).

### `llms.txt` Entry
> - `/sim/lanternhold/`: Browser-playable Last Ferry simulation with live architectural quay cutaway and epistemic sightlines, static Lanternhold 0-vs-1,000 rehearsal fixtures, shared `blind-ballot.v1` readthroughs, fictional Book Studio sample (The Room on Track Two), and `study_summary.json` receipt (`2026-12-11`).
