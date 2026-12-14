"""A villager's comic delivery, using only the situation they can observe."""

from hashlib import sha256
from random import Random


# Each column answers a different concrete occurrence. A spoken aside never
# changes a ballot claim or the cleanup move that gave the speaker the line.
_MEETING = {
    # Question, challenge, dodge, retraction.
    "Deadpan": ("I'll wait. I've brought my whole chair.",
                "Both versions fit on the page. That's the trouble.",
                "Lovely question. I liked it better unanswered.",
                "My earlier remark is now available as scrap paper."),
    "Wordplay": ("I'm rather attached to the question mark.",
                 "Something here doesn't tally. Quite literally.",
                 "I'll pass. Finally, a motion I can carry.",
                 "Consider that a small-scale remark removal."),
    "Self-deprecating": ("Help me out. My clever face only lasts a minute.",
                         "Usually it's my own notes I can't reconcile.",
                         "If I stall any harder I'll need wheels.",
                         "I'd tip my hat, but my foot's in my mouth."),
    "Mock-official": ("I move that my question acquire an answer.",
                      "One discrepancy, entered in the minutes. It's a tight fit.",
                      "I hereby refer this question to the next available mouth.",
                      "Please file my previous remark under 'Whoops.'"),
    "Tall tales": ("I've seen bread rise faster than an answer in this hall.",
                   "A wagon could turn around between those two accounts.",
                   "I'd sooner teach a hen to whistle.",
                   "I could eat my words and skip supper."),
    "Personification": ("My question would like some company.",
                         "Those two accounts just sat at opposite tables.",
                         "My answer appears to be hiding under the table.",
                         "That sentence has packed its bag."),
    "Gentle teasing": ("I'll trade you this expectant look for an answer.",
                       "Shall we introduce those two versions to each other?",
                       "Your turn again. I'm generous like that.",
                       "Enjoy this moment. You can quote me on the correction."),
    "Literal-minded": ("I've done the asking half. Someone else gets the other half.",
                       "I counted the versions twice. Still two.",
                       "You asked if I'd answer. I can answer that part.",
                       "You can cross it out. I can't physically put it back."),
}

_MILL = {
    # Both cleaned; I cleaned alone; my partner cleaned alone; both skipped.
    "Deadpan": (
        ("Three coins. Apparently sweeping is a team sport.", "Floor's clean. We can eat above it with confidence."),
        ("I've been promoted to both halves of the crew.", "The second broom had a very restful shift."),
        ("Five coins. The floor has an excellent agent.", "I supervised from a safe distance. Very safe."),
        ("One coin each. The flour retains possession.", "The floor looks just how we left it. Remarkable.")),
    "Wordplay": (
        ("Three each. A clean split.", "A sweeping success for both of us."),
        ("I swept the floor. You swept the takings.", "This is what I get for going against the grain."),
        ("You made a clean sweep. I made a clean five.", "Seems my work here was dis-milled."),
        ("With this much loafing we could open a bakery.", "One coin. That's the going rate for self-raising flour.")),
    "Self-deprecating": (
        ("Three each, and I held the broom right side up.", "I think that's my first paid duet."),
        ("If I were any easier to hire I'd sweep for free. Oh.", "I'd count my pay if I had anything to count."),
        ("Five for my extensive experience in standing still.", "My greatest skill turns out to be looking busy."),
        ("Well, I certainly got my coin's worth of sitting.", "I'd hang my head, but there's flour down there.")),
    "Mock-official": (
        ("Motion to divide six coins equally. Carried.", "Floor inspected. Two brooms acquitted."),
        ("I hereby appoint myself deputy to myself.", "My department of one has finished its sweep."),
        ("As chair of the standing-around committee, I accept.", "I'd like to thank the entire sweeping department. That's you."),
        ("The motion to let the flour settle was unanimous.", "The dust has been granted an extension.")),
    "Tall tales": (
        ("Any cleaner and the flour will have to wipe its feet.", "You could see your future in that floor."),
        ("By the last sweep I was waving at myself for company.", "I've swept enough for a family of octopuses."),
        ("At this rate I'll retire without wearing out a broom.", "My arms may never recover from all that resting."),
        ("By spring that flour will have its own village.", "Another inch and we can plant potatoes.")),
    "Personification": (
        ("My broom says it enjoyed the company.", "The floor can finally see its shoes."),
        ("Your broom and my purse are both having a lie-down.", "My broom asked for a second opinion. It got me again."),
        ("My broom slept through payday.", "These five coins should probably send your broom a card."),
        ("The brooms have taken the afternoon off together.", "The flour seems happy here. It's signed a lease.")),
    "Gentle teasing": (
        ("Look at us. Someone might ask us back.", "Keep this up and they'll call us organized."),
        ("Next time you sweep. I'll show you how to watch.", "I'd offer you a turn, but we're out of floor."),
        ("You do make it look dangerously easy.", "Would a round of applause count as my half?"),
        ("I see we've both mastered the other person's job.", "Good to know we agree on something.")),
    "Literal-minded": (
        ("Two brooms, two people. Finally, a sensible ratio.", "Three each. The arithmetic's tidier too."),
        ("There were two names on this shift. I checked.", "Turns out 'pair' refers to the boots I wore."),
        ("They paid me five for finishing. I never started.", "Technically we worked the same shift. Technically."),
        ("We split the work equally. Zero divides nicely.", "One coin for each of us. None for the floor.")),
}


def humor_style(identity, names):
    """Assign eight different voices using the whole cast's public names."""
    # Ranking stable digests avoids tying a comic style to an alphabetical
    # name or to the first seat; JSON round trips may stringify seat numbers.
    ranked = sorted((sha256(str(name).encode("utf-8")).digest(), int(seat)) for seat, name in names.items())
    index = next(i for i, (_, seat) in enumerate(ranked) if seat == identity)
    return tuple(_MEETING)[index]


def mill_quip(style, humor, event_key, own_cleaned, partner_cleaned, *, previous=None):
    """Occasional payday aside after the worker sees both choices and pay."""
    rng = Random(f"night-ledger:quip:mill:{style}:{event_key}")
    if rng.random() >= humor / 100:
        return None
    outcome = (0 if own_cleaned else 2) + (0 if partner_cleaned else 1)
    lines = _MILL[style][outcome]
    selected = rng.choice(lines)
    if selected == previous:
        return next(line for line in lines if line != previous)
    return selected


def meeting_quip(style, humor, public, history, strain, minutes_left):
    """Make room for an aside when the speaker and meeting have time for it."""
    contexts = ("question", "challenge", "dodge", "retract")
    move = public["move"]
    if move not in contexts or minutes_left < 4 or any(
        row["actor"] == public["actor"] and row["day"] == public["day"] and row.get("quip") for row in history
    ):
        return None
    rng = Random(f"night-ledger:quip:meeting:{style}:{public['uid']}:{public['text']}")
    if rng.random() >= humor / 100 * (1 - .65 * strain):
        return None
    return _MEETING[style][contexts.index(move)]
