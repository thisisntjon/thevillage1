# The Last Ferry

Four travelers have an hour to catch a ferry with three passenger places. Each brings something the other bank needs. As dungeon master, you can change what happens at the quay twice before the skipper casts off.

## Fantasy rehearsal hall

The master report covers the playable sandbox, the evidence from 1,000 rehearsals, and the independent roadmaps for Lanternhold and Neon's Living Village. [Project report and master plan](LANTERNHOLD-MASTER-PLAN.md)

Run `python server.py` from this directory and [open Lanternhold](http://127.0.0.1:8731/). Read the dungeon master's three-act brief, meet the four adventurers, and play their opening take. **Rehearse 8 takes** gives the company eight practice runs across two adventures in the same world. Switch casts to replay the same situation with their new acting habits and personal lore notebooks. **Production setup** lets you choose the adventure, take, world, and rehearsal count. [Scene-setting design and the 1,000-rehearsal study](FANTASY-REHEARSAL.md)

## Play

Open [index.html](index.html) in a browser and select **Play episode**, or use **Step** to watch one decision at a time. Select any traveler to see their goal, loyalty and memories. Opening a traveler’s details pauses playback.

The first episode uses seed `3`. Try it once with the travelers alone. Select **Replay seed**, switch on **Auto-nudge**, and play again. Open **Run history** to compare the endings. **New episode** changes the seed. A URL ending in `?seed=3` also opens that starting situation.

**Story trials** runs twelve seeds with and without the automatic dungeon master. Inspect a pair, read the scene logs, or open **Play this seed** to try your own intervention. The passenger count measures a change in outcome. To judge story quality, read both versions and ask which character’s choice you would retell.

## The 100-cast experiment

[Read the editorial picks and explore all 100 crossings](emotions-100.html). Variant 71 is the featured replay. Opening the game with `?variant=71` restores its original cast, emotional settings, local decision policy, and two scheduled cues. Select a traveler to see their empathy, anxiety, resolve, and humor.

Run `node run-variants.cjs --check` from this directory to replay the 100 casts and verify the [saved transcripts](experiments/emotions-100.json). The common scene and cue schedule isolate differences between casts. Learning a dungeon-master policy would require varying its interventions and collecting feedback on the resulting stories.

## Replay the 23:35 Silas fork

The [saved checkpoint](experiments/silas-2335.json) captures variant 71 immediately after scene seven. The ward lamp is lit, Silas is next to act, and the dungeon master has one intervention left. From the `last-ferry` directory, run the writer and verifier as separate Node commands.

```powershell
node silas-fork.cjs save
node silas-fork.cjs verify
```

The writer exits after saving the full world. The verifier opens the file and launches a fresh process for each continuation, then repeats them in reverse order. Silence leaves Silas aboard with the relief-store key at midnight. Opening the signal house leaves him ashore with the key. Fog is a control that reaches the same ending as silence. The signal-house transcript is checked against the original variant 71 archive.

Use `node silas-fork.cjs replay watch` to print the complete restored-and-finished state as JSON. The other arm names are `silence` and `fog`. All three commands accept a checkpoint file as their final argument. A save can be retried for an identical checkpoint. Use a new path for a different file.

## Fork other decision points

The Phase 1 research director can save any opening through scene eleven. Each branch inherits the same world and event history, applies one chosen move, and lets the travelers finish unaided. Residents keep their original five-minute turns. Silence costs zero points. The ward lamp, signal house, and fog each cost one point and zero turns.

Compare three futures of the [23:25 decision point](experiments/quay-2325.json) from the project directory.

```powershell
node director-cli.cjs compare experiments/quay-2325.json silence watch fog
```

To regenerate the example, capture the unaided opening with profile 7 and seed `dm-dev-07`. Change the seed, scene number, or question and use a different output path to explore another night.

```powershell
node director-cli.cjs capture experiments/quay-2325.json --seed dm-dev-07 --variant 7 --beat 5 --observer loader:loading-shed
node director-cli.cjs branch experiments/quay-2325.json watch
node director-cli.cjs observe experiments/quay-2325.json watch loader
```

`branch` gives the researcher the full timeline and a receipt with the eligible moves, point and slot costs, remaining budget, parent checkpoint, and ending. `observe` gives one participant's witnessed actions and attributed speech. The shed listener hears Silas describe the broken spare key. Only observers within sight of the rail see Eli hand his statement to Silas. Use `gangplank`, `loading-shed`, or `offstage` when registering a shore observer.

Add `--move 3:lamp` to a capture to light the ward lamp after scene three. Add `--question "Who will take responsibility for the key?"` to record a dramatic question. At departure an intervention is expired, and spending beyond the two-point budget is illegal. A rejected branch returns its receipt, no continuation, and exit code 2. See `node director-cli.cjs --help` for the command forms.

## Enable model-backed travelers

The browser version uses a seeded decision policy that weighs a traveler’s goals, loyalties, available information and remaining time. To have a language model choose actions and speak for the characters, set `OPENAI_API_KEY` in your local environment. From the project directory, run this with Python 3.9 or later.

```powershell
python server.py
```

Open [the local ferry game](http://127.0.0.1:8731/index.html) and check the agent mode underneath the travelers. You can set `OPENAI_MODEL` before starting the server to choose a Responses API model that supports structured output. The default is `gpt-6-luna`. Use `--port` to change the local port. [Model reference](https://developers.openai.com/api/docs/models/gpt-6-luna)

If the offline preview already occupies port 8731, start your model-enabled copy with `python server.py --port 8732` and open [the second ferry instance](http://127.0.0.1:8732/index.html).

Interactive model play sends the acting traveler’s context and legal moves to OpenAI once per turn, up to twelve decisions per completed episode. The model can select a move and supply a short line of dialogue. The engine applies the consequences and records what others heard. If the model connection fails, local agents finish the crossing. Story trials always run locally. Model replays can make different choices from the same opening.

## Inside the simulation

- [engine.js](engine.js) owns the turn order, passenger manifest, promises, cargo, memories and departure. Its immutable snapshots support repeatable local runs with the same seed and the same sequence of nudges.
- [app.js](app.js) drives the episode, cast inspection and browser-local history of the twelve most recent endings.
- [trials.js](trials.js) compares paired runs and identifies the first traveler whose action text diverges.
- [server.py](server.py) serves the game on loopback and keeps the optional API key on the server.

The MVP has one authored setting and a bounded set of moves. The sequence of decisions, exchanges and departures emerges during play. A character can stay behind while someone else carries their medicine, evidence or key across the river.

Run all simulation, checkpoint, and director regression checks with `node --test` in this directory.

<details>
<summary>Harbor artwork</summary>

[harbor-hero.svg](harbor-hero.svg) is an original, CSP-safe vector illustration authored in-repository for Bracken Quay. The legacy prototyping `harbor.webp` asset was removed from `HEAD` during the license audit; see `THIRD_PARTY_NOTICES.md`.

</details>
