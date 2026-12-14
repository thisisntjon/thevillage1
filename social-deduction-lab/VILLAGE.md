# Night Ledger Village

Eight villagers live, work, eat, and decide whether to meet for a game of Godfather. Open the Windows launcher and press **Run** to follow a new village. Fresh runs include private fear of refusing, personal stakes in victory and loss, and tactics learned across completed games. The experiments below describe the original village. [Windows launcher](Watch-Night-Ledger.cmd) · [Current fear model and experiments](FEAR.md)

Open the saved five-day replay and press **Space** to play. Click a resident to inspect their clock, activity, resources, and invitation decision. [Replay launcher](Replay-Night-Ledger.cmd) · [Saved replay data](results/village-replay.json)

The replay follows Hugo. On day three he has 17 coins and wants a 24-coin coat. The eight-coin prize would cover the seven-coin gap. He accepts, misses supper, and receives 8 coins when Mafia wins. At 07:52 on day four he buys the coat and has one coin left. He earns no intervening wage. The village cancels the other four evenings. This history was selected to show the purchase chain. The aggregate findings below use separate village histories. [Watch the animated highlights](results/hugo-replay.gif)

Alternatively, open it from this directory.

```powershell
python -B village_view.py --replay results/village-replay.json
```

## How the study works

Each NPC starts with its own previously trained Town and Mafia strategies. Village training compares changes to one resident's invitation policy while the other seven residents' strategies are frozen. Candidate and incumbent experience the same initial villages. Selection uses that resident's realized welfare at the end of a three-day history. A second set of histories selects among the finalists. [Village trainer](train_village.py)

The eight residents trained on 8,640 simulated three-day histories. Seven selected new invitation weights and Mira retained her starting weights. With seven peers held fixed on 60 fresh four-day histories, five residents gained average welfare, one tied, and two lost. Rowan gained the most, 2.71 coin-equivalent units per history. Welfare consists of cash, the personal value of a completed purchase, and the accumulated cost of going hungry or getting exhausted.

The village clock, work and meal schedules, movement, need rates, market prices, welfare formula, discussion time costs, and trust updates are hand-coded. Which invitation weights a resident keeps depends on that resident's own outcomes. The hall uses the previous individual game checkpoints with the new time and memory rules. Structured dialogue, private tastes, weather, and shuffled roles supply variation. The referee awards the prize on the game's actual result, including to eliminated members of the winning faction.

The incentive experiments rerun the same starting villages under each offer. The prize experiment changes the coins a winning participant receives. The timing experiment changes when the invitation arrives relative to supper. The first evening shows which individuals change their answers from identical starting conditions. Subsequent days include the consequences of earlier choices, including inherited cash, trust, and purchases.

### Matched prize and timing experiments

Each condition covers 240 evenings, from the same 60 starting villages run for four days. Missed suppers and purchases count individual residents.

| Offer | Games started | Evenings cancelled | Missed suppers | Goal purchases |
| --- | ---: | ---: | ---: | ---: |
| 4 coins at 17:00 | 2 | 238 | 78 | 101 |
| 12 coins at 17:00 | 45 | 195 | 243 | 180 |
| 8 coins at 17:00 | 29 | 211 | 202 | 150 |
| 8 coins at 19:00 | 104 | 136 | 85 | 204 |

On the first evening, raising the prize changed 125 individual refusals into acceptances. Moving the eight-coin invitation later changed 52 refusals into acceptances and four acceptances into refusals. All eight villagers had at least one history in which they changed their answer under each intervention. An accepted offer starts a game only if all eight reach the hall before the deadline.

The forecasting experiment fits a separate classifier for each question. It splits by entire village history. At invitation time the classifier can use the offer and visible resident state. At first dawn and before each vote it can also use the public match events available by that instant. The disclosures available only to the referee and future votes are excluded. The comparison always predicts the most frequent class from the fitting set. The results file also records probabilistic forecast error alongside the error from always using the fitting set's class frequencies. [Experiment code](study_village.py) · [Measured results](results/village-study.json)

### What a spectator could predict

The models fitted 180 four-day histories and were tested on 120 fresh four-day histories spread across six prize and timing combinations. Of the 480 test evenings, 364 were cancelled. Mafia won 99 games, Town won 16, and one reached the time limit as a draw.

| When | Prediction | Public model | Most-common baseline |
| --- | --- | ---: | ---: |
| Invitation | One resident arrives | 87.1% | 78.5% |
| Invitation | Exact attendance choices of all eight | 42.5% | 24.2% |
| Invitation | A game starts | 84.8% | 75.8% |
| First dawn | Winning faction or draw | 83.6% | 85.3% |
| First dawn | First ballot outcome, including no elimination | 77.6% | 78.4% |
| Before each ballot | Ballot outcome, including no elimination | 65.1% | 67.5% |
| Before each ballot | Winning faction or draw | 83.2% | 83.2% |

Mafia was the easy faction prediction. Most ballots eliminated nobody. For a separate test of *who* would go out, a candidate-level model ranked the living villagers using only the available public evidence. Among the 25 first ballots that eliminated someone, its first-dawn guess identified the victim 20.0% of the time, versus 12.0% for the most frequently eliminated eligible villager. Among all 135 ballots that eliminated someone, the pre-vote ranking identified the victim 72.6% of the time, versus 23.7% for that baseline. Those conditional figures describe target identification when an elimination actually occurred. Predictability depends strongly on when the spectator makes the call.

## Reproduce the runs

The simulation uses the lab's Python environment. The spectator uses Pygame. The forecast study also uses scikit-learn.

```powershell
python -B train_village.py --out results/repeat-village-policies.json
python -B study_village.py --checkpoint results/repeat-village-policies.json --out results/repeat-village-study.json
python -B -m unittest -v
```
