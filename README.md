# Lanternhold Story Sandbox

Lanternhold is a local fantasy story theatre. Four performers receive a three-act brief, private knowledge and competing obligations. Rehearsals teach them acting habits and facts about their world. You can switch between the fresh and practiced casts on the same scene and follow a choice back to the person who made it possible.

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
| [last-ferry/](last-ferry/) | Browser rehearsal hall, local server, original Bracken Quay simulator and restartable director checkpoints |
| [social-deduction-lab/](social-deduction-lab/) | The ensemble, world generator, rehearsal engine, Night Ledger research, tests and study runners |
| [Master plan](last-ferry/LANTERNHOLD-MASTER-PLAN.md) | Product vision, milestones and the independent relationship with Neon's Living Village |
| [1,000-rehearsal analysis](last-ferry/LANTERNHOLD-SWEEP.md) | Findings, methods, controls and links to the practice transcripts |
| [Giving Theo the floor](last-ferry/LEAF-NUDGE.md) | A matched experiment with the silver-map director, including seed-by-seed outcomes |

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
```

These checks validate the web entry point, the 100 archived ferry variants, the independent 23:35 Silas continuations, and the 64 fantasy plus 32 held-out ferry performances reconstructed from the saved ensemble. GitHub Actions runs them on Linux and Windows. [CI workflow](.github/workflows/verify.yml)
