# Everyday objects in Night Ledger

Open the [evening replay](Replay-Village-Evening.cmd), choose **Load cast → Original cast · Seed 27**, then evening **2**. Choose **Breakfast & rolls**, then **Follow an object**. On evening **3**, the same picker includes Inez’s bicycle and its trips. **Personalities** shows the assumptions shared by all eight villagers.

## What everyone starts with

All eight recognize their neighbors, have similar bodies and village dress, know what plates and gravity do, and value making the village a good place to live tomorrow. Familiarity starts at 0.65 for every pair. The pair’s previous gifts increase familiarity. Each villager also has their own needs, temperament, memories and practical trust in each neighbor. A familiar face identifies who did something. The villager must interpret why.

These are authored starting assumptions. The residents have no simulated childhood or learned visual recognition. The map uses the same human figure for each villager, with colors and numbers for the spectator.

## Two objects with different consequences

| Object | What actually happens | What an observer can measure |
| --- | --- | --- |
| Breakfast roll | Each diner gets one identifiable roll. Only its holder can keep it, pass it to a diner at the table, or release it. A plate supports a roll. Releasing it from a height puts it on the floor. Food affects hunger when its holder finishes eating. A diner who leaves mid-meal leaves their portions behind. | Every transfer has a time, object and recipient. The giver records why they chose it. The recipient forms their own interpretation from their shared history and practical trust. The receipt records trust and effective composure immediately before and after. |
| Inez’s bicycle | When Inez can pay 31 coins at the market, she acquires the bicycle. It stays with her. For each trip she compares walking and riding, including the time to unlock and park. She rides when it gets her there sooner. | Each departure has a location, destination and two time estimates. The village schedules the actual arrival using the chosen duration. A diversion can change where she eventually arrives. |

On evening 2’s following morning, Rowan gave Inez a roll at 07:05. She remembered him sharing food before. Her practical trust in him went from 0.593 to 0.639. Her effective composure went from 40.97 to 43.81. Her authored composure was 39. She ate that same roll at 07:23. At 07:35 she bought the bicycle. Her first ride to the mill took 24 minutes. Walking from the same point in the same conditions would have taken 32.

Repeated gifts have diminishing effects. The temporary composure increase is capped at 12 points above the authored slider and halves every 12 village hours. It feeds into later mood and debate. Practical trust tracks this particular relationship and influences later meal decisions. A gift does not directly change the recipient’s opinion about whether the giver is Mafia.

The breakfast policy currently chooses between keeping and sharing. Dropping is a tested physical action. Other personal purchases still use the existing village economy. The bicycle is the first durable purchase with its own use and custody history.

## How the automated balance check works

Run `python -B study_objects.py` from this directory to generate a report. Add `--apply` to publish the strength that passes validation for newly started villages. A seeded replay carries the strength of the original run. [Run balance checks and apply](Calibrate-Village.cmd) · [Measured results](results/object-balance.json)

1. **Declare an observable target.** This experiment asks what makes a gift noticeable while preserving the resident’s personality. The design target is a median change of 3 points on the 100-point effective composure scale. The acceptance range is 1.5–4.5 points with a 95th percentile of at most 6. These numbers are design choices.
2. **Change one rule across matched worlds.** Five gift strengths share 24 calibration histories, their deals, weather, jobs and offers. Zero strength provides the control. Food, decisions and memories still work there. The script selects the passing setting nearest the target. Faction wins and attendance have no weight in that choice.
3. **Check new histories and longer runs.** The selected strength and zero control each run on 24 fresh six-day villages and four further 28-day villages. An independent check reconstructs custody from public movements. It checks consumption, duplicate ownership, bicycle use, a corresponding impact for every gift, bounds on the effects, and preservation of the base sliders. The report records holdout behavior even if validation fails.
4. **Report patterns that need a designer’s judgment.** The check flags sharing above 90% and frequent gifts into relationships already close to maximum trust. These are diagnostics. They cannot alter an individual’s roll, ballot or game result.

| Selected strength of 1.0 | Six-day holdout | 28-day holdout |
| --- | ---: | ---: |
| Village evenings | 144 | 112 |
| Rolls shared / served | 1,077 / 1,126 | 864 / 878 |
| Median effective composure change per gift | +2.73 | +3.17 |
| 95th percentile change | +3.19 | +3.44 |
| Breakfast choices differing from zero strength, including recipient | 149 / 1,126 | 324 / 878 |
| Evenings with no game | 86 | 73 |
| Physical or response-bound violations | 0 | 0 |

One pattern survived calibration. On the six-day holdout, everyone kept their roll when hunger was at least 66/100, but only 22 of the 1,126 choices occurred at that level. Sharing dominated even with the numerical gift response turned off (1,076 of 1,126). In the longer villages, 171 of 864 gifts ended with practical trust at or above 0.95. A larger or smaller composure change alone cannot resolve whether communal food is too plentiful or trust too easy to accumulate.

To extend the model, give the next object a real location or holder, a small set of legal uses, a scarce consequence, and named witnesses. Add one matched comparison and a way to detect an impossible history. This lets new objects interact through the existing clock, hunger, relationships and decisions without authoring a special rule for every pair of items.
