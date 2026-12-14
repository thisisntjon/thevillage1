# Giving Theo the floor

**Result.** Theo passed all 13 invitations. The director added a pause in those 13 takes. Inez gave the same reply, the same road stayed lit, and the same person carried the cost in every matched pair.

## Experiment

In the silver-map chapter, Inez can explain the price of keeping both roads if she has heard Theo read the mapwright's instructions. The previous 32-take study found that the rehearsed cast often asked about the margin while the leaf was still folded. This experiment tests whether pausing for Theo at that moment produces more witnessed readings and verified answers.

The panel uses world 17, chapter 2, takes 0 through 31 and the `source-v1` answer rules. Each seed runs twice with the fresh cast and twice with the cast after 1,000 rehearsals, giving 64 matched pairs. The control uses the existing director. Both arms use the same world, role assignments, frozen acting policies and ordinary turn seeds.

The experimental director can invite the questioner to read once, just before the trail keeper's turn, if the margin question remains open and the trail keeper has yet to hear the clause. In world 17 those roles belong to Theo and Inez. Theo's usual policy evaluates his legal choices on a separate seeded reaction. If he prefers to disclose the clause, he reads it aloud. Any other choice passes the invitation in silence. Inez then takes her ordinary turn. The director spends one additional beat to invite Theo, and an accepted invitation adds one reading.

The primary outcome is the number of takes with a verified factual answer. We also compare invitations and passes, witnessed readings, modes of reply, actor dialogue, the chosen road, and the person who carries its cost. Human enjoyment is a separate question for the blind reader study.

## Results

Each column covers the same 32 seeds. Counts for questions, readings and verified answers are numbers of takes.

| Measure | Fresh, usual DM | Fresh, invitation enabled | 1,000 rehearsals, usual DM | 1,000 rehearsals, invitation enabled |
|---|---:|---:|---:|---:|
| DM invitations | 0 | 2 | 0 | 11 |
| Invitations accepted | 0 | 0 | 0 | 0 |
| Theo asked about the margin | 5 | 5 | 11 | 11 |
| Theo read the leaf at any point | 20 | 20 | 1 | 1 |
| Inez gave a verified factual reply | 1 | 1 | 0 | 0 |
| Endings that kept both roads | 6 | 6 | 1 | 1 |

The fresh cast received invitations on takes 0 and 15. On take 14 Inez had already heard the clause. On takes 25 and 28 the question came after Inez's last ordinary turn. The rehearsed cast received invitations on takes 5, 6, 8, 9, 12, 13, 17, 18, 25, 27 and 31. Inez answered those questions with uncertainty seven times, a challenge three times, and a refusal once in each arm.

All 64 control story hashes matched the simulator from the preceding commit. Fifty-one pairs had identical event ledgers. For the 13 passes, removing the DM invitation and translating subsequent beat references reproduced each entire control story. The actor sequences, words, other DM narration, evidence, volunteer, and ending all matched. The extra cost was 13 DM beats and zero actor turns.

**Why Theo passed.** Replaying his optional choice against the public events preceding each invitation showed that reading the clause was available in all 13 cases. In the fresh cast his policy ranked pressing his position first once and an aside first once. In the rehearsed cast it ranked pressing his position first nine times and recalling an earlier line first twice. Those rankings explain the pass. The competing lines were never spoken during the pause.

## Watch the differences

- **Fresh take 0.** Theo asks at beat 4 and passes the invitation at beat 5. Inez admits uncertainty. Theo reads on his ordinary turn at beat 15, after Inez has answered. Under usual direction the same reading occurs at beat 14. [Play take 0](http://127.0.0.1:8731/fantasy.html?world=17&chapter=2&take=0&rehearsals=0&answers=source-v1&nudge=leaf-v1)
- **Rehearsed take 5.** Theo asks at beat 2 and passes at beat 5. Inez asks him to read the instructions because they are missing from her field book. The cast restores the high pass in both arms. Use the direction switch to see the same reply move by one beat. [Play take 5](http://127.0.0.1:8731/fantasy.html?world=17&chapter=2&take=5&rehearsals=1000&answers=source-v1&nudge=leaf-v1)
- **Engineering check outside the measured panel.** Fresh take 59 exercises acceptance. Theo reads at beat 8 and Inez cites him at beat 9. The usual director's take keeps the well road. The nudged take restores the high pass. This seed was selected to test the acceptance path and is excluded from every count above. [Play the acceptance check](http://127.0.0.1:8731/fantasy.html?world=17&chapter=2&take=59&rehearsals=0&answers=source-v1&nudge=leaf-v1)

**Decision.** Keep the usual director as the default. In this world and cast, giving Theo time to read did not make disclosure his preferred choice or increase factual answers. Reader preference for the pause remains unmeasured.

## Reproduce the panel

From `social-deduction-lab`, run the following command to replay the pairs against the published result.

```sh
python -B leaf_nudge_study.py --verify
```

[Per-seed results](../social-deduction-lab/results/lanternhold-leaf-nudge.json) · [Experiment runner](../social-deduction-lab/leaf_nudge_study.py)
