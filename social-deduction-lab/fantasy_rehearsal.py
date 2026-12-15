"""Rehearse an ensemble inside one seeded world's history, then freeze a matched take."""

from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path
from random import Random

from fantasy_world import ROLES, make_plan
from story_engine import NAMES, run_story
from story_training import Performer, Take, digest, story_score


MAX_REHEARSALS = 1000
MAX_SEED = 2_147_483_647
ARCHIVED_CAST = Path(__file__).with_name("results") / "lanternhold-1000-cast.json"


def _integer(name, value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer from {low} to {high}")


def _assignment(plan, notebooks, practice_number):
    """Add this assignment's private historical card to its keeper's notebook."""
    facts = {fact["id"]: fact for fact in plan["world"]["facts"]}
    for role in plan["brief"]["roles"]:
        seat, fact_id = role["seat"], role["privateFactId"]
        if facts[fact_id]["keeper"] != seat:
            raise ValueError("A private lore card was dealt to the wrong keeper.")
        notebooks[seat].setdefault(fact_id, {"method": "role study", "practice": practice_number,
                                              "speaker": NAMES[seat], "event": None})


def _available_premise(plan, notebooks):
    """Deal one private repertoire per seat. Only facts relevant to this adventure join its menu."""
    premise = plan["premise"]
    facts = {fact["id"]: fact for fact in plan["world"]["facts"]}
    relevance = {card["factId"]: bool(card["unlock"]) for card in premise["facts"]}
    private_cards = []
    studied = {}
    for seat, original in enumerate(premise["facts"]):
        own = original["factId"]
        private_cards.append(dict(original, loreSource=facts[own]["source"]))
        studied[seat] = []
        for fact_id, provenance in sorted(notebooks[seat].items()):
            if fact_id == own or fact_id not in relevance:
                continue
            fact = facts[fact_id]
            lead = (f"I heard this from {provenance['speaker']}." if provenance["method"] == "heard disclosure"
                    else "I copied this into my field book.")
            studied[seat].append({"factId": fact_id, "text": f"{lead} {fact['text']}", "loreQuote": fact["text"],
                                  "loreSource": fact["source"], "unlock": relevance[fact_id],
                                  "fromNotebook": True})
    return dict(premise, facts=private_cards, studied_lore=studied)


def _events(story):
    return (event for scene in story["scenes"] for event in scene["events"])


def _learn_heard_lore(story, notebooks, number):
    # All four party members attend each scene. A public disclosure names its
    # durable source fact. Other speech, decisions and endings have no such authority.
    for event in _events(story):
        if event["kind"] != "disclose" or "factId" not in event:
            continue
        fact_id = event["factId"]
        if fact_id not in notebooks[event["actor"]]:
            raise ValueError("A performer disclosed lore absent from their notebook.")
        for book in notebooks:
            book.setdefault(fact_id, {"method": "heard disclosure", "practice": number,
                                      "speaker": event["speaker"], "event": event["id"]})


def rehearse(world_seed, limit, milestones):
    """Advance one ensemble and yield detached (count, cast, notebooks) at requested counts."""
    _integer("world_seed", world_seed, 0, MAX_SEED)
    _integer("limit", limit, 0, MAX_REHEARSALS)
    requested = set()
    for count in milestones:
        _integer("milestone", count, 0, limit)
        requested.add(count)
    plans = [make_plan(world_seed, chapter) for chapter in (1, 2)]
    cast = [Performer(seat) for seat in range(len(NAMES))]
    notebooks = [{} for _ in NAMES]
    for completed in range(limit + 1):
        if completed in requested:
            yield completed, [Performer(actor.seat, actor.snapshot()) for actor in cast], deepcopy(notebooks)
        if completed == limit:
            break
        number = completed + 1
        plan = plans[completed % len(plans)]
        _assignment(plan, notebooks, number)
        take_seed = Random(f"fantasy-practice:{world_seed}:{number}").getrandbits(52)
        policies = {actor.seat: Take(actor, Random(f"fantasy-explore:{world_seed}:{number}:{actor.seat}"))
                    for actor in cast}
        rehearsal = run_story(_available_premise(plan, notebooks), take_seed, policies)
        reward = story_score(rehearsal)
        for policy in policies.values():
            policy.finish(reward)
        _learn_heard_lore(rehearsal, notebooks, number)


@lru_cache(maxsize=8)
def _ready_cast(world_seed, rehearsals):
    """Keep recent frozen ensembles for fast theater replays with new performance seeds."""
    if world_seed == 17 and rehearsals == 1000 and ARCHIVED_CAST.is_file():
        saved = json.loads(ARCHIVED_CAST.read_text(encoding="utf-8"))
        if saved.get("world") == 17 and saved.get("rehearsals") == 1000:
            cast = [Performer(seat, actor) for seat, actor in enumerate(saved["performers"])]
            return cast, deepcopy(saved["notebooks"])
    _, cast, notebooks = next(rehearse(world_seed, rehearsals, [rehearsals]))
    return cast, notebooks


def _perform(plan, books, cast, take_seed):
    policies = {performer.seat: Take(performer) for performer in cast}
    return run_story(_available_premise(plan, books), take_seed, policies)


def frozen_take(plan, take_seed, cast, notebooks):
    """Evaluate a chapter without training its cast or retaining this performance's evidence."""
    _integer("take_seed", take_seed, 0, MAX_SEED)
    books = [dict(book) for book in notebooks]
    _assignment(plan, books, 0)
    return _perform(plan, books, cast, take_seed)


def _act_results(brief, story):
    results = []
    for act, scene in zip(brief["acts"], story["scenes"]):
        evidence = [event["id"] for event in scene["events"] if event["kind"] == act["criterion"]]
        results.append({"number": act["number"], "goal": act["goal"], "met": bool(evidence),
                        "evidence": evidence})
    return results


def _summary(brief, story):
    used = [event for event in _events(story) if "factId" in event]
    return {"ending": story["ending"]["title"], "endingKey": story["ending"]["key"],
            "intendedEndingMet": story["ending"]["key"] == brief["intendedEnding"]["key"],
            "score": round(story_score(story), 4), "metrics": story["metrics"],
            "distinctLoreDisclosed": len({event["factId"] for event in used}),
            "notebookUses": [event["id"] for event in used if event.get("fromNotebook")],
            "actResults": _act_results(brief, story)}


def production(world_seed: int, take_seed: int, rehearsals: int, chapter: int = 1, *,
               answer_rules=None, director_nudge=None):
    """Rebuild practice from its world seed and count without storing alternate endings."""
    _integer("world_seed", world_seed, 0, MAX_SEED)
    _integer("take_seed", take_seed, 0, MAX_SEED)
    _integer("rehearsals", rehearsals, 0, MAX_REHEARSALS)
    _integer("chapter", chapter, 1, 2)
    if answer_rules is not None and (answer_rules != "source-v1" or chapter != 2):
        raise ValueError("Source-aware answers are available in the silver-map chapter.")
    if director_nudge is not None and (director_nudge != "leaf-v1" or answer_rules != "source-v1"):
        raise ValueError("Use the leaf-v1 director with source-v1 silver-map answers.")
    plan = make_plan(world_seed, chapter)
    if answer_rules:
        plan["premise"]["answerRules"] = answer_rules
    if director_nudge:
        # Use the public casting of the royal archivist. The DM does not read
        # performers' private cards or their backstage notebooks.
        plan["premise"]["leafReaderSeat"] = plan["premise"]["roles"].index(ROLES[3])
    brief = plan["brief"]
    fresh = [Performer(seat) for seat in range(len(NAMES))]
    starting_books = [{} for _ in NAMES]
    _assignment(plan, starting_books, 0)
    cast, cached_books = _ready_cast(world_seed, rehearsals)
    practiced_books = [dict(book) for book in cached_books]
    _assignment(plan, practiced_books, 0)

    baseline = _perform(plan, starting_books, fresh, take_seed)
    # The experimental cast retains its trained policy. Its onstage knowledge
    # starts at the assigned role card, even if its rehearsal notebook is full.
    onstage_books = starting_books if answer_rules else practiced_books
    practiced = _perform(plan, onstage_books, cast, take_seed) if rehearsals else baseline
    before, after = _summary(brief, baseline), _summary(brief, practiced)
    comparison = {"before": before, "after": after}
    if not answer_rules:
        comparison["craftOnly"] = _summary(brief, _perform(plan, starting_books, cast, take_seed)) if rehearsals else before
        comparison["loreOnly"] = _summary(brief, _perform(plan, practiced_books, fresh, take_seed)) if rehearsals else before

    facts = {fact["id"]: fact for fact in plan["world"]["facts"]}
    learning = []
    for role in brief["roles"]:
        seat = role["seat"]
        added = practiced_books[seat].keys() - starting_books[seat].keys()
        learned = [{**facts[fact_id], "learnedFrom": dict(practiced_books[seat][fact_id])}
                   for fact_id in sorted(added)]
        learning.append({"seat": seat, "name": role["name"], "role": role["role"],
                         "knownBefore": len(starting_books[seat]), "knownAfter": len(practiced_books[seat]),
                         "startingFactId": role["privateFactId"], "learnedFacts": learned,
                         "practiceChoices": cast[seat].choices, "learnedWeights": len(cast[seat].weights)})
    practice = {"rehearsals": rehearsals, "chapter": chapter, "worldSeed": world_seed,
                "takeSeed": take_seed, "policyDigest": digest([actor.snapshot() for actor in cast]),
                "rubric": "Questions answered, cross-act callbacks, the deciding actor’s voice, and "
                          "other party members whose contributions someone used."}
    if answer_rules:
        practice.update(answerRules=answer_rules, runKind="evaluation")
    if director_nudge:
        practice["directorNudge"] = director_nudge
    return {"world": plan["world"], "brief": brief, "story": practiced, "baselineStory": baseline,
            "castLearning": learning, "actResults": after["actResults"], "comparison": comparison,
            "practice": practice}
