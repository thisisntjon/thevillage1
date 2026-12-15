# Lanternhold Story Sandbox & Book Studio

**License:** MIT ([LICENSE](LICENSE), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)) · **Live Exhibit:** [simoneresearch.com/sim/lanternhold/](https://simoneresearch.com/sim/lanternhold/) · **Portfolio Map:** [PORTFOLIO.md](PORTFOLIO.md)

Lanternhold is a deterministic, zero-dependency narrative-simulation and ablation testbed (Python 3.11 + Node.js 22). Four performers receive a three-act brief, private knowledge, and competing obligations. Rehearsals teach them acting habits and facts about their world. You can switch between fresh (0) and practiced (1,000) casts on the same scene, inspect witness-scoped disclosures, vote blind with SHA-256 verifiable receipts, and inspect negative controls beside positive causal ablations.

## Stage a book

Book Studio accepts a local manuscript and a scene packet for its own cast and locations. Rehearse alternative takes, select the one that becomes history, and export the chosen scenes as an editable Markdown draft. [Author workflow](BOOK-STUDIO.md) · [Original two-scene example](social-deduction-lab/examples/book-studio/book.json)

The supervised director can preview a scene with actor-specific knowledge, a continuity briefing and an independent replay check. [Director and audit commands](BOOK-STUDIO.md#brief-the-dm-and-check-a-rehearsal) · [Book Studio phases and acceptance criteria](last-ferry/LANTERNHOLD-MASTER-PLAN.md#book-studio-master-plan)

## Run the rehearsal hall

From the repository root, using Python 3.11:

```sh
python last-ferry/server.py
```

Open the [rehearsal hall](http://127.0.0.1:8731/) or try the [silver-map performance after 1,000 rehearsals](http://127.0.0.1:8731/fantasy.html?world=17&take=3&chapter=2&rehearsals=1000). Switch **Cast** between **Fresh** and **Rehearsed**. The browser experience runs on loopback with Python's standard library. Use `--port 8732` if the default port is occupied.

## Try the silver-map answer experiment

On take 14, Theo reads the mapwright's surviving instructions. When Inez is asked what the empty margin is for, she can name the duty a guide would take on and cite where she heard it. Step through the beats or follow the source on her answer. The `source-v1` performance uses the actor's assigned lore and disclosures heard in this take. Performers keep their rehearsed acting habits. [Play take 14](http://127.0.0.1:8731/fantasy.html?world=17&take=14&chapter=2&rehearsals=0&answers=source-v1)

The readthrough holds Theo's question and Inez's delivery choice fixed. Compare three experimental replies and the original chalk-sign reply from the archived rules. The original and one experimental reply both follow Theo's reading. In the other two continuations, the leaf is still folded in Inez's timeline. You can rate relevance and voice with the four condition labels hidden, reveal the evidence, and download your ballot from the browser. [Open the readthrough](http://127.0.0.1:8731/fantasy.html?world=17&take=14&chapter=2&rehearsals=0&answers=source-v1#silver-map)

## Project map

| Location | Contents |
| --- | --- |
| [last-ferry/](last-ferry/) | Playable Bracken Quay simulator (`engine.js`), animated SVG cutaway (`quay-stage.js`), `100`-Crossing Constellation (`emotions-100.js`), Lanternhold visuals, shared `blind-ballot.v1` WebCrypto widget, strict-CSP static fixtures (`static-data/datapackage.json`), and localhost-only server (`server.py`) |
| [social-deduction-lab/](social-deduction-lab/) | Ensemble rehearsal engine, Night Ledger ablation lab, Book Studio continuity & `book_snitch.py`, offline ballot tally (`ballot_tally.py`), `fluid-seal` behavioral adapter (`fluid_seal_adapter.py`), bi-temporal SQLite adapter (`bitemporal_adapter.py`), and static bundle exporter/auditor |
| [PORTFOLIO.md](PORTFOLIO.md) | Fast onboarding map, pinned empirical record (positive ablations + negative findings), and engineering invariants |
| [workflow/PLAN.md](workflow/PLAN.md) | Living phased plan, assumption registry (`A0`–`A9`), and current release/CI status |
| [Cross-engine DM collapse note](social-deduction-lab/CROSS-ENGINE-DM-COLLAPSE.md) | Receipt-cited comparison of Lanternhold `32/32` held-out collapse + `0/64` `leaf-v1` null vs. `thevillage2` `T092` `80/80` holdout collapse |
| [Astro integration pack](ASTRO-INTEGRATION-PACK.md) | Static allowlist, CSP header contract, and reusable Astro exhibit guide for `/sim/lanternhold/` |
| [Master plan](last-ferry/LANTERNHOLD-MASTER-PLAN.md) | Product vision, milestones, and independent relationship with sibling Village projects |
| [1,000-rehearsal analysis](last-ferry/LANTERNHOLD-SWEEP.md) | Findings, methods, controls, and links to practice transcripts |
| [Giving Theo the floor](last-ferry/LEAF-NUDGE.md) | Matched `64`-pair silver-map director experiment (`0` changes across `64` pairs) |

This repository is the development home for Lanternhold. Neon's Living Village and Story Foundry develop separately. The [historical integration investigation](last-ferry/LIVING-VILLAGE-INTEGRATION.md) records the earlier comparison.

## Verify the checkout

The CI baseline uses Python 3.11 and Node.js 22. Install the optional native viewer dependency to run its tests alongside the standard-library suites.

```sh
python -m pip install -r requirements-test.txt
cd last-ferry
node --test
node run-variants.cjs --check
node silas-fork.cjs verify
python -B -m unittest test_server
cd ../social-deduction-lab
python -B -m unittest discover -q
python -B fantasy_study.py --verify
python -B leaf_nudge_study.py --verify
python -B export_static_site_bundle.py --verify
python -B audit_static_web.py
python -B fluid_seal_adapter.py --verify
```

These checks validate `24` Node tests, `100` archived ferry variants, `6` fresh-process Silas checkpoint replays, `4` localhost server checks, `233` Python unit tests (including `ballot_tally.py` and `bitemporal_adapter.py`), `64` fantasy + `32` held-out ferry replays, `64` matched `leaf-v1` pairs, `21` deterministic static bundle files (`datapackage.json` + `SHA256SUMS.txt`), strict CSP/privacy/license gates, and `3/3` `fluid-seal` behavioral knockouts. GitHub Actions runs the full matrix on Linux and Windows ([CI workflow](.github/workflows/verify.yml)).
