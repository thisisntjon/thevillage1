# Lanternhold after 1,000 rehearsals

On take 3 of *The Road Under the Silver*, the fresh party saves the mountain pass and leaves the well road dark. After 1,000 rehearsals, Mira remembers a clause she heard from Theo in rehearsal two. Both roads can remain on the map if someone walks the pass every new moon for a year. Rowan offers his own twelve nights. Inez accepts, and Rowan hangs up his shield and asks for walking boots. Switch the **Cast** selector between **Fresh** and **Rehearsed** to watch the choice change. [Watch the matched performances](http://127.0.0.1:8731/fantasy.html?world=17&take=3&chapter=2&rehearsals=1000)

## What 1,000 rehearsals taught us

The follow-up analysis reconstructs every training transcript, traces borrowed knowledge to its source, and tests which actor contributions could change the final choice. [Read the two-phase deep analysis](LANTERNHOLD-SWEEP.md)

Four performers alternated between *The Thirteenth Lantern* and *The Road Under the Silver* for 500 rehearsals each. Each performer made 3,000 practice choices. I held the world history, casting, DM rules and two story briefs fixed. At nine checkpoints I froze the cast and replayed seeds 0–31 in both adventures. Those 64 evaluation takes at each checkpoint gave the actors no training feedback.

| Rehearsals | Ensemble score out of 4 | Answered questions | Asides | Takes using another role’s lore |
|---:|---:|---:|---:|---:|
| 0 | 1.83 | 13 | 123 | 0 |
| 8 | 2.55 | 48 | 171 | 44 |
| 24 | 3.57 | 92 | 184 | 44 |
| 60 | 3.86 | 127 | 160 | 37 |
| 120 | 3.83 | 145 | 120 | 45 |
| 240 | 4.00 | 156 | 42 | 38 |
| 500 | 4.00 | 172 | 24 | 38 |
| 750 | 4.00 | 182 | 13 | 39 |
| 1,000 | 4.00 | 184 | 10 | 36 |

The score is a per-take mean. The other columns count events or performances across the same 64 takes. The rubric rewards answered questions, dialogue that refers back across acts, a deciding character who answers someone, and contributions taken up by another performer. It awards no points for humor or reaching the DM’s intended ending. [View the rehearsal curve](../social-deduction-lab/results/lanternhold-1000-curve.png)

**World knowledge changed what the party could do.** Each novice began with one private fact. By rehearsal 46 everyone knew all six. In the final silver-map evaluation, trained performers with only their opening cards preserved both roads in 1 of 32 takes. Giving those same performers their learned notebooks raised that to 13 of 32. Both groups scored 4/4. For the lantern adventure, the notebooks moved the costly compromise in the opposite direction, from 10 to 6 of 32.

**The craft transferred, and so did a habit.** On 32 ferry takes outside the training world, the fresh cast answered 13 of 34 questions. The practiced cast answered 91 of 100, using only its acting skills and the ferry’s own role cards. Its score rose from 2.28 to 3.97. All 32 practiced takes ended with the ferry tied up. The fresh cast reached three endings. On take 27, Inez even offered to give up the memory of painting the boat yellow. Rowan heard her and still kept the ferry on shore. [Earlier story-theatre study](../social-deduction-lab/STORY-THEATRE.md)

## How to set the next scene

1. **Put history in an object someone needs today.** Lanternhold’s dragon accord survives as a coin, a rune, and a duty someone must perform until dawn. The world generator records six connected historical events and the source of each playable fact. A witness can point to the maker’s mark under the dragon’s chin while the sentries knock outside. Generating a past before play draws on the approach Tarn Adams describes for Dwarf Fortress. [Interview with Tarn Adams](https://www.gamedeveloper.com/programming/how-tarn-adams-upgraded-and-optimized-dwarf-fortress-for-its-official-steam-release)
2. **Give the DM a destination and the cast a decision.** Before performing, the DM selects a summary, a dramatic question, four roles and motives, a goal for each act, and an intended ending. In the lantern adventure, a witness brings evidence in Act I, someone can volunteer in Act II, and Rowan chooses which promise to keep in Act III. The intended ending is available to the director. The actor making the decision weighs the public exchange. [Read the pre-run brief](http://127.0.0.1:8731/api/fantasy/plan?world=17&chapter=1)
3. **Rehearse the craft and trace what each actor knows.** An actor learns a historical fact from their assignment or an audible disclosure. Their notebook keeps the source, speaker and rehearsal. Questions, debts offered in a discarded performance, and alternate endings reset between takes. The two adventures share a charter and a refuge, so one role’s knowledge can matter in a different scene.
4. **Give the world somewhere new to go.** My next experiment would keep the cast’s six known facts and stage Rowan’s *first* promised walk. Who covers his gate duty when a sentry goes missing that night? Let the previous decision create the new relationship, obligation, and evidence. For audience testing, show anonymous pairs from rehearsals 60 and 1,000 in shuffled order. Ask which choice a reader remembers the next day and which line made the character feel like a person. This run measured conversational behavior. Reader preference remains open.

## Replay and verification

From the `social-deduction-lab` directory, `python -B fantasy_study.py` runs the study. Start a new process with `python -B fantasy_study.py --verify` to load the saved performer weights and notebooks and replay all 64 final fantasy and 32 held-out ferry performances. The verifier compares full-transcript digests and metrics. Both fantasy adventures use seeded, authored material and the local learning engine. [Saved ensemble](../social-deduction-lab/results/lanternhold-1000-cast.json) · [Per-take results and controls](../social-deduction-lab/results/lanternhold-1000-study.json)

<details>
<summary>Opening scene artwork</summary>

[lanternhold-hero.svg](lanternhold-hero.svg) is an original, CSP-safe vector illustration authored in-repository for Lanternhold. The legacy prototyping `fantasy-quay.webp` asset was removed from `HEAD` during the license audit; see `THIRD_PARTY_NOTICES.md`.

</details>
