# Night Ledger story theatre

Launch [Watch the Bellmaker’s Funeral](Watch-Bellmakers-Funeral.cmd), or run `python -B personality_lab.py --story`. The show runs locally. Press **Play** to watch the original four villagers perform the funeral. **Next** moves one beat at a time. Follow **Earlier in the room** to read what a villager is answering. At the last beat, **What led to this ending** shows the decision and the public testimony behind it.

**Rehearse** plays fresh training episodes in batches. Start with the fresh cast or continue from a checkpoint. Watch the final rehearsal, then select **Compare casts** to take that checkpoint to the river. The **Cast** selector also includes a ready-to-watch 240-rehearsal cast. Bookmark a take to preserve its seed and rehearsal count. A fresh browser session can reproduce it from those two numbers.

## What the performers can do

Mira, Rowan, Inez and Theo retain their original village personality profiles. For each story they receive a role, a private motive and a fact they can disclose. In the funeral, Inez has promised to bury her father unopened. Each performer gets one turn in each of three scenes. They can ask someone a question, answer one, offer help at a cost, argue for a course of action, disclose a fact, recall a previous contribution or make an aside. A fact becomes public when its witness speaks.

The local dungeon master frames the scene, tracks the unanswered questions and outstanding offers, and can give the floor to the person who owes an answer. The deciding villager acts at the end. Their own preference, public arguments, evidence, and offers determine what they choose. A third way becomes possible only when a practical clue and someone willing to pay for it have both emerged. The log keeps the actual links between the decision and earlier dialogue.

The rules of magic, private briefs, dialogue, three-scene format, and possible consequences are authored. The dungeon master uses fixed rules to respond to events. Each villager has separate learned weights for conversational moves. The four train together with a shared score after each rehearsal. Their choices change the conversation and can change the ending. The system composes authored material and does not generate new prose or new laws of magic.

## The matched experiment

Each villager made 720 practice choices across 240 performances of the funeral, winter oven and glass orchard stories. At evaluation all four policies were frozen. Both casts received the same ferry premise, role assignments, private evidence, world rules and seed. Reactions to what the performers actually said could still change the order of the conversation. The ferry never appeared in rehearsal. Seed 27 was the designated watchable take. The other 31 seeds were 811 through 841.

| On the 32 ferry takes | Untrained | After 240 rehearsals |
|---|---:|---:|
| Ensemble score out of 4 | 2.28 | 3.97 |
| Questions answered per take | 0.41 | 2.81 |
| Takes where Rowan answered a question | 11 | 32 |
| Supporting villagers whose material another performer used, out of 3 | 2.34 | 3.00 |
| Asides per take | 1.66 | 0.53 |

All 32 pairs scored higher after rehearsal. Each of four criteria earns up to one point, with partial credit for progress toward two answered questions, two references across scenes, the deciding villager answering a question, and three supporting villagers having material taken up. No ending earns a bonus. The rehearsal rubric reached its ceiling on the nine training check takes by rehearsal 60. It says little about suspense, humor or whether a human reader prefers a performance.

Training changed how the ensemble fits together. Swapping only a trained Inez into the other three untrained villagers brought the average to 2.06, below the original 2.28. Training everyone also reduced asides, which can cost a scene some personality. The 32 seeds test variation inside one held-out story with shared mechanics. Generalization to other kinds of stories remains open.

<details>
<summary>After watching · endings and evidence on take 27</summary>

At the first funeral, Inez chooses **Two makers at the graveside**. She knows where to take Nell’s mark, and Theo offers his white cuff for the impression. The coffin can stay shut and Nell can travel with the procession.

At the ferry, the untrained cast reaches **Letters over winter**. Inez argues for waiting and carrying letters in spring. Rowan keeps his memory and agrees to tell the waiting families himself.

The rehearsed cast reaches **Why the ferry was yellow**. At beat 12 Rowan explains what two willing hands can do. At beat 14 Inez offers their shared afternoon painting the ferry. Rowan cites both contributions when he lifts the pin. The apprentices come home, and the two villagers lose that day together.

Across all 32 pairs, the ferry stayed tied up 17 times before training and eight times afterward. Rowan paid alone once before and four times afterward. Two villagers paid together 14 times before and 20 times afterward.

</details>

Reproduce the study with `python -B story_training.py`. It regenerates the [performer checkpoints](results/story-cast.json) and [per-take scores and ending counts](results/story-study.json). Run `python -B -m unittest discover -q` for the lab tests.

## Scene illustrations

The local Story Theatre cover now uses pure CSS atmospheric gradients. The legacy prototyping `story_art/funeral.webp` and `story_art/ferry.webp` assets played no part in the simulation and were removed from `HEAD` during the license audit; see `THIRD_PARTY_NOTICES.md`.
