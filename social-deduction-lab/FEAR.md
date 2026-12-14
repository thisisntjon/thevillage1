# Fear in Night Ledger Village

The measurements on this page describe the village before interactive debate was introduced. The current launcher adds direct questions, replies, and post-ballot inspection. [Current debate build and evaluation](DEBATE.md)

Open the village and press **Run** to watch eight NPCs over ten village days. A fresh village posts a 40-coin prize at 19:00, an hour after supper service begins. Select a resident to follow their outlook. In the saved replay, **Space** plays or pauses and the left and right arrows move one day at the same clock time. [Run the village](Watch-Night-Ledger.cmd) · [Open the saved fear replay](Replay-Fear.cmd)

## Watch Inez change her mind

The saved replay uses an earlier, smaller offer to show a case where attending costs someone supper. After three quiet refusals, Inez estimates a 20% chance of a setback if she declines. On day five she declines again and gets a three-coin household bill. Her estimate rises to 29%. A quiet refusal the next day lowers it to 26%.

On day eight she is tired, and the invitation comes at 17:00. Her attendance score would have been −0.12 without her concern about declining. The risk she associates with staying home adds 0.14, just enough for her to go. She misses supper, plays Detective, and loses with Town. Her estimated personal win probability falls from 50% to 44%. On day nine she buys the bicycle she had saved for, having won zero prize coins all season. This season was selected to illustrate the tradeoff. The measurements below use separate histories. [Replay data](results/fear-replay.json.gz) · [Inez after the game](results/fear-view.png)

## What a villager can learn

Every villager starts with a different estimate of household risk and a different tolerance for uncertainty. They compare the risk they associate with voluntarily declining with the risk they associate with other evenings. Both estimates are uncertain. Someone who has always accepted can spend a whole season wondering whether the alternative is dangerous.

I used household repairs as the consequence. A background expense can happen to anyone. Voluntarily declining exposes a household to a second possible expense, and each expense costs one to three coins. The resident sees the total bill or a quiet evening. Only the referee has the odds and knows which event generated a bill. Repairs reduce cash available for supper and purchases. Any unpaid balance comes out of later earnings or prizes.

Residents observe their own evenings. An incident and a quiet night both count as evidence. Being unable to reach the hall has a different meaning from choosing to stay home. An accepted invitation can still end in a cancellation when another seat is empty. A cancellation gives nobody a win or a loss.

When the afternoon is free, a resident can compare an available extra shift, rest at home, and a conversation in the square. The comparison includes the offered wage, purchase or repair costs, energy, hunger, relationships, and how much time the choice would leave to reach the hall. The selected resident's view shows their actual alternatives and scores.

The village carries the same eight identities across games. Each gets a fresh role when a game starts. A win has personal value on top of the prize. During play, coins that would help fund an outstanding purchase carry more weight. A loss has a personal cost even for someone who already owns their desired item. Residents learn how often invitations they accepted led to a game, and what happened when they played. These observations change their estimate of what the next invitation is worth.

Within a game, a resident can press a case or take more time evaluating evidence. The referee supplies legal observations for that seat. Each resident learns the value of the tactics they used for their role and evidence, from the outcome for their own faction and the effort and time spent. The learning persists for the season. Starting a fresh village resets those experiences. [Beliefs and household events](fear.py) · [Private match learning](match_mind.py)

The schedules, hazards, personality ranges, initial beliefs, payoff formulas, and available actions are hand-coded. Invitation policy weights are individually trained against seven fixed peers, starting from the original village checkpoint. Estimates of household risk, game prospects, and tactics update during play. These are decision models with limited actions and memory. [Trainer](train_village.py) · [Trained invitation weights](results/fear-policies.json)

## What changed in matched villages

The 40-coin offer was selected on a separate set of trial villages so a fresh Run would usually contain several games. It is higher than the 4, 8, and 12-coin offers used in attendance training. On 80 fresh ten-day histories, every village played at least twice. The offer, clocks, initial beliefs, personalities, and household risks were identical within each comparison. [Default-offer results and individual counts](results/fear-evening-offer.json)

| With 40 coins at 19:00 | Full village | Ignore refusal risk when deciding to attend | Freeze tactical learning |
|---|---:|---:|---:|
| Games started out of 800 | 428 | 273 | 419 |
| Evenings cancelled | 372 | 527 | 381 |
| Voluntary refusals across all eight residents | 476 | 763 | 502 |
| Private tactical estimates updated | 5,366 | 3,467 | 0 |

Hugo declined 221 invitations and Inez declined 166. Mira, Theo, and Jun accepted all 800 each. Concern about the possible household expense tipped 433 individual acceptances across the full study. Freezing what everyone learned about tactics changed the game nights or winners in 49 of 80 paired histories. Six residents gained average personal welfare with live tactical learning and two lost some. This joint comparison cannot establish that any individual got better against fixed opponents.

The larger prize affected village life. Residents continued working their regular shifts but selected no optional overtime shifts in these 80 seasons. At eight coins, they chose 39 extra shifts across 960 evenings. The smaller offer also produced only 69 games with refusal beliefs enabled and 13 with the risk term removed. In 63 of the 80 eight-coin seasons with fear enabled, the village played at most one game. [Eight-coin comparison](results/fear-study.json)

The prize and supper experiments changed one posted condition at a time. Across 240 evenings per arm, raising the 17:00 prize from 4 to 12 coins increased starts from 6 to 29 and missed suppers from 57 to 136. Moving the eight-coin invitation from 17:00 to 19:00 increased starts from 20 to 26 and reduced missed suppers from 94 to 43. Purchases rose from 32 to 83 in the prize experiment and from 61 to 67 in the timing experiment. [Paired results and individual choices](results/fear-village-study.json)

Mafia remains favored. It won 369 of the 428 games in the default-offer study (86%). Across a separate mix of smaller offers, a spectator forecast correctly predicted individual attendance 86.8% of the time, compared with 78.2% for always predicting the common outcome. At first dawn the winner forecast reached 78.4% against an 80.4% baseline. Immediately before each vote the figures were 74.1% and 75.6%. When a vote actually eliminated someone, the forecast identified that resident on 64.1% of ballots against 25.0% for the baseline. [Forecast features, sample sizes, and results](results/fear-village-study.json)

At the 40-coin default, a separate public-information forecast trained on 50 ten-day villages and was tested on 36 fresh ones. Of the 360 test evenings, 176 produced a game. “Baseline” below means always picking the most common outcome in the training villages. Before-vote rows count ballots, so a long game contributes more than one observation.

| Spectator prediction at the default offer | Forecast | Baseline |
|---|---:|---:|
| Will all eight arrive, at invitation time? | 73.6% | 48.9% |
| Will this resident attend, at invitation time? | 92.7% | 91.9% |
| Who will win, at first dawn? | 85.2% | 87.5% |
| Who will win, before each vote? | 78.0% | 84.0% |
| Who will be voted out, including no elimination? | 69.4% | 66.9% |

Among the 211 ballots that actually eliminated someone, the forecast named the resident correctly 71.1% of the time. The baseline, which chooses the most frequently eliminated resident still eligible, reached 28.0%. The separate matches sometimes surprise the spectator, but backing Mafia remains a strong wager. [Default forecast inputs and outcomes](results/fear-village-study.json)

## Reproduce the comparison

```powershell
python -B train_village.py --fear --seed 81031 --out results/repeat-fear-policies.json
python -B study_fear.py --checkpoint results/repeat-fear-policies.json --out results/repeat-fear-study.json
python -B study_fear.py --prize 40 --invites 1140 --days 10 --out results/repeat-fear-evening-offer.json
python -B study_fear.py --replay-seed 117034 --days 10 --focus Inez --out results/repeat-fear-replay.json.gz
python -B study_village.py --fear --out results/repeat-fear-village-study.json
python -B -m unittest -v
```

The matched study runs each village three ways. In the first, residents act on their refusal beliefs and learn match tactics. In the second, the invitation decision ignores the refusal-risk term while the household consequences and all other motives operate as before. In the third, the refusal belief still influences attendance and the tactical learner keeps its initial estimates. Each comparison begins with the same people, offer, weather, role deals, and sources of chance. Later differences can include the downstream effects of earlier decisions. [Study code](study_fear.py) · [Matched results](results/fear-study.json)
