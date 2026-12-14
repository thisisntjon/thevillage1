# The meeting in Night Ledger

Open either replay, press **Play**, and pick someone to trust before you see the ballot. **Next** steps through the public remarks. Once the vote is in, **Inspect the exchange** opens the private accounts. Rewinding puts you back in the public meeting. Each replay is a self-contained HTML file. [Meeting one](results/debate-survived.html) · [Meeting two](results/debate-exposed.html)

For a fresh village, open the Windows launcher and press **Run**. The eight residents still decide whether to attend. They bring their hunger, fatigue, relationships, prize, and personal attitudes about winning and losing into the hall. Listening in the hall reveals what was said, who was addressed, which remark they answered, and how much time remains. [Run Night Ledger](Watch-Night-Ledger.cmd) · [Public meeting view](results/debate-room.png) · [Village life and attendance](FEAR.md)

## What a resident can do

An accusation can give its subject the floor. A question can bring the person it addresses back to answer, and the questioner can follow up. A reply costs time, so someone else can lose their chance to speak. The discussion lasts at most 22 game minutes. Residents can also let their turn pass or abstain on the simultaneous ballot. A strict majority is required for an elimination.

Each speaker selects a strategy, a person to influence, and a desired change in that person's opinion. A Mafioso can cite their real vote and invent a town-minded reason for casting it, clear a partner with a fabricated check, or accuse a partner to look independent. A Detective can hold back a genuine result. A listener who is the actual Detective has grounds to discount a rival claim that other Town residents lack. A guilty resident can join an accusation for strategic reasons even while privately knowing it is false.

Comfort is specific to the resident and the dealt role. A speaker's usual pace, improvisation, pressure from questioning, fatigue, and a noisy component affect their delivery. An honest resident can hesitate. The clock and the visible delivery cues come from the simulation. Dialogue uses authored phrases with actual names, ballots, nights, and referenced remarks. The available strategies, numeric cue model, and evidence rules are hand-coded. [Speaker choices](debate_speaker.py) · [Listener beliefs](debate_listener.py)

Each resident trained a separate speaking policy over 240 games, updating the strategies they actually used from their own faction outcome. Each listener learned their own history of familiar speakers, including what their previous claims sounded like and which claims later checked out. An unverifiable private motive stays unknown. A role reveal establishes whether a claimant had investigative authority. It does not establish what a real Detective saw on a particular night. Fresh games use the saved individual policies and continue learning during the season. [Individual checkpoint](results/debate-policies.json)

## Matched experiments

The evaluation ran the ordinary village clock until all eight NPCs arrived for their first game. There were 35 cancelled evenings before those meetings across 240 fresh village histories. All 240 villages eventually played within ten days. Each meeting was then run under each condition using the same villagers, role deal, seat assignments, private needs, trust, random streams, and opening ballots. In the speeches condition residents take the floor and can listen, but nobody gets a reply or follow-up. Under silence, the same discussion time passes before voting. Differences after the first ballot can include consequences of earlier votes. [Study and reproduction code](study_debate.py)

| Per 240 games | Interactive debate | Speeches | Silence |
|---|---:|---:|---:|
| Town wins | 75 | 87 | 5 |
| Mafia wins | 129 | 150 | 147 |
| Draws | 36 | 3 | 88 |
| Individual ballots different from their opening intention | 1,879 / 4,062 | 2,008 / 3,366 | 0 / 4,969 |

Interactive debate changed the first elimination or no-elimination result in 190 of the 240 matched games compared with speeches, and in 130 compared with silence. Town won more often with speeches. Both factions also drew more often during interactive games as the clock expired. With the same trained listeners and fresh speaking policies, 35 of the 240 opening remarks differed from the trained speakers' choice.

Removing one exchange at a time changed at least one final ballot in **1,100 of 2,106 exchanges (52.2%)**. In **490 (23.3%)** it changed who was eliminated or whether the meeting ended without a majority. An exchange here is a remark together with its linked replies in that meeting. The other remarks and the time available stay fixed.

### Who believed a bluff

The figures below count opening fabrications about a Detective check or a recorded vote. They exclude subjective hunches, uncheckable excuses, and repetitions of the same lie in an answer.

| Events in 697 interactive meetings | Count |
|---|---:|
| Fabricated claims | 435 |
| Intended listener credited the claim and moved belief in the intended direction | 293 |
| Intended listener immediately switched their intended ballot in that direction | 118 |
| Fabrications the room directly questioned or challenged | 262 |
| Questioned fabrications explicitly sustained through the ballot | 74 |
| Questioned fabrications exposed by a public record or retraction | 72 |

“Sustained” requires a matching false answer under questioning, uptake by the intended listener, a final ballot compatible with the objective, and no recorded exposure. “Exposed” requires a factual contradiction or an admission linked to the original claim. Sixty-four of the 72 exposures had a contradictory public ballot. A dodge or an unresolved exchange can satisfy neither definition. Jun persuaded the intended listener on 47 of 64 fabricated claims. Inez did so on 24 of 49. Those are observed frequencies across different situations. [Full study and per-resident counts](results/debate-study.json)

### Can the villagers read tells?

On 6,567 listener predictions about claims that were unresolved when heard and subsequently checkable, a claim-type prior plus the public voting record scored **0.2608** Brier loss. Adding trust and the speaker's record on similar claims improved that to **0.2473**. Adding learned hesitation and specificity worsened it to **0.2539**. Lower scores are better. The observed increase in loss was 0.0066, with a village-resampled 95% interval of 0.0030 to 0.0100. Multiple listeners sometimes evaluated the same claim. Only claims they could later verify entered this calculation.

Delivery still mattered to behavior. Disabling its use changed 180 of 1,720 first-meeting ballots across matched villages. A tell could sway a particular resident even though the more reliable guide on average was what that neighbor had previously said and done. [Paired conditions and forecast errors](results/debate-study.json)

## Reproduce

Run from the social-deduction-lab directory. The training and study use the Python standard library. The live village spectator uses the existing Pygame installation.

```powershell
python -B study_debate.py --train 240 --villages 240
python -B -m unittest -q
python -B village_view.py
```

The two published replays were selected from the held-out interactive meetings for a recognizable exchange that affected the ballot. Their annotations replay each listener's opening state, remove the cited exchange and its linked replies, and hold the other utterances fixed. They measure the effect of the words that were actually spoken. How the room would have improvised new dialogue in their absence is a different question.
