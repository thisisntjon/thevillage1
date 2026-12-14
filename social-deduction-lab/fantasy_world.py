"""Set a fantasy stage before a take. Only the role's card enters the actor brief."""

from random import Random

from story_engine import NAMES


ROLES = (
    "dwarven runesmith of the Lantern Guild",
    "human paladin and keeper of the bronze gate",
    "elven ranger and sworn keeper of the trails",
    "half-elven wizard of the royal star archive",
)


def _history(seed, seats, names):
    rng = Random(f"lanternhold/history/v1/{seed}")
    founding = rng.randrange(412, 569)
    years = [founding]
    for span in ((4, 8), (8, 16), (12, 23), (34, 68), (2, 5)):
        years.append(years[-1] + rng.randint(*span))
    toll = seed % 2 == 1
    river = rng.choice(("Wrenwater", "Silver Beck", "Greywater"))
    realm = "the Lantern March" if seed == 17 else rng.choice(("the Cinder March", "the High March", "the March of Larch"))
    loss = rng.choice(("flood", "rockfall"))
    lost_road = "the ferry road" if loss == "flood" else "the slate causeway"
    pact = ("The silver dragon lent the Lantern Guild a coin from her hoard. Its impression was set into "
            "the bronze gate, and the guild sealed the smaller ash postern with a separate rune."
            if toll else "The silver dragon gave the Lantern Guild a wick spun from her mane. The guild "
            "lit its bronze gate with the gift and fitted two lamp cups to the smaller ash postern.")
    disaster = (f"A spring flood on the {river} swallowed the ferry road. The hill villages began sending "
                "their winter patrols over the high pass." if loss == "flood" else
                "A rockfall cut the slate causeway in two. The hill villages began sending their winter "
                "patrols over the high pass.")
    world_id = f"lanternhold-v1-{seed}"
    events = []

    def record(key, year, text, parents=()):
        event_id = f"{world_id}/{key}"
        events.append({"id": event_id, "year": year, "text": text,
                       "causes": [f"{world_id}/{parent}" for parent in parents]})
        return event_id

    record("founding", years[0], f"Dwarven delvers roofed the old stairs above the {river}. The first "
           "Lanternhold sheltered miners on one side of the ridge and a young silver dragon on the other.")
    accord = record("accord", years[1], pact, ("founding",))
    charter = record("charter", years[2], "The hill villages joined the gate defense on one condition. "
                     "Their guides would have a voice in the roads the new king chose to keep open.",
                     ("accord",))
    chart = record("chart", years[3], "The king's wizard bound the hill roads into a silver star map. "
                   "The temple copied its instructions onto two leaves. The crown kept one and the archive kept the other.",
                   ("accord", "charter"))
    record("road", years[4], disaster, ("charter", "chart"))
    watch = record("watch", years[5], "The high-pass patrol moved its blankets to the old cistern. The coal carriers "
                   "started using the lower switchback beneath the star archive.", ("road",))

    facts = []

    def fact(slug, keeper, source, event_id, text):
        facts.append({"id": f"{world_id}/fact/{slug}", "keeper": seats[keeper],
                      "source": source, "eventId": event_id, "text": text})

    fact("postern", 0, "Master Hesta's brass rubbing of the ash postern", accord,
         "The ash postern opens for the dragon's coin if a willing guarantor stands under the borrower's rune until dawn."
         if toll else
         "A volunteer can carry a spark from the gate through the ash postern to the dragon's outer lamp and tend it until dawn. The inner ward stays lit.")
    fact("charter", 1, "a countersigned gate charter in the paladin's sword case", charter,
         "The gate charter puts the bronze lever in the paladin's keeping. Its second line gives the star map's last word to the keeper of trails.")
    fact("cistern", 2, f"{names[2]}'s trail survey of the old cistern", watch,
         "The old cistern above the lost road has a roof and a spring. Its emergency ladder stops seven rungs short of the lower path.")
    fact("gate-light", 3, "a burn mark and a ward diagram in the royal spellbook", accord,
         "Pouring the thirteenth lantern into the gate lever opens the great doors. Its light cannot guard the hold again until the new moon.")
    fact("map-forge", 0, "a silver offcut in the Lantern Guild assay chest", chart,
         "The star map and the gate are cast from the same silver. A road rubbed off the map leaves a scar on the plate.")
    fact("map-margin", 3, "the archive's surviving leaf of the mapwright's instructions", chart,
         "The crown's map can keep two roads if a guide signs its margin and walks the second route each new moon for a year."
         if toll else
         "The crown's map can keep two roads if a volunteer leaves their own way home in its margin for a year. Their front door goes blank on every chart.")
    return ({"id": world_id, "name": realm, "stronghold": "Lanternhold", "year": years[-1] + 1,
             "chronicle": events, "facts": facts}, toll, lost_road)


def _gate(toll, lost_road, names):
    smith, paladin, ranger, wizard = names
    route = ("pay the dragon's coin and stand surety in the ash postern until dawn" if toll else
             "carry a spark out to the dragon's lamp and tend it until dawn")
    token = ("A hoard-coin lies in the copper dish below the dragon's claw." if toll else
             "An empty travelers' lamp swings from a hook below the dragon's claw.")
    return {
        "slug": "thirteenth-lantern", "title": "The Thirteenth Lantern", "owner": 1,
        "opening": f"At Lanternhold, three sentries from the ridge above the ruins of {lost_road} knock on the bronze doors with the "
                   f"butt of a broken spear. Snow is filling their boot tracks. Inside, twelve sconces are dark. "
                   f"The thirteenth lantern burns in {paladin}'s hand. {token}",
        "rule": "The lantern wards the sleeping village. Pour its light into the bronze lever and the great gate will open, leaving the village unwarded until the new moon.",
        "question": "What does a sworn protector owe the people on the other side of the gate?",
        "motives": ["My grandmother cut the ash postern's rune. That is her maker's mark under the dragon's chin.",
                    "I swore my oath under that lamp. One of the sentries outside taught me the words.",
                    "I laid those three bedrolls in the cistern myself. There were four of us on that patrol once.",
                    "Every hearth in the village burns below this ward. My sister keeps the lowest one."],
        "questions": [f"{paladin}, did your oath name the village, or everyone who keeps its watch?",
                      "If I let that light go, who goes into the village and tells them why?",
                      f"{paladin}, would you send our watch back up the ridge in this snow?",
                      f"{paladin}, what are you willing to put between those hearths and the dark?"],
        "stances": ["keep", "keep", "risk", "risk"],
        "press": ["Leave the ward lit. I have seen the empty sockets after an opening.",
                  "Keep the lever down. I pledged the ward light to the whole village.",
                  "Lift the great gate. Their boots are filling with snow while we count hearths.",
                  f"Spend the lantern, {paladin}. I'll go wake every house the ward used to guard."],
        "asides": ["Someone polished the dragon's teeth and left the rain groove full of grit. That's how you know a king is coming.",
                   "My old teacher used to rap three times and then say, 'That's four, if anyone asks.'",
                   "Snow gets into a bedroll faster than an apprentice who owes you money.",
                   "My master called it a modest enchantment. He always said that from indoors."],
        "offers": [f"I'll {route}. My apprentice can take the guild key home without me.",
                   f"I'd {route} myself, if I could leave the great lever unattended.",
                   f"I'll {route}. Give my dawn patrol to the youngest of the three.",
                   f"I'll {route}. My sister can light the hearth without me for one morning."],
        "after_offer": [f"At first light {smith}'s apprentice opens the guild with the heavy key hanging to her knees.",
                        "The oathkeeper's name stands beside the watch entry in the dawn roll.",
                        f"The youngest sentry takes the dawn patrol and leaves {ranger}'s warm gloves on a hook.",
                        f"{wizard} finds a little jar of cold breakfast waiting beside the ash door."],
        "scenes": [
            {"title": "Three knocks in the snow", "opening": token + " One of the sentries taps out the old watch call.",
             "pressure": "The last knock is so faint that the four adventurers lean in to hear it.",
             "goal": "Get a witness to bring a piece of the hold's history into the room."},
            {"title": "The price of the ash door", "opening": f"Behind a shield rack, {smith} wipes frost off the smaller door. A thin line of lamplight escapes around its hinge.",
             "pressure": "A gloved hand pushes a watch badge under the door. The cord is still tied around a wrist outside.",
             "goal": "Give someone a chance to volunteer for the ash door and name what the duty will cost."},
            {"title": "The lever and the oath", "opening": f"{paladin} sets one hand on the great lever. From the village an oven bell marks the change of watch.",
             "pressure": f"Snow begins to settle in the hinge. One more gust will bury the little door. {paladin} has to answer.",
             "goal": "Let the oathkeeper decide which promise to keep and show who lives with the cost."}],
        "endings": {
            "keep": {"title": "A watch call in the dark", "act": f"The lamp stays here. {ranger}, call the trail marks to the nearest shelter. I'll keep answering until they reach cover.",
                     "text": f"Three spear butts rap once from the cistern. {paladin} repeats the signal until dawn. The village sleeps behind its ward."},
            "risk": {"title": "Hearths without a ward", "act": "I swore to keep watch for them too. Open the great gate. Give me the last light.",
                     "text": f"The sentries stumble inside. Above the lowest roof the ward winks out. {paladin} carries the empty lantern through the streets, knocking at every door."},
            "third": {"title": "A lamp on either side", "act": f"The sentries come in through the ash door. Take your place. You have my word I will witness the bargain to {route}.",
                      "text": "The ash door swings just wide enough for three dripping cloaks. The lantern above the village keeps burning. In the dawn roll the guild leaves a line for the name of the volunteer."},
        },
        "intent": {
            "keep": "Follow a paladin who keeps a village ward burning and must guide three comrades to refuge from behind a locked door.",
            "risk": "Follow a paladin who spends a village's last ward light to admit three sentries, then walks the unguarded streets to answer for it.",
            "third": "Bring three sentries to a paladin's locked gate. Let the party uncover the older ash-door bargain, and end with one adventurer paying its price so the village keeps its light."},
        "slugs": ("postern", "charter", "cistern", "gate-light"), "clue": 0,
    }


def _map(toll, lost_road, names):
    smith, paladin, ranger, wizard = names
    price = ("sign the margin and walk the pass each new moon for a year" if toll else
             "put the chart of my own front door in the silver margin for a year")
    cost = ("The guide owes twelve nights to the pass." if toll else
            "For a year the guide must ask someone to walk them home.")
    return {
        "slug": "road-in-silver", "title": "The Road Under the Silver", "owner": 2,
        "opening": f"Under Lanternhold's star archive a silver map shows the well road in blue fire. With {lost_road} gone and the lower switchback iced over, "
                   "six coal carriers tried the high pass. Now they're stranded in a bank of mist. "
                   f"A survey needle in {ranger}'s hand can restore the pass. Every well keeper in the valley knows which blue line it will rub out.",
        "rule": "The silver map keeps the roads it shows passable through the mountain mist. Restoring a lost road normally erases the oldest route still on the plate.",
        "question": "Who gets to draw a safe road, and whose journey becomes harder when they do?",
        "motives": ["I hammered that silver thin in the guild school. Erase a road often enough and you see the stone through it.",
                    "The well keepers bring water to our gates. I drink from their buckets on every watch.",
                    "The carriers followed my chalk signs up the pass. They expect me to bring them back.",
                    "The crown copied only the handsome leaf of the mapwright's book. My teacher kept the ugly one."],
        "questions": [f"{ranger}, have you told the carriers what happens to the wells if you bring their road back?",
                      f"{ranger}, who will walk with the bucket children if their blue line disappears?",
                      "Will someone tell me a price I have the right to pay?",
                      f"{ranger}, did the first guide leave you any instructions for the empty margin?"],
        "stances": ["keep", "keep", "risk", "risk"],
        "press": ["Keep the well road on its old line. I saw a child slip on that bank at noon, when the markers were still bright.",
                  "Keep that blue road. No knight has the right to trade the valley's water for his winter coal.",
                  "Bring the pass back. The route was mine when the carriers took it.",
                  "Draw the pass back in. Six letters came down on a kite this morning. Every one asked for the road home."],
        "asides": ["An apprentice once polished a lake off this plate. The fishermen still send him bills.",
                   "A knight in full parade armor makes a remarkably poor well bucket.",
                   "I can spell 'north' in six trail hands. Nobody ever asks me how to spell 'sorry.'",
                   "The king pays by the mile of map ink. When the river bends, I eat well."],
        "offers": [f"I'll {price}. Hang my guild apron on the survey peg until the debt is paid.",
                   f"I'll {price}. My shield can stay at the lower gate when the road needs me.",
                   f"I'd {price} if a guide could countersign their own survey.",
                   f"I'll {price}. My class can read their stars by another lamp."],
        "after_offer": [f"{smith} hangs a small brass compass beside the guild hammer.",
                        f"{paladin} hangs a shield on the survey peg and asks for walking boots.",
                        f"{ranger} copies the newly drawn margin in a field book.",
                        f"{wizard} leaves a note on the classroom door asking the students to look up at the real sky tonight."],
        "scenes": [
            {"title": "The mark of a missing road", "opening": f"{ranger} puts the survey needle against the place where the ridge road used to be. A bead of blue fire jumps onto its point.",
             "pressure": "From the archive's skylight the carriers' little kite is just visible.",
             "goal": "Get a witness to say what the map, its charter, or the refuge can actually do."},
            {"title": "A name in the margin", "opening": f"The old silver rim lifts at one corner. {wizard} slides a folded archive leaf into the light.",
             "pressure": "At the well road a girl fills two buckets before the blue line moves.",
             "goal": "Find someone prepared to carry the survey cost in their own name."},
            {"title": "Where the needle falls", "opening": "The first mountain star appears in the skylight. The plate will hold the next stroke for a year.",
             "pressure": f"The six carriers turn their kite broadside to the star. {ranger} steadies the needle.",
             "goal": "Let the sworn keeper of trails choose which journeys the map will preserve."}],
        "endings": {
            "keep": {"title": "The well road stays blue", "act": "Keep the old line. Send my trail marks back on the kite. I will carry supplies up to the carriers myself.",
                     "text": f"Blue light settles back over the wells. At the stair {ranger} fills a pack with oat cakes, chalk, and six letters from home."},
            "risk": {"title": "A path bought with water", "act": "I'm drawing the pass. Put ropes at the well road before the mist takes the markers.",
                     "text": "Six coal carts begin to trundle down the bright new track. The well keepers tie their buckets together and feel their way along the unlit bank."},
            "third": {"title": "Two roads on one plate", "act": "The well road stays. Draw the pass beside it. The name in the margin will be yours, and I will witness the bargain.",
                      "text": "Two blue lines burn side by side. The coal carriers send down their kite with six names on the tail. " + cost},
        },
        "intent": {
            "keep": "Put the fate of a winter pass in a ranger's hands. Show who depends on the well road, leave it on the map, and ask the ranger to take personal responsibility for the stranded carriers.",
            "risk": "Ask a ranger to restore a pass for six coal carriers. End with the carriers returning and the well keepers navigating a familiar bank without their guiding lights.",
            "third": "Bring a ranger to a silver map that seems to demand one lost road for another. Let an old surveyor's clause and a volunteer's costly promise keep both roads alight."},
        "slugs": ("map-forge", "charter", "cistern", "map-margin"), "clue": 3,
    }


def make_plan(world_seed: int, chapter: int = 1):
    """Return the DM's complete canon and plan, plus a role-card premise for the theatre."""
    if type(world_seed) is not int or not 0 <= world_seed <= 2**53 - 1:
        raise ValueError("World seed must be a nonnegative safe integer.")
    if type(chapter) is not int or chapter not in (1, 2):
        raise ValueError("Choose chapter 1 or 2.")
    seats = list(range(len(NAMES)))
    if world_seed != 17:  # Keep the illustrated company's casting for the opening showcase.
        Random(f"lanternhold/casting/v1/{world_seed}").shuffle(seats)
    names = [NAMES[seat] for seat in seats]
    role_order = sorted(range(len(seats)), key=seats.__getitem__)
    world, toll, lost_road = _history(world_seed, seats, names)
    setup = _gate(toll, lost_road, names) if chapter == 1 else _map(toll, lost_road, names)
    indexed = {f["id"].split("/")[-1]: f for f in world["facts"]}
    selected = [indexed[setup["slugs"][role]] for role in role_order]
    target = ("keep", "risk", "third")[(world_seed + chapter - 1) % 3]
    roles = [{"seat": seat, "name": NAMES[seat], "role": ROLES[role], "motive": setup["motives"][role],
              "privateFactId": selected[seat]["id"]} for seat, role in enumerate(role_order)]
    acts = [{"number": i, "title": scene["title"], "pressure": scene["pressure"],
             "goal": scene["goal"], "criterion": criterion}
            for i, (scene, criterion) in enumerate(zip(setup["scenes"], ("disclose", "offer", "resolve")), 1)]
    intended = setup["endings"][target]
    brief = {"title": setup["title"], "summary": setup["intent"][target], "question": setup["question"],
             "roles": roles, "acts": acts, "intendedEnding": {"key": target, "title": intended["title"],
             "text": intended["text"]}, "opening": setup["opening"], "owner": seats[setup["owner"]]}
    premise = {key: setup[key] for key in ("title", "opening", "rule", "endings")}
    for key in ("motives", "questions", "offers", "stances", "press", "asides", "after_offer"):
        premise[key] = [setup[key][role] for role in role_order]
    premise.update(id=f"{world['id']}/{setup['slug']}", roles=[ROLES[role] for role in role_order],
                   owner=seats[setup["owner"]],
                   facts=[{"factId": f["id"], "text": f["text"], "unlock": i == seats[setup["clue"]]}
                          for i, f in enumerate(selected)],
                   scenes=[{k: scene[k] for k in ("title", "opening", "pressure")} for scene in setup["scenes"]])
    return {"world": world, "brief": brief, "premise": premise}
