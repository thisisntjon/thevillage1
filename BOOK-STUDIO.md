# Book Studio

Book Studio helps an author find out what a character would do and carry the cost into the next scene. It archives the supplied manuscript, stages candidate scenes in a local simulation, and exports the selected sequence as a working draft. The original prose and the generated draft live in separate files.

## Start with the manuscript

Send the current draft, or the last finished chapter and any notes that lead into it. If a particular ending, point of view, or character decision is already settled, identify it. An unfinished outline is enough to begin discussing the first scene.

Our first adaptation pass establishes three things with the author.

- **Established history.** Preserve what the manuscript already says happened. Distinguish what a character witnessed from what only the reader knows.
- **A decision the book has yet to make.** Find the first scene with a meaningful choice. Give each person a reason to act, something they might say or do, and a cost they cannot wish away.
- **A world that can answer back.** Identify a physical or social condition that changes which actions are possible. Name who can observe the change and what survives it.

We use that material to prepare the first scene packet, rehearse contrasting takes, and read them in the manuscript's voice. The author selects the continuation that belongs in the book. Later scenes inherit its facts and material consequences. Revision can reshape cadence, viewpoint, or dialogue against that selected history.

## Prepare a local project

Run these commands from the repository root with Python 3.11. Replace the manuscript path with the author's file.

```sh
python social-deduction-lab/book_intake.py init "Manuscript.docx" book-projects/my-book
python social-deduction-lab/book_intake.py verify book-projects/my-book
```

Intake preserves the exact source bytes in `original/`, records their SHA-256 digest in `source.json`, and creates `source.txt` for reading. It accepts Word DOCX, Markdown and plain text. For Word, the reading copy includes body paragraphs and table text. The original retains the formatting, comments, notes and images. Text files use UTF-8 or BOM-marked UTF-16. The suggested `book-projects/` directory is excluded from Git. Import and rehearsal run locally.

Intake creates an empty `book.json` for adaptation. If a packet is already prepared, pass its path with `--brief` on intake. A packet contains the book title, cast, locations, facts, and ordered scenes. The included example is a fully playable packet. [The Room on Track Two](social-deduction-lab/examples/book-studio/book.json)

| Part of the packet | What the simulator uses |
| --- | --- |
| Cast | Each actor has a name, motive, action priorities and privately known facts. Priorities express how the motive affects a choice. |
| Locations | Each place has named conditions, such as which print is threaded in a projector. An action or a DM cue can change those conditions. |
| Scenes and beats | Each scene names its location, participants, opening and dramatic question. Each beat names a pressure. The DM can apply an authored cue when its world conditions hold. |
| Actions | The actor, spoken line or visible act, priority tag, required knowledge and world conditions, what changes, and what facts are shared. Only people present can learn from a disclosure. |

NPC decisions use authored priorities and a seeded draw among eligible actions. A candidate take carries a record of what was spoken or done, who was there, and where each relevant fact or condition came from. The author and collaborator supply the lines and edit the resulting prose.

### Timed departures and private observations

To give a scene a same-day clock, add `at` to each beat in chronological order, using 24-hour `HH:MM` times. An optional scene schedule such as `"departures": [{"actor":"bess","at":"20:00"}]` makes Bess unavailable starting at 20:00. Her schedule applies to that scene. The DM sees the schedule in the pre-scene brief. Timed event records carry the beat time and the people available to witness the event.

Give an action or DM cue `"requiresPresent":["bess"]` for an exchange with her, or `"requiresAbsent":["bess"]` for what happens when the attempt goes unanswered. Give common frames wording that works under both conditions. On an action, `"observe":["unanswered-call"]` records a declared fact privately for its acting character. A later spoken action can require and share it with its own witnesses.

A promise resolution witnessed by only one party stays private to its observers. A later act can report the resolution with the same promise ID, parties, terminal status, and `"acknowledges":true`. The speaker must have witnessed or previously received the resolution. The listener’s continuity view cites the later report; the director retains the original outcome and its time.

### Character cards

A cast member can carry a Storyshop-style `characterCard`. List the character’s `goals` and `fears`, and optionally describe their voice with `voiceProfile.vocabularyRules` and `voiceProfile.signatureMoves`. The voice profile guides the author writing that character’s lines.

```json
{
  "goals": ["Let the audience hear Nell"],
  "fears": ["Misidentify a worker"],
  "voiceProfile": {"vocabularyRules": ["Use the workers’ names"], "signatureMoves": ["Ask before guessing"]},
  "responses": [
    {"tag": "let-it-play", "goal": "Let the audience hear Nell", "whenKnown": ["three-taps"], "weight": 0.45}
  ]
}
```

Each optional response names an action tag, exactly one listed goal or fear, and one or more fact IDs. When the actor knows all those facts, the simulator adds the signed weight to that tag’s priority before the seeded draw. Matching weights add together. A selected action records the matching `motivators` and references the events where the actor learned the facts. Initially known facts have no earlier event. The original action eligibility and the story’s witness rules still apply.

### Private interpretations and reactions to speech

A scene can give an actor competing readings of earlier events. Each entry in `interpretations` names an actor and two or more `alternatives`. An alternative has an `id`, its private `text`, and optional `evidence` rules such as `{"action":"return-the-key","weight":0.35}`. Only matching actions the actor witnessed in the selected history supply evidence. The simulator adds the evidence weights to an independent seeded draw for each alternative when the scene begins. A question or other action can require its owner's selected reading with `requiresInterpretation`.

The interpretation stays in private state. An actor brief distinguishes that person's inference from their known facts, while the DM can inspect the evidence considered. The reader sees what the characters do and say. To let a spoken question affect another actor, declare a scene rule such as `{"actor":"kit","heardAction":"ask-about-the-key","tag":"explain","weight":0.3}` in `heardResponses`. The rule adjusts the named reply tag after Kit witnesses that action in this scene; the reply cites the question. Competing reply options remain eligible. Hold the inference fixed and assign each question on the same seed to measure the effect of what was said.

### Hold a belief fixed and vary who can hear

To rehearse several plausible responses to the same suspicion, set `fixedInterpretation` on the actor's interpretation policy to one of its alternative IDs. Give each candidate action that same `requiresInterpretation`. Omit the alternative's optional `questionTag` when the actions use different priorities. The actor retains the evidence they witnessed for that reading.

List recognizable passive listeners in the scene's `earshot` array. These people belong to the book's cast and take no turns in this scene. An optional `earshotText` entry places a listener in the opening prose when they are within earshot. A rule in `audienceResponses` adjusts the specified action tag's priority while the actor recognizes that listener. For a paired rehearsal, toggle only `earshot` between an empty list and the listener's ID.

```json
{
  "earshot": ["bess"],
  "earshotText": {"bess": "Bess stopped on the stair beside them."},
  "audienceResponses": [
    {"actor": "kit", "listener": "bess", "tag": "ask-quietly", "weight": 0.2}
  ]
}
```

Mark an action `spoken: true` when its entire text can be overheard. Put reflections and silent gestures in separate events. A listener's brief recalls the actual words, speaker and event receipt. Only an explicit `share` passes a world fact to the listener. To let someone choose to end the exchange, set `leaveScene: true` on their action. They leave immediately after it. A subsequent reply can name them in `requiresPresent`, or a later consequence can use `requiresAbsent` and cite the departure. Count voluntary silence and loss of the opportunity to reply separately.

### Compare one character's action on matched seeds

The [paired rehearsal runner](social-deduction-lab/book_pair_study.py) takes a book project, a previous opening-study archive, a fixed opening seed, and a private experiment file. The archive supplies the original packet digest, opening event hash and seed list. The experiment supplies actor cards, new facts, optional starting knowledge and locations, and two continuation scenes. Its `contrast` identifies the actor, beat and two alternative action IDs. Its `outcome` identifies the responding actor, positive and deferred action IDs (`admit` and `defer`), and the fact disclosed. Both alternatives must precede the reply, and the later scene must stage a consequence.

```sh
python social-deduction-lab/book_pair_study.py book-projects/my-book --archive prior/results.json --experiment study/experiment.json --prefix-seed 7 --out study/results.json
python social-deduction-lab/book_pair_study.py book-projects/my-book --archive prior/results.json --experiment study/experiment.json --prefix-seed 7 --verify study/results.json
```

On each seed the simulator runs free choice and both assigned actions from the same opening. All three use the same random draw for the responding character. The results include one row per seed, the two-scene opening texts, the downstream texts, and the event references for the reply. Verification repeats the study from disk without selecting a take.

### Brief the DM and check a rehearsal

The supervised local director reads the selected branch, prepares its own brief and one scoped brief per participating actor, runs the seeded performance, and receives a continuity update and an integrity report. Pass its returned take ID to the standard selection command to advance the book. Treat the complete JSON as an author/DM record. Give an actor only their own entry.

```sh
python social-deduction-lab/book_director.py book-projects/my-book --seed 2 --json
python social-deduction-lab/book_studio.py brief book-projects/my-book --json
python social-deduction-lab/book_studio.py brief book-projects/my-book --actor kit --json
python social-deduction-lab/book_studio.py review book-projects/my-book --json
python social-deduction-lab/book_snitch.py book-projects/my-book --draft book-projects/my-book/selected-draft.md --json
```

`brief` shows the DM the next scene, material conditions, outstanding author questions, knowledge sources and promise histories. `--actor` limits this to the actor's known facts and witnessed commitments. `review` shows what the most recently selected scene changed. An optional action annotation declares the commitment’s ID, debtor, creditor, terms and status. At a later action use the same ID and parties with `kept` or `missed`. Give a new commitment a new ID. Earlier scenes without annotations remain usable. A cast member who missed the resolution may still believe a promise is open.

```json
{
  "promiseEvents": [
    {"id": "return-print", "status": "open", "debtor": "kit", "creditor": "bess",
     "text": "Kit will return the print to Bess after the showing."}
  ]
}
```

The snitch checks the recorded branch, witness receipts and, if supplied, the exact studio export. It returns `clear` (exit 0), `flagged` (exit 1) or `unverified` (exit 2). A finding gives the affected take and event, expected and observed evidence, and a suggested action for the DM. Use the original export when checking a subsequent human edit. A deliberately dishonest character line can pass the integrity check. [Master plan](last-ferry/LANTERNHOLD-MASTER-PLAN.md#book-studio-master-plan)

## Rehearse, select, export

```sh
python social-deduction-lab/book_studio.py rehearse book-projects/my-book --seed 0
python social-deduction-lab/book_studio.py rehearse book-projects/my-book --seed 4
python social-deduction-lab/book_studio.py select book-projects/my-book --seed 4 --take-id TAKE_ID
python social-deduction-lab/book_studio.py status book-projects/my-book
python social-deduction-lab/book_studio.py export book-projects/my-book --out book-projects/my-book/selected-draft.md
```

Substitute the identifier printed by the preferred rehearsal for `TAKE_ID`. Selection advances one scene. A preview leaves campaign history intact. As the book develops, you can add scenes, people, places and facts. Earlier takes replay against the world that existed when you selected them. If you want to rewrite an established scene or character, start a separate project for that revision. Use a new draft filename for each editorial pass.

## What the sample proves

In *The Room on Track Two*, Kit has two prints for a cinema's final Friday screening. Take 0 leaves a silent print in the projector. Take 4 threads the sound print. Bess tells Kit how to recognize her sister's thimble on the soundtrack. Jo is downstairs during the disclosure.

Stage the next scene with seed 0 in either history. In the first, women file through the mill gate on screen in silence. In the second, three taps come through the horn and Kit lets the workers' song play. Jo can count the returning audience in both histories. Crediting Nell requires a disclosure Jo actually heard.
