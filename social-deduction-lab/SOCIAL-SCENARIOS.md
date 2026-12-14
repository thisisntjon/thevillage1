# Social experiments for Night Ledger

The villagers share a home and value its future. Generating a new cast varies who has to live with the consequences of a decision. For an experiment, hold the cast, deal, money, and weather fixed across the two versions of a village. Repeat on fresh casts. Patterned differences between matched situations are more informative than a single dramatic replay.

## Experiment 1 · The mill shift

Open **Mill shift**, choose a pair, and press **Play**. All eight villagers leave for four cleanup stations at 16:00 on the selected day. Their wallets, hunger, energy, goals and private trust come from that afternoon in the village. The first batch starts at 17:00 or when the last worker arrives, whichever is later. The two paths share those starting conditions. Money earned and memories formed at the mill carry into that pair’s subsequent batches inside the experiment.

| My choice | My partner cleans | My partner skips |
| --- | --- | --- |
| Clean | 3 coins each | 0 for me, 5 for them |
| Skip | 5 for me, 0 for them | 1 coin each |

Each worker submits a private choice. Both slips and the wages become visible twelve minutes later. One contract guarantees a single batch. The other offers a 75% chance of another batch with the same person, up to four in total. A worker can value a neighbor’s pay, need money for a purchase, resent doing all the work or expect a favor to be returned. Each estimates how likely this particular partner is to help and updates that estimate from the slips they have actually seen.

All eight start with humor between 56 and 68, with 50 as the slider midpoint. The lines are authored for each comic style and situation. A neighbor who also swept may enjoy the joke. Someone holding the only used broom may remember it quite differently. Open **Why … chose this** to inspect the choice. Sliders, payoff rules, utility weights, initial expectations about reciprocity, and how a listener interprets a quip are authored. What each worker learns during the experiment is their estimate of this partner’s behavior, including how the partner has responded after their own earlier choices.

**Try moving one slider.** Load seed `46247520934399483255944868662`, day 5, and follow Alma and Uma under **Possible return**. On batch two, Uma takes five coins, while Alma earns zero. Uma says, “My broom slept through payday.” On batch three Alma skips. Set only Uma’s humor from 67 to 0 and use **Watch their mill shift**. Alma now cleans on batch three. The first two pairs of slips and who got paid are identical.

### Results across fresh villages

Run `python -B study_mill.py` to repeat the comparison on 64 seeded casts, sampled on days two through five. On the first batch, 195 of 512 workers cleaned under the single-batch offer (38.1%), compared with 466 of the same 512 under the repeat offer (91.0%). Exactly 271 switched from skipping to cleaning. Both partners cleaned in 42 of 256 pairs under the final offer and 211 of 256 under the repeat offer. A first-batch guess of “clean” was usually correct when more work was on offer. The model gives workers an initial expectation that cooperation may be reciprocated.

On 451 actual repeat batches, a worker faced a rematch after cleaning alone 67 times. They switched to skipping 36 times. There were 12 rematches after both workers skipped. In none of those did both workers clean on the next batch. These are observations on the repeat path. Comparing openings holds each worker’s prior experience fixed.

Replaying the repeat offer with all mill quips muted changed 0 of 512 opening decisions and 27 of 902 later decisions. Of those 27, workers cleaned 19 times and skipped eight times with the jokes audible. That comparison includes later consequences of a changed choice. In the first batch neither worker has heard a mill joke yet. The JSON includes the first divergence for a joke that landed well and one that fell flat. [Full counts, examples and seeds](results/mill-shift.json)

### Four villagers and 100 personality arrangements

Open **Prisoner’s dilemma** to try the original Mira, Rowan, Inez and Theo from seed 27, day 2. Every pair starts from the same 16:00 village checkpoint and knows it will play four batches. Choices are private until both workers commit. Wallets, needs, jokes and memories can affect later rounds within a pairing. Each of the six pairings begins independently. The 100 presets change only the four personality sliders the mill uses. They keep all starting humor values between 56 and 68. In the editor you can try the full 0–100 range.

| Presets | What varies |
| --- | --- |
| 1–2 | Original personalities and a shared middle setting |
| 3–34 | One villager, one slider, relative to the original cast |
| 35–50 | All 16 combinations of high and low group settings for attention, tact, forgiveness and humor |
| 51–68 | Six ways of dividing the four villagers into two groups for each of three slider contrasts |
| 69–92 | All 24 assignments of four different specialties to the four villagers |
| 93–100 | One villager differs from the other three in both tact and forgiveness |

The 100 arrangements produced **37 distinct histories** when each worker’s clean/skip choice, partner and round counted, and **23 distinct tallies** when only the three outcome counts mattered. Across 2,400 pair-rounds, both cleaned 1,535 times, one cleaned 405 times, and both skipped 460 times. The original cast cleaned together in 18 of its 24 pair-rounds. Among all 600 pairings across the presets, 493 began with mutual cleaning and 31 ended with it. The model’s incentive to encourage a future favor drops to zero on the known final batch.

**Two comparisons to replay**

- Change everyone’s tact from 5 in preset 36 to 95 in preset 40. All other settings match. Mutual cleaning rises from 0 to 21 of 24 rounds. In the mill’s decision rule, tact determines how much a worker values the other person’s earnings.
- Select preset 37 and watch Mira and Rowan. Both skip the first two batches. On the third Mira cleans alone. Raise only Rowan’s humor from 56 to 68, then select **Run edited sliders**. He receives Mira’s second-round quip more warmly and joins her on the third batch. Both still skip the final one.

In the 16 shared-setting presets there are eight matched low/high comparisons per trait. Changing tact altered the choice history in eight, attention in four, forgiveness in two, and humor in one. These counts describe this cast, schedule and chosen slider ranges. The workers update their estimates from each other’s behavior during a pairing. The scoring rules were held fixed throughout the sweep.

Run `python -B study_dilemma.py` to reproduce the results. The report includes all 100 slider matrices, earnings and ordered moves for all six pairs. In each two-letter move, C means clean and S means skip, in the listed worker order. [Full study data](results/dilemma-arrangements.json)

### Learning from repeated dilemmas

Mira, Rowan, Inez and Theo started with their existing personalities and action preferences. Each practiced 2,400 four-round games over the original 100 arrangements. Each had separate policy weights and explored clean or skip based on its own preferences, round number and observed history. After each game, each action received credit for the coins that worker earned from that round onward. Training alternated games with original neighbors and games with other learners. Payoffs, social cues, and the four-round contract stayed fixed.

Before training, we reserved 100 new slider arrangements from an independent stream. After training, we froze the learned weights and compared the villagers under matched conditions. The test set has 25 arrangements each with independent personalities, shared settings, two pairs of personalities, or settings near the original cast. Every four-slider personal profile was absent from training. The actors could still remember a previous round during a test game. Replaying a test case leaves their saved weights unchanged.

| Villager | Original coins per game | Trained coins per game against original neighbors | Better / tied / worse arrangements |
| --- | ---: | ---: | ---: |
| Mira | 9.60 | 12.91 | 97 / 1 / 2 |
| Rowan | 11.10 | 14.32 | 88 / 4 / 8 |
| Inez | 11.78 | 14.38 | 78 / 10 / 12 |
| Theo | 9.97 | 13.85 | 91 / 2 / 7 |

Each row compares 300 pair-games per version with one frozen learner facing the same original neighbors. With all four trained, every pair skipped in every round across the 600 test games. The original quartet cleaned together in 1,675 of the same 2,400 rounds. Their total earnings fell from 12,736 to 4,800 coins when all four deployed their personally rewarded policies together. The comparison covers one training run, the same neighbors and the same four-round horizon.

Run `python -B train_dilemma.py` to recreate the checkpoint and evaluation. The saved results include each held-out profile, the matched coin totals, and intervals for the differences estimated by resampling whole slider arrangements. [Evaluation](results/dilemma-training.json) · [Frozen policies](results/dilemma-trained-policies.json)

## Experiment 2 · The late bicycle

Open **Late bicycle** and press **Play**. Both paths start with the same lender handing over the same bicycle. The promise, return time, explanation, minutes of work missed and next morning’s request all match. One version of the lender can see the barrier from the return point. The other learns about it only when the borrower explains the delay. You can pause at each handoff and see who holds the bicycle.

The scenario takes its pair from the selected village at 05:00. It uses the lender’s private trust in the borrower, personality, workplace, and both days’ scheduled work times. When someone already owns a bicycle the experiment uses a purchased one. Otherwise the workshop assigns a spare to the lender for these two days. The first loan, obstruction, wait and repeat request are staged. The lender decides the second loan independently in each replay. The experiment ends at that decision.

At the return, compare how credible the explanation seems to the lender and how much blame they assign. At the second request, open **What tipped the decision?** to see how the lender weighs the borrower’s time saved, risk to their own commute and resentment about yesterday’s missed work. The evidence likelihoods and personal decision weights are authored. The lender updates their estimate from the words and sights available to them.

### Two replays to watch

| Day 2 village seed | What to look for |
| --- | --- |
| `60622049336655390528379195076` | Eden promised Tess the bicycle at 07:19. It arrived at 07:52, costing Tess 27 minutes at work. Next day’s promised handoff leaves a 23-minute cushion. Tess lends again after seeing the barrier, and keeps the bike after hearing only Eden’s explanation. |
| `47435097264362499302904406023` | Flora believes Bryn’s explanation in both versions. The next day she needs to leave for work at 08:05, five minutes before Bryn promises to return the bike. She keeps it in both versions. |

Run `python -B study_bicycle.py` to repeat the study across 128 freshly generated villages on days two through five. The sighting changed 22 decisions from keeping the bicycle to lending it. Sixty-two lenders lent it under either condition, and 44 kept it under both. All 128 witnesses assigned less blame. The model treats a visible barrier as evidence for the borrower’s account, so the direction of that belief change follows from the authored rule.

For each hearsay replay, the study also changed the true cause to a missed turn while keeping the borrower’s account and everything the lender could observe fixed. The lender’s observations, assessments and decisions matched in all 128 cases. In a separate control where the lender **could** see a clear crossing, credibility changed in all 128 cases and the lending decision changed in 39. [Full results and replay seeds](results/late-bicycle.json)

## A breakfast memory test

Run `python -B study_social_memory.py` to evaluate the eight residents of each of 24 generated villages for six days. At each breakfast the residents make their normal decisions. When a resident cites a specific hall exchange, the probe evaluates the same choice twice more. One evaluation removes just that exchange from the giver’s recall. The other leaves the giver’s recall intact and clears only the other diners’ private memory lists. The original choice plays out in the village. All three evaluations keep prior trust, hunger, options and other conditions fixed.

Across 1,127 decisions, 173 cited a hall memory. Removing that memory changed the action or recipient 134 times. Clearing other diners’ private recall changed it zero times. On seed `11172026044268457921531543170`, Rhea shared with Pax on day three because she remembered Pax keeping a promise. With that one memory unavailable, she gave the roll to Greta. To watch the original exchange and breakfast, enter the seed, select evening two and run the comparison. The baseline assertiveness branch follows the ordinary meal decision. [Measured results](results/social-memory.json)

This tests a specific mechanism. The bonus for a witnessed promise is authored. The villagers generated the promise, ballot and relationship history during play. Establishing that spectators find a character believable requires a separate observation.

## Following experiment

| Scenario | Choice in the village | Matched comparison |
| --- | --- | --- |
| **The pantry steward** · power and accountability | A rotating resident allocates four spare food portions among eight neighbors who can make requests. The steward can choose what to do with a friend’s request. | Give the same person the same requests and stock, first with a publicly visible allocation record and then with a private one. Measure who receives food relative to witnessed need and prior friendship. Keep the next meal, friendships and objections in the replay. |

The mill experiment adapts work on repeated cooperation. Research comparing continuation rules found that future interaction could reduce opportunism under the studied payoffs. It provides a directional hypothesis for matched shifts. [Dal Bó, *Cooperation under the Shadow of the Future*](https://www.aeaweb.org/articles?id=10.1257/000282805775014434)

The pantry tests a narrower claim about authority than the popular account of the Stanford Prison Experiment. Archival work documents researcher guidance and expectations that compromised that study as evidence for spontaneous role-driven cruelty. Give a steward permissions, scarce supplies and consequences, and leave their disposition to the villager. [Le Texier, *Debunking the Stanford Prison Experiment*](https://pubmed.ncbi.nlm.nih.gov/31380664/)

## How to judge believability

Before running a scenario, specify what change in evidence or incentives might change a decision. Include a control where the actor sees exactly the same evidence. Evaluate behavior on new seeds. For a spectator test, show only what the villager knew and two possible continuations in random order, one actually chosen and one drawn from a matched history. Ask viewers which better fits this resident and which past event supports their judgment. Compare with a shuffled-history baseline. Agreement can support narrative plausibility. Comparing with human behavior would additionally require people facing the same payoffs and information.
