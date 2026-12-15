# Third-Party Notices, Licensing, and Asset Audit

**Audit date:** 2026-12-15  
**Scope:** `thisisntjon/thevillage1` (Lanternhold & Book Studio)

## 1. Repository License Status

- **Root `LICENSE` file:** Committed at repository root under standard SPDX **MIT** (`Copyright (c) 2026 Jonathan Simone`).
- **Local workspace boundary:** `/book-projects/` is excluded via `.gitignore` and reserved for local untracked user manuscripts and drafts. Nothing from `/book-projects/` is tracked in git, published, or referenced in static web exports or receipts.

## 2. Runtime and Optional Dependencies

| Component | Version / Scope | License | Shipped in Web Bundle? |
| --- | --- | --- | --- |
| Python standard library | Python 3.11 baseline | PSF-2.0 | No (build/test/local server only) |
| Node.js standard library | Node 22 baseline (zero `npm` packages) | MIT | No (CLI/test only) |
| `pygame-ce` (`requirements-test.txt`) | `2.5.8` (optional native viewer & full Night Ledger tests) | **LGPL-2.1** (`GNU Library or Lesser General Public License v2.1`, verified via installed package metadata) | No |
| `scikit-learn` (`social-deduction-lab/study_village.py`) | `1.9.1` locally (optional offline classifier; not pinned in `requirements-test.txt` and not required by CI or web runtime) | **BSD-3-Clause** (verified via `scikit_learn-1.9.1.dist-info/licenses/COPYING`) | No |
| OpenAI Responses API (`last-ferry/server.py`) | Optional localhost-only live NPC mode (`OPENAI_API_KEY`) | Proprietary external API | **No** - disabled in static web bundles; never exposed publicly |

## 3. Web Typography

- CSS files (`last-ferry/styles.css`, `last-ferry/fantasy.css`, `last-ferry/emotions-100.css`) specify local/system font fallback stacks (`"Instrument Serif"`, `"Baskervville"`, `"DM Sans"`, `"IBM Plex Mono"` falling back to `Georgia`, `Segoe UI`, `Consolas`, `serif`/`sans-serif`/`monospace`).
- **Zero font binaries and zero external font CDN links** are bundled or requested.

## 4. Visual and Media Asset Audit

### Shipped Static Web Heroes (Original Vector Artwork)

All shipped static web hero backgrounds use original, CSP-safe SVG illustrations authored in-repository (zero inline `<style>`, zero `<script>`, zero external references):

| File | Origin | Status |
| --- | --- | --- |
| `last-ferry/harbor-hero.svg` | Original vector art authored in repo (10,137 B) | Clear (MIT, public static web ready) |
| `last-ferry/lanternhold-hero.svg` | Original vector art authored in repo (5,971 B) | Clear (MIT, public static web ready) |

### Removed Legacy AI-Generated `.webp` Assets

The four prototyping `.webp` assets (`last-ferry/harbor.webp`, `last-ferry/fantasy-quay.webp`, `social-deduction-lab/story_art/ferry.webp`, `social-deduction-lab/story_art/funeral.webp`) had undocumented generator licensing (`LICENSE UNKNOWN`) and were **purged from the clean-history `v1.0.0` release** (`0` `.webp` blobs across all reachable commits; 1.65 MB removed). `last-ferry/` uses original SVG heroes (`harbor-hero.svg`, `lanternhold-hero.svg`) and `social-deduction-lab/story_theatre.html` uses pure CSS gradients.

### Code-Generated Research Plots and Replays (Local Study Artifacts)

Generated directly by repository Python scripts (`social-deduction-lab/`):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `social-deduction-lab/results/lanternhold-1000-curve.png` | 76,220 | `3280ed3b9458ff31ee0692eec72dc1055d50c8a7fb9b4d878821dbbb05762859` |
| `social-deduction-lab/results/debate-room.png` | 93,656 | `54424d560e8f1ceaf9c6894cf5d847999ffb46860814d80109aa97cf9ce5d75a` |
| `social-deduction-lab/results/fear-view.png` | 148,555 | `ecd2485e2f019e9565e0cc8d29f0004135fc62edd65f1258fd0f96135e0d23c5` |
| `social-deduction-lab/results/hugo-replay.gif` | 2,248,811 | `eea87e353e8441d3f1f977c11972d4f9d414f4f5221f9767a895801ce3791cbf` |
