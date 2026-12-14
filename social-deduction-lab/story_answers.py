"""Replies for the silver-map experiment, built from one role card and one take's event ledger."""

from village_cast import PEOPLE


# The private card identifies the *role*, which can move to a different performer
# in another world. The question topic survives a change in the spoken wording.
QUESTION_TOPICS = {"map-forge": "carriers", "charter": "well-escort",
                   "cistern": "volunteer", "map-margin": "map-margin"}

MARGIN_VOICES = {
    "map-forge": ("I would have found that in the silver if it were a maker's mark. It isn't. Read me the leaf?",
                  "I can cut letters in silver. Someone has to own the words.",
                  "Silver takes a scratch for a letter. How do you know that mark is writing?",
                  "I'll put my stamp on my own work. I won't put it on a clause I haven't read aloud."),
    "charter": ("My charter tells me who holds the needle. It doesn't tell me what goes in the margin.",
                "I count the duty before I take the oath.",
                "An empty space on a king's map looks very like an order. Who gave it that authority?",
                "I can speak for my own watch. You must ask the next person before you bind theirs."),
    "cistern": ("I surveyed the cistern. Nobody put the mapwright's instructions in my field book. Will you read them?",
                "My chalk can mark both roads. It can't sign for anyone.",
                "You see instructions there? Show me where the scratches turn into letters.",
                "The carriers went up there on my marks. I won't send another one into mist on a guess."),
    "map-margin": ("I've seen the rim. I can't tell you its terms from the rim alone.",
                   "The crown kept the pretty leaf. This is the sentence worth copying.",
                   "Which copy of the instructions are we trusting? They left things off the royal one.",
                   "I'll read the margin aloud. I won't supply a stranger's signature."),
}


def _margin_receipt(brief, prior_events):
    """Only the assigned card and disclosures heard by this seat in this ledger are available."""
    own = brief["facts"]
    fact_id = own["factId"].rsplit("/", 1)[0] + "/map-margin"
    if own["factId"] == fact_id:
        return {"answerFactId": fact_id, "answerSource": own.get("loreSource", "assigned role card"),
                "answerVisibility": "role-card", "sourceEventId": None, "sourceSpeaker": brief["name"],
                "quote": own["text"]}
    for event in reversed(prior_events):
        if (event["kind"] == "disclose" and event.get("factId") == fact_id
                and brief["seat"] in event.get("witnesses", ()) and type(event.get("actor")) is int
                and 0 <= event["actor"] < len(PEOPLE) and PEOPLE[event["actor"]][0] == event.get("speaker")):
            quote = event.get("loreQuote", event["text"])
            if quote and quote in event["text"]:
                return {"answerFactId": fact_id, "answerSource": event.get("loreSource", "assigned role card"),
                        "answerVisibility": "witnessed", "sourceEventId": event["id"],
                        "sourceSpeaker": event["speaker"], "quote": quote}
    return None


def _fact_line(receipt, voice):
    lead = (f"I heard {receipt['sourceSpeaker']} read it aloud." if receipt["sourceEventId"] is not None
            else "Here. I've got the archive leaf in my hand.")
    return f"{lead} {receipt['quote']} {voice}"


def answer_options(brief, question, prior_events):
    """Offer the addressed performer legal replies. Nothing is read from rehearsal notebooks."""
    if question["kind"] != "ask" or question["target"] != brief["seat"]:
        raise ValueError("The question must be addressed to the performing role.")
    topic = question["questionTopic"]
    role = brief["facts"]["factId"].rsplit("/", 1)[-1]
    base = {"questionTopic": topic, "questionId": question["id"], "refs": [question["id"]],
            "answerFactId": None, "answerSource": "the speaker's own judgment",
            "answerVisibility": "personal", "sourceEventId": None, "sourceSpeaker": None}
    if topic == "motivation":
        return [dict(base, answerMode="motive", text=brief["motives"], answerSource="the assigned role's motive"),
                dict(base, answerMode="refusal", text="I'll speak for my choice when it's my turn to make it.")]
    if topic != "map-margin":
        # The asker is looking for a commitment. Exposing the leaf would not
        # establish that someone spoke to the carriers or agreed to escort a child.
        challenges = {"carriers": "Give me a message I can take back to the carriers. What should I tell them about the wells?",
                      "well-escort": "Will someone take the first bucket down the bank with them tonight?",
                      "volunteer": "Whose name goes down if the debt comes due?"}
        challenge = challenges.get(topic, "Which part are you asking me to vouch for?")
        return [dict(base, answerMode="challenge", text=challenge),
                dict(base, answerMode="refusal", text=MARGIN_VOICES[role][3])]

    unknown, voice, challenge, refusal = MARGIN_VOICES[role]
    receipt = _margin_receipt(brief, prior_events)
    if receipt is None:
        first = dict(base, answerMode="uncertainty", text=unknown, answerSource="the limits of the speaker's role card and testimony")
        # A callback belongs to the person who set up the joke in this take.
        aside = next((event for event in reversed(prior_events) if event["kind"] == "aside"
                      and event["actor"] == brief["seat"] and event["text"] == brief["asides"]), None)
        if role == "cistern" and aside is not None:
            first.update(text="Six trail hands for 'north', and none for that blank space. Will you read the instructions to me?",
                         refs=[question["id"], aside["id"]], sourceEventId=aside["id"], sourceSpeaker=brief["name"],
                         answerSource="the ranger's earlier aside")
    else:
        first = dict(base, answerMode="fact", text=_fact_line(receipt, voice))
        first.update({key: value for key, value in receipt.items() if key != "quote"})
        if receipt["sourceEventId"] is not None:
            first["refs"] = [question["id"], receipt["sourceEventId"]]
    return [first, dict(base, answerMode="challenge", text=challenge),
            dict(base, answerMode="refusal", text=refusal, answerSource="the limits of the role's authority")]


def factual_credit(answer_event, question, prior_events, premise):
    """Audit the text, role, document and event receipts against the selected take and its world."""
    actor = answer_event.get("actor")
    if (premise.get("answerRules") != "source-v1" or answer_event.get("kind") != "answer"
            or answer_event.get("answerMode") != "fact" or type(actor) is not int
            or not 0 <= actor < len(premise["facts"]) or question.get("kind") != "ask"
            or answer_event.get("speaker") != PEOPLE[actor][0]
            or question.get("target") != actor or question.get("questionTopic") != "map-margin"
            or answer_event.get("questionTopic") != "map-margin" or answer_event.get("questionId") != question["id"]
            or question not in prior_events):
        return False
    own = premise["facts"][actor]
    role = own["factId"].rsplit("/", 1)[-1]
    # The scorer has the full cast to audit the document. The speaking actor
    # received only one card and the disclosures in their own hearing.
    source_id = answer_event.get("sourceEventId")
    # An answer can cite an earlier valid reading even if the leaf was read again.
    cited_events = [event for event in prior_events if event["id"] == source_id]
    receipt = _margin_receipt({"seat": actor, "name": PEOPLE[actor][0], "facts": own}, cited_events)
    if receipt is None:
        return False
    original = next((card for card in premise["facts"] if card["factId"] == receipt["answerFactId"]), None)
    if (original is None or receipt["quote"] != original["text"]
            or receipt["answerSource"] != original.get("loreSource", "assigned role card")
            or answer_event.get("text") != _fact_line(receipt, MARGIN_VOICES[role][1])):
        return False
    refs = [question["id"]]
    if receipt["sourceEventId"] is not None:
        # In this ruleset disclosures are made from the speaker's assigned
        # card. An invented witness cannot acquire the document by naming it.
        source = cited_events[0]
        if not 0 <= source["actor"] < len(premise["facts"]) or premise["facts"][source["actor"]] != original:
            return False
        refs.append(receipt["sourceEventId"])
    return (answer_event.get("refs") == refs
            and all(answer_event.get(key) == value for key, value in receipt.items() if key != "quote"))
