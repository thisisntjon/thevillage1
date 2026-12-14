# Phase 3 Investigation: Repo Disambiguation, Clean-History MIT Release & Wave-2B Scope

Date: 2026-12-12  
Scope: `thisisntjon/thevillage1` git history, `BOOKSIM-01` homonym collision, `BIZ` grant readiness, 29 unmounted `astro-pack-manifest.json` assets

## Verified Findings
1. **Live Homonym Collision Hazard (`PROG-04` vs `BOOKSIM-01`):**
   - `thisisntjon/thevillage1` (GitHub remote, `PRIVATE`, MIT locally) is **Lanternhold & Book Studio** (`wave2/static-pillar3` @ `a987212`, `+11` unpushed over `origin/main` `40de4b8`).
   - An unrelated local Godot/MoE repo (`BOOKSIM-01`, Apache-2.0, `5889408`) shares the folder basename `thevillage1` on the same machine and requested creating a GitHub remote named `thevillage1`. Sister lane `VIL` also referenced `thevillage1` assuming `BOOKSIM-01`.
   - Ownership map disambiguation MUST land before either repo pushes to GitHub.
2. **Exact Git History Audit (`git log --all --stat -- '*.webp'`):**
   - Exactly **1 commit** (`e4ab6bd`, `2026-12-09`) added the 4 legacy `LICENSE UNKNOWN` `.webp` files (`last-ferry/fantasy-quay.webp`, `last-ferry/harbor.webp`, `social-deduction-lab/story_art/ferry.webp`, `social-deduction-lab/story_art/funeral.webp`; `1.65 MB` total), and `ad4a95f` (`2026-12-11`) deleted them from `HEAD`.
   - All pre-release commits (`e4ab6bd..a987212`) carried placeholder local author metadata.
   - `HEAD` (`a987212`) already has `0` `.webp` files, `0` tracked private files, `0` local drive paths across all `244` tracked files, root SPDX `MIT` `LICENSE`, and `export_static_site_bundle.py --verify` + `audit_static_web.py` wired into `.github/workflows/verify.yml`.
   - **Release strategy (requires Jon `[JON]` approval):** Either clean-mirror squashed/rewritten history (removing `.webp` blobs and normalizing author identity) to a public MIT repo + `v1.0.0` tag (unblocking `BIZ` grant citations), or keep private and push `wave2/static-pillar3` as-is.
3. **Wave-2B Unmounted Web Exhibits (`29/42` `astro-pack-manifest.json` files):**
   - Live `/sim/lanternhold/` (`PR #742`, `47,828 B` HTML+CSS) mounts `13/42` files.
   - The remaining `29` verified, CSP-clean files cover playable *The Last Ferry* + 5-plane animated Bracken Quay Cutaway + dual-reality Silas Checkpoint Split (`31,604 B` HTML+CSS raw, `1,014 B` gz loader) and the 100-Crossing Harbor Constellation + 4 morphing Soul Glyphs (`14,674 B` HTML+CSS raw).
   - Mounting these on a dedicated subroute (e.g. `/sim/lanternhold/ferry/` and `/sim/lanternhold/crossings/`) keeps every route well under the `72,000 B` HTML+CSS headroom budget without bloating `/sim/lanternhold/`.

## Assumption Candidates
- **A6:** Removing pre-`ad4a95f` `.webp` blobs via clean mirror or history filter leaves all `225` Python tests, `22` Node tests, `19/19` static fixtures, and `verify.yml` green on Ubuntu + Windows.
- **A7:** Mounting the remaining 29 assets on dedicated subroutes preserves `<= 72,000 B` HTML+CSS and `<= 8,600 B` gz initial JS per route.
