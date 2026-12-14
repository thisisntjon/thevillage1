# Night Ledger

Night Ledger is an eight-agent social-deduction lab based on the supplied hidden-role rules. Each match deals one Godfather, one Mafioso, one Detective, one Doctor, and four Citizens. Cards are shuffled for each game. Agents receive their own role, the public record, and role-specific private information.

**Watch the bellmaker’s funeral.** Mira, Rowan, Inez and Theo perform a three-scene fantasy with a local AI dungeon master. Watch their first take, rehearse the cast, then step through two performances of a new ferry story side by side. [Open the story theatre](Watch-Bellmakers-Funeral.cmd) · [Experiment and results](STORY-THEATRE.md)

**Meet a new village.** Each fresh village draws eight named residents with occupations, work histories, purchase goals, and seven individual personality sliders. Every villager starts with humor between 56 and 68 on a 100-point scale. Each has a different comic style. Select **New village** in the browser or **Run** on the native map for another cast. Reusing a generated seed reproduces the starting cast and village calendar. The cast stays together as days pass and roles change. [Open Night Ledger](Replay-Village-Evening.cmd)

**Watch the mill shift.** Open **Mill shift**, pick a pair and press **Play**. The workers decide privately whether to clean. In one replay this is their final batch together. In the other they have a 75% chance of returning together for another batch. Expand a worker’s explanation after payday to see what they expected when they picked up the broom or walked away. To change one worker’s sense of humor, edit their slider in **Personalities** and choose **Watch their mill shift**. [Experiment and measured examples](SOCIAL-SCENARIOS.md)

**Try the four-villager prisoner’s dilemma.** Open **Prisoner’s dilemma** to browse 100 measured personality arrangements for Mira, Rowan, Inez and Theo. Watch any two play four rounds. Move a slider and rerun the same pairing to see whose choice changes first. [Design and results](SOCIAL-SCENARIOS.md#four-villagers-and-100-personality-arrangements)

**Compare trained villagers.** From **Prisoner’s dilemma**, open the training comparison. Choose an unseen personality arrangement, then switch between training one villager and training all four. Watch what happens to personal earnings and to the pair’s willingness to cooperate. [Training results](SOCIAL-SCENARIOS.md#learning-from-repeated-dilemmas)

**Replay the late bicycle.** Open **Late bicycle** and press **Play**. Watch one lender wait for a bicycle, hear the borrower’s explanation and miss the start of a shift. Follow the two versions of the lender into tomorrow’s request. You can rewind to see what each knew when they made up their mind. [Bicycle experiment and replay seeds](SOCIAL-SCENARIOS.md#experiment-2--the-late-bicycle)

**Follow an object.** In the evening replay, jump to breakfast to follow a single roll from one neighbor’s plate to another. Inspect the recipient’s interpretation and the measured effect on trust and composure. Follow Inez’s bicycle on a later evening to see how an owned object changes the village clock. A repeatable balance check tunes the social response and flags patterns such as nearly everyone sharing. [Object rules and balance results](OBJECTS.md) · [Open the replay](Replay-Village-Evening.cmd)

**Replay the same evening.** Start the local browser viewer, change the featured villager’s supper or assertiveness, and press **Play**. Both paths share a clock. Step through the hall debate, rewind a remark, or jump to breakfast to see who keeps a roll and who shares it. The **Personalities** tab shows each villager’s history, job, goal, and editable sliders. [Open the evening replay](Replay-Village-Evening.cmd)

In the native village viewer, **P** opens the current seeded evening. To see the original Inez example with a 40-coin game at 19:00, choose **Load cast → Original cast · Seed 27**. Entering 27 in the seed field generates a new set of characters for that seed. The browser viewer uses the Python standard library. You can also start it from this directory with `python -B personality_lab.py`.

### What changes across the two paths

The village runs up to the minute before supper or the invitation, whichever comes first. Both copies inherit all eight villagers, their private memories and learned strategies, the scheduled work, household events and role deal. The supper comparison changes the featured villager’s decision at the tavern. Eating takes 25 minutes and costs two coins. If the villager cannot reach the table or finish, the event history records what happened. The assertiveness comparison changes just their slider at that moment. Meals and attendance then unfold under the usual rules. Both paths continue until 07:30 the next day, even if the hall stayed empty.

Cast edits apply from day one in *both* paths. **Save cast** stores the identities and your slider settings. **Load cast → Saved cast** reuses them, or launch the native village with `Watch-Night-Ledger.cmd --saved-cast`. Older slider-only saves reopen with the original identities. **New village** always makes a fresh cast. Generated villagers inherit individually trained strategy priors and develop their own knowledge of familiar voices as they hear and verify claims. A generated seed link reproduces the unedited starting profiles. The local settings file is `settings/personality-cast.json`.

| Slider | Where it shows up |
| --- | --- |
| Attention | How many earlier remarks a speaker considers and how much weight a listener gives a verified mismatch. |
| Improvisation | Willingness to invent a claim and ability to sustain it under questioning. |
| Assertiveness | Who asks for the floor and how readily they press a claim. |
| Tact | Whether a question sounds considerate or blunt and how willing someone is to give a neighbor a hearing. |
| Composure | How much hunger, low energy and pressure affect the villager’s mood. |
| Humor | Willingness to crack a joke during a meeting or after mill pay is revealed. At the mill it also affects how the villager receives a neighbor’s joke. |
| Forgiveness | How costly a retraction is to credibility and how recent conflict figures in sharing a meal. |

All eight share the belief “I want this village to be a good place to live tomorrow.” It gives helping a neighbor some value. At the communal breakfast they weigh sharing against their own appetite, relationships and memories of what they witnessed. Their choices move real portions of food and can affect the recipient’s trust. The starting profiles, action rules, dialogue templates and weights for needs and generosity are authored. The village reuses its individually trained policies. Speakers learn from their own game rewards, and listeners update their judgments when later public evidence checks a claim.

<details>
<summary>What happened on seed 27, evening 2</summary>

Inez starts at home at 17:59 with 17 coins and assertiveness 45. After supper she asks Theo to point to the evidence against her. Without supper she asks more bluntly. The first ballot goes the same way in both games. At 07:05, fed Inez gives Mira a roll and recalls Mira defending her. Hungry Inez keeps her roll.

With supper unchanged, raising her assertiveness to 90 makes Inez question Mira earlier. Five villagers vote Inez out on the first ballot. Town goes on to win. At breakfast Inez offers Theo her roll because he kept his promise. His promise was to vote for **her**. The breakfast decision uses her own memory of that public remark and the ballot. This example was selected to show consequences from both controls.

</details>

**Watch the meeting.** Press **Run** for a fresh autonomous village, or open either short replay in a browser. Follow the testimony and decide whom you believe. After the ballot, select **Inspect the exchange** to see the speaker's private information, each listener's response, and the result of replaying the ballot with a particular exchange removed. [Run Night Ledger](Watch-Night-Ledger.cmd) · [Meeting one](results/debate-survived.html) · [Meeting two](results/debate-exposed.html) · [Debate study](DEBATE.md)

The village edition lets you watch these eight NPCs work, eat, spend their earnings, and decide whether to meet for Godfather. Select a resident to see how their own experience of refusing, winning, and losing shapes later decisions. [Run the village](Watch-Night-Ledger.cmd) · [Watch the fear replay](Replay-Fear.cmd) · [Fear and learning experiments](FEAR.md) · [Original village experiments](VILLAGE.md)

## Individual competition

Eight persistent competitors each train their own Town and Mafia policy weights. Their seat and temporary allies change between games. Each player earns one point for a faction win, half a point for a draw, and zero for a loss. An eliminated player still earns the result. Points determine the individual standings. This keeps a Doctor's incentive to protect a teammate even when the Doctor expects to die. The policy code interprets the legal actions and evidence. The trainer selects strategies using each player's own points.

The referee holds the deal and resolves simultaneous votes. Before night one, every player receives their seat, private role, public competition rules, and scoreboard objective. Each turn brings legal actions and the public record so far. The Mafia also recognize their teammates. The Godfather receives the Mafioso's private suggestion, the Detective receives private checks, and the Doctor's legal targets reflect prior protections. Public accusations can be lies. The map from seats to competitor identities stays with the referee. Each player receives their own terminal score, including players eliminated before their first turn.

```powershell
python -B isolated_replay.py --checkpoint results/individuals.json
python -B league.py --checkpoint results/individuals.json --out results/repeat-league.json
python -B individuals.py --output results/repeat-individuals.json
```

The isolated replay starts a separate policy process for each seat. Each process receives its own weights and decision inputs. The referee keeps the dealer's randomness separate from the randomness for decisions. Use `--reveal` for the spectator audit after the result. Training and batch evaluation use trusted in-process policy instances for speed. The separate-process replay exercises the private message boundary for the bundled code. Running arbitrary third-party competitors securely would also require operating-system access controls.

The league rotates all eight identities through every seat on each held-out deal. It measures personal improvement by replacing one starting player with its trained version while holding the other seven policies, deal, seats, and decision randomness fixed. Independent deals are the units used for the uncertainty intervals. The head-to-head standings use all eight trained players together.

The hidden-role tests swap two concealed roles and hold the visible history and decision randomness fixed. All 416 compared decisions from the saved policies were identical across those swaps. A constant-payoff control left both starting strategies unchanged when the other seven rewards were unavailable. Repeating the full training run with the trainer consuming only each player's delivered score reproduced all 16 faction-specific weight vectors and every candidate comparison. [Individual learning tests](test_league.py) · [Private observation tests](test_blind.py)

The saved training run evaluated 109,440 matches. Seven of the eight trained players earned more than their own starting policy against the seven fixed starting opponents. Four of their individual approximate 95% intervals were above zero. In the league, every individual played 768 Town games and 256 Mafia games over 128 independently generated deals. NPC 7 led with 288 points in 1,024 matches. Mafia won 978 of the 1,024 matches. [Full standings and paired comparisons](results/individual-league.json) · [Eight-process match with private postgame audit](results/individual-match.md)

## Watch an original faction match

Run these commands from this directory. The lab uses the Python standard library and was tested with Python 3.11.

```powershell
python -B replay.py --checkpoint results/self-play.json --seed 8474
python -B replay.py --checkpoint results/self-play.json --seed 8474 --reveal
python -B -m unittest -v
```

The replay prints public discussion, vote totals, and role flips. `--reveal` adds an audit after the result, including the dealt roles, private Mafia orders, the Doctor's protection, and the Detective's checks. Day discussion uses one structured message per living seat, rendered as dialogue. Speakers can accuse someone, claim a role, and report a real or fabricated investigation result.

[Example match](results/example-game.md) shows a Doctor save, competing Detective claims, and the Town's response at the ballot box. Seed 8474 was selected to illustrate those mechanics.

## Rules

- Play starts at night. The Mafioso privately recommends a target and the Godfather gives the order. A surviving Mafioso inherits the Godfather's action and investigation immunity. The Detective's reports distinguish Mafia from clear, and the Godfather reads clear.
- The Doctor selects a living target before the hit resolves. Consecutive protection of the same player is forbidden. Self-protection is available once. A saved target yields a public dawn with zero eliminations.
- Living players discuss and then vote simultaneously. Elimination takes a strict majority of all living players. Players can abstain. Every eliminated player's role is revealed. The next night begins when the day ends without a winner.
- Town wins by eliminating both Mafia seats. Mafia wins as soon as the living teams reach parity. The simulator records a draw after 12 days if play continues that long.

With a night-first deal and successful Mafia hits, Town can survive one wrong elimination. The second reaches parity immediately.

| Point in the game | Town alive | Mafia alive | Votes needed |
| --- | ---: | ---: | ---: |
| First dawn | 5 | 2 | 4 |
| After the first wrong vote | 4 | 2 | 4 |
| Second dawn | 3 | 2 | 3 |
| After the second wrong vote | 2 | 2 | Mafia wins |

## Reproduce the original faction training

```powershell
python -B train.py --out results/repeat.json
```

Every seat acts from its own observation. The seats on a faction share numerical policy weights, and each role uses the weights for the actions it can take. The starting policies are hand-written heuristics. Population self-play varies how strongly the agents weigh evidence and incentives, including investigation reports, vote records, the risk of claiming Detective, and whom to protect or frame. The only training reward is match outcome. A draw counts as half a win.

Training compares candidates against a frozen mixture of starting, perturbed, and historical opponents on shared deals. Separate validation deals select each checkpoint. Final tests use fresh deals, including independently generated opponents with different policy weights. The checkpoint records the configuration, weights, training scores, validation scores, and paired test results.

## Original faction results on fresh deals

Each comparison uses 1,200 paired deals. Only the faction named in the row switches from its starting policy to its learned policy.

| Faction | Frozen opponent | Starting win rate | Learned win rate | Gain |
| --- | --- | ---: | ---: | ---: |
| Town | Starting Mafia | 12.9% | 23.8% | +10.9 points |
| Mafia | Starting Town | 87.1% | 99.7% | +12.6 points |
| Town | Unseen Mafia variants | 17.9% | 24.2% | +6.3 points |
| Mafia | Unseen Town variants | 90.2% | 98.2% | +8.1 points |

The starting policies already encoded the rules and basic heuristics. After training, Town voted more readily and gave more weight to evidence from prior vote records. Mafia put less weight on the popular target when voting and was more willing to vote against an ally under heavy suspicion. In games between both learned factions, Mafia won 1,133 of 1,200, so the current policies give Mafia a large advantage. [Checkpoint and test details](results/self-play.json)
