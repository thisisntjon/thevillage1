"""Three-scene story simulation with private actor briefs and a public event ledger."""

from random import Random

from personality import default_profiles
from story_answers import QUESTION_TOPICS, answer_options, factual_credit
from village_cast import PEOPLE


NAMES = tuple(person[0] for person in PEOPLE[:4])
PROFILES = default_profiles()


def _brief(premise, actor):
    """A performer receives their own cards. Another character must disclose theirs."""
    brief = {"seat": actor, "owner": premise["owner"], "profile": PROFILES[actor],
             "studied": premise.get("studied_lore", {}).get(actor, ()),
             **{field: premise[field][actor] for field in
                ("motives", "facts", "questions", "offers", "stances", "press", "asides")}}
    if premise.get("answerRules") == "source-v1":
        if not premise["id"].endswith("/road-in-silver"):
            raise ValueError("Source-aware answers are staged on the silver map.")
        # Rehearsal notebooks are backstage. Performers keep their acting
        # policy but get only their current assignment and onstage testimony.
        brief.update(answerRules="source-v1", name=NAMES[actor], studied=())
    return brief


def _pending(events):
    answered = {ref for e in events if e["kind"] == "answer" for ref in e["refs"]}
    return [e for e in events if e["kind"] == "ask" and e["id"] not in answered]


def _leaf_question(events, keeper, respondent):
    """Check the open question and the respondent's public witness receipts."""
    if any(e["kind"] == "disclose" and e.get("factId", "").endswith("/fact/map-margin")
           and respondent in e.get("witnesses", ()) for e in events):
        return None
    return next((q for q in _pending(events) if q["actor"] == keeper and q["target"] == respondent
                 and q.get("questionTopic") == "map-margin"), None)


def _disclosure(brief, events, scene, rng):
    own = brief["facts"]
    if not brief["studied"]:
        return own
    public = {event["factId"] for event in events if "factId" in event}
    candidates = [fact for fact in (own, *brief["studied"]) if fact["factId"] not in public]
    if not candidates:
        return None
    # Knowledge expands what the actor can say, without giving disclosure a
    # larger share of the action menu just because a notebook contains many cards.
    if scene > 1 and not any(event.get("unlocks") for event in events):
        actionable = [fact for fact in candidates if fact["unlock"]]
        if actionable:
            candidates = actionable
    return rng.choice(candidates) if len(candidates) > 1 else candidates[0]


def _options(brief, events, scene, rng):
    actor, owner = brief["seat"], brief["owner"]
    source_aware = brief.get("answerRules") == "source-v1"
    if source_aware:
        events = [event for event in events if event["kind"] != "disclose" or actor in event.get("witnesses", ())]
    traits = brief["profile"]
    mine = [e for e in events if e["actor"] == actor]
    used = {e["kind"] for e in mine}
    waiting = _pending(events)
    mine_to_answer = next((e for e in waiting if e["target"] == actor), None)
    public_clues = [e for e in events if e.get("unlocks")]
    public_offers = [e for e in events if e["kind"] == "offer"]
    previous_refs = {ref for e in mine for ref in e["refs"]}
    context = {"open_question": int(mine_to_answer is not None), "owner": int(actor == owner),
               "evidence_public": int(bool(public_clues)), "help_public": int(bool(public_offers)),
               "asked_owner": int(any(e.get("target") == owner and e["kind"] == "ask" for e in events)),
               "final_scene": int(scene == 3)}
    options = []

    def add(move, text, preference, source=None, **extra):
        refs = [source["id"]] if source else []
        options.append({"move": move, "text": text, "refs": refs,
                        "score": preference + rng.uniform(-.48, .48), "context": dict(context), **extra})

    if "ask" not in used:
        unavailable = {e["target"] for e in waiting} | {e["actor"] for e in events if e["kind"] == "answer"}
        if actor != owner and owner not in unavailable:
            authored = {"questionTopic": QUESTION_TOPICS[brief["facts"]["factId"].rsplit("/", 1)[-1]]} if source_aware else {}
            add("ask", brief["questions"], .22 + traits["tact"] / 180, target=owner, **authored)
        else:
            spoken = [e for e in events if e["actor"] not in (actor, None) and e["actor"] not in unavailable
                      and e["kind"] in ("press", "offer", "disclose")]
            if spoken:
                source = spoken[-1]
                line = (f"{source['speaker']}, why would you take that on yourself?" if source["kind"] == "offer"
                        else f"{source['speaker']}, why does this matter so much to you?")
                followup = {"questionTopic": "motivation"} if source_aware else {}
                add("ask", line, .20 + traits["tact"] / 200, source, target=source["actor"], **followup)
    if mine_to_answer:
        willingness = .37 + traits["composure"] / 170
        if source_aware:
            # A known clause is good reason to speak, and stopping a hasty
            # promise can make a challenge or refusal more attractive.
            adjustment = {"fact": .65, "uncertainty": .28, "motive": .25,
                          "challenge": traits["assertiveness"] / 250 - .25,
                          "refusal": .14 * bool(public_offers) - .17}
            for reply in answer_options(brief, mine_to_answer, events):
                add("answer", preference=willingness + adjustment[reply["answerMode"]], **reply)
        else:
            add("answer", brief["motives"], willingness, mine_to_answer)
    if "disclose" not in used:
        fact = _disclosure(brief, events, scene, rng)
        if fact is not None:
            attribution = {key: fact[key] for key in ("factId", "loreSource", "fromNotebook", "loreQuote")
                           if key in fact}
            if source_aware:
                attribution["witnesses"] = list(range(len(NAMES)))
            add("disclose", fact["text"], .31 + traits["attention"] / 160,
                unlocks=bool(fact["unlock"]), **attribution)
    knows_clue = brief["facts"]["unlock"] or any(card["unlock"] for card in brief["studied"])
    if actor != owner and "offer" not in used and (public_clues or knows_clue):
        add("offer", brief["offers"], .18 + traits["forgiveness"] / 185 + .16 * bool(public_clues),
            public_clues[-1] if public_clues else None)
    if "press" not in used:
        add("press", brief["press"], .45 + traits["assertiveness"] / 160, stance=brief["stances"])
    prior = [e for e in events if e["actor"] not in (None, actor) and e["scene"] < scene
             and e["kind"] in ("offer", "answer", "disclose", "press") and e["id"] not in previous_refs]
    if prior:
        source = rng.choice(prior)
        words = source.get("loreQuote", source["text"]).split(". ", 1)[0].rstrip(".!?")
        replies = {
            "offer": f'You said “{words}.” {source["speaker"]}, I will hold you to that.',
            "answer": f'“{words}.” I keep thinking about that answer, {source["speaker"]}.',
            "disclose": f'Put this much on the record. {source["speaker"]} told us, “{words}.”',
            "press": f'“{words}.” I heard you, {source["speaker"]}. There is a cost to that, too.',
        }
        add("recall", replies[source["kind"]], .22 + traits["attention"] / 170, source)
    if "aside" not in used:
        add("aside", brief["asides"], .22 + traits["humor"] / 175)
    if not options:
        add("yield", "I've had my say. I'll hear the others out.", 0)
    return options


def _dm_prompt(events, scene, frame):
    """Choose a follow-up for the live scene from the public record."""
    if scene == 1:
        return "opening", frame["opening"], []
    pending = _pending(events)
    evidence = [e for e in events if e.get("unlocks")]
    offers = [e for e in events if e["kind"] == "offer"]
    agenda = [(0, "clock", frame["pressure"], [])]
    if pending:
        q = pending[0]
        agenda.append((3, "question",
                       f"{q['speaker']}'s question is still hanging between them. {NAMES[q['target']]} has the floor.",
                       [q["id"]]))
    if evidence and not offers:
        agenda.append((2, "cost", "They have heard another possibility. Someone still has to put something of their own at risk.",
                       [evidence[-1]["id"]]))
    if offers and evidence and scene == 3:
        agenda.append((4, "decision", "There is a way to act on what they have heard. The offer still stands.",
                       [evidence[-1]["id"], offers[-1]["id"]]))
    _, kind, direction, refs = max(agenda, key=lambda x: x[0])
    body = frame["opening"] + " " + frame["pressure"]
    return kind, body if kind == "clock" else body + " " + direction, refs


def _resolution(premise, events):
    """The decision belongs to the responsible villager, using only their cards and public testimony."""
    owner = premise["owner"]
    brief = _brief(premise, owner)
    preferences = dict.fromkeys(("keep", "risk", "third"), 0.)
    # A practiced, assertive owner needs more testimony to move off their own stance.
    preferences[brief["stances"]] = .36 + brief["profile"]["assertiveness"] / 180
    cited = {ref for e in events if e["kind"] == "recall" for ref in e["refs"]}
    arguments = [e for e in events if e["kind"] == "press" and e["actor"] != owner]
    for e in arguments:
        preferences[e["stance"]] += .37 + .15 * (e["id"] in cited)
    refs = {}
    for path in ("keep", "risk"):
        refs[path] = [e["id"] for e in events if e.get("stance") == path]
    clues = [e for e in events if e.get("unlocks")]
    if "studied_lore" in premise:
        # Different speakers repeating the same historical clue provide one piece of evidence.
        clues = list({e["factId"]: e for e in clues}.values())
    offers = [e for e in events if e["kind"] == "offer"]
    sponsor = None
    if clues and offers:
        clue = max(clues, key=lambda e: (e["id"] in cited, e["scene"]))
        sponsor = max(offers, key=lambda e: (clue["id"] in e["refs"], e["id"] in cited, e["scene"]))
        preferences["third"] += (.50 + .15 * len(clues) + .14 * len(offers)
                                 + .13 * (sponsor["id"] in cited) + .15 * (clue["id"] in sponsor["refs"]))
        refs["third"] = [clue["id"], sponsor["id"]]
    else:
        del preferences["third"]
    path = max(preferences, key=preferences.get)
    decision = premise["endings"][path]
    consequence = decision["text"]
    if path == "third":
        consequence += " " + premise["after_offer"][sponsor["actor"]]
    return path, decision, consequence, refs[path]


def _metrics(events, owner, premise=None):
    indexed = {}
    source_aware = premise is not None and premise.get("answerRules") == "source-v1"
    errors = answers = engaged = facts = 0
    voice = False
    callbacks, contributors = set(), set()
    for e in events:
        for ref in e["refs"]:
            source = indexed.get(ref)
            if not source:
                errors += 1
                continue
            if e["kind"] == "answer" and source["kind"] == "ask" and source["target"] == e["actor"]:
                if source_aware:
                    if source["id"] != e.get("questionId"):
                        continue
                    grounded = factual_credit(e, source, list(indexed.values()), premise)
                    gives_motive = (source.get("questionTopic") == "motivation" and e.get("answerMode") == "motive"
                                    and e["text"] == premise["motives"][e["actor"]])
                    facts += grounded
                    engaged += 1
                    answers += grounded or gives_motive
                else:
                    answers += 1
                voice |= e["actor"] == owner
            if source["actor"] is not None and e["actor"] is not None and source["actor"] != e["actor"]:
                if source["actor"] != owner:
                    contributors.add(source["actor"])
                if source["scene"] < e["scene"]:
                    callbacks.add(ref)
        indexed[e["id"]] = e
    metrics = {"answered_questions": answers, "callbacks": len(callbacks), "owner_voice": int(voice),
               "shared_contributors": len(contributors), "continuity_errors": errors}
    if source_aware:
        metrics.update(engaged_replies=engaged, factual_answers=facts)
    return metrics


def run_story(premise, seed, policies=None):
    """Run one take. Policy objects receive only the acting villager's available moves."""
    events, scenes = [], []
    owner = premise["owner"]
    leaf_reader = premise.get("leafReaderSeat")
    invited = False

    def emit(scene, actor, kind, text, refs=(), **more):
        entry = {"id": f"e{len(events)+1}", "scene": scene, "actor": actor,
                 "speaker": NAMES[actor] if actor is not None else "Dungeon Master",
                 "kind": kind, "text": text, "refs": list(refs), **more}
        events.append(entry)
        scenes[-1]["events"].append(entry)
        return entry

    def choose_move(scene, actor, stream):
        rng = Random(f"night-ledger:story:{stream}:{premise['id']}:{seed}:{scene}:{actor}")
        options = _options(_brief(premise, actor), events, scene, rng)
        learner = (policies or {}).get(actor)
        index = (learner.choose(actor, options, rng) if learner is not None
                 else max(range(len(options)), key=lambda i: options[i]["score"]))
        return options[index]

    def perform_move(scene, actor, choice, refs):
        extra = {key: value for key, value in choice.items() if key not in ("move", "text", "refs", "score", "context")}
        return emit(scene, actor, choice["move"], choice["text"], refs, **extra)

    for scene, frame in enumerate(premise["scenes"], 1):
        scenes.append({"number": scene, "title": frame["title"], "events": []})
        agenda, narration, refs = _dm_prompt(events, scene, frame)
        emit(scene, None, "frame", narration, refs, agenda=agenda)
        order = list(range(4))
        Random(f"night-ledger:story:floor:{premise['id']}:{seed}:{scene}").shuffle(order)
        if agenda == "question":
            target = _pending(events)[0]["target"]
            order.remove(target)
            order.insert(0, target)
        for actor in order:
            if leaf_reader is not None and not invited and actor == owner:
                question = _leaf_question(events, leaf_reader, actor)
                if question is not None:
                    # The keeper gets a chance to read, using the ordinary choice
                    # menu and policy. Preferring another move leaves the leaf closed.
                    reaction = choose_move(scene, leaf_reader, "leaf-v1")
                    reads = reaction["move"] == "disclose" and reaction["factId"].endswith("/fact/map-margin")
                    cue = emit(scene, None, "dm_nudge",
                               f"The room goes quiet. {NAMES[leaf_reader]} has a moment to read the leaf aloud before {NAMES[actor]} takes the floor.",
                               [question["id"]], nudge="leaf-v1", target=leaf_reader, accepted=reads)
                    invited = True
                    if reads:
                        perform_move(scene, leaf_reader, reaction, [cue["id"], *reaction["refs"]])
            choice = choose_move(scene, actor, "turn")
            perform_move(scene, actor, choice, choice["refs"])
    path, decision, consequence, refs = _resolution(premise, events)
    choice = emit(3, owner, "resolve", decision["act"], refs)
    emit(3, None, "consequence", consequence, [choice["id"]])
    return {"premise_id": premise["id"], "title": premise["title"], "opening": premise["opening"],
            "rule": premise["rule"], "seed": seed, "owner": owner,
            "cast": [{"id": i, "name": name, "role": premise["roles"][i]} for i, name in enumerate(NAMES)],
            "scenes": scenes, "ending": {"key": path, "title": decision["title"], "text": consequence, "refs": refs},
            "metrics": _metrics(events, owner, premise)}
