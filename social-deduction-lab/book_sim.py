"""Stage author-defined scenes with a seeded cast, local conditions and witnessed facts."""

from copy import deepcopy
from math import isfinite
import json
from random import Random
import re


def _text(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} needs nonempty text")
    return value


def _object(value, where):
    if not isinstance(value, dict):
        raise ValueError(f"{where} needs an object")
    return value


def _list(value, where, required=False):
    if not isinstance(value, list) or (required and not value):
        raise ValueError(f"{where} needs {'a nonempty list' if required else 'a list'}")
    return value


def _records(value, where, required=False):
    indexed = {}
    for record in _list(value, where, required):
        _object(record, where)
        ident = _text(record.get("id"), f"{where}.id")
        if ident in indexed:
            raise ValueError(f"Duplicate ID {ident!r} in {where}")
        indexed[ident] = record
    return indexed


def _references(value, known, where, required=False):
    seen = set()
    for item in _list(value, where, required):
        _text(item, where)
        if item not in known or item in seen:
            raise ValueError(f"{where} has an unknown or repeated ID {item!r}")
        seen.add(item)


def _conditions(value, where, known=None):
    for key, text in _object(value, where).items():
        _text(key, where)
        _text(text, f"{where}.{key}")
        if known is not None and key not in known:
            raise ValueError(f"{where} refers to unknown local condition {key!r}")


def _clock_time(value, where):
    # Fixed-width same-day times compare chronologically, including midnight and the last minute.
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise ValueError(f"{where} needs a 24-hour time in HH:MM")
    return value


def _validate_presence(rule, cast, where):
    for field in ("requiresPresent", "requiresAbsent"):
        _references(rule.get(field, []), cast, f"{where}.{field}")
    if set(rule.get("requiresPresent", ())).intersection(rule.get("requiresAbsent", ())):
        raise ValueError(f"{where} requires the same actor present and absent")


def _validate_clock(scene, beats, where):
    timed = "departures" in scene or any(isinstance(beat, dict) and "at" in beat for beat in beats)
    if not timed:
        return
    previous = ""
    for beat in beats:
        at = _clock_time(_object(beat, f"{where}.beat").get("at"), f"{where}.beat.at")
        if at < previous:
            raise ValueError(f"{where} beat times must be in same-day chronological order")
        previous = at
    seen = set()
    for row in _list(scene.get("departures", []), f"{where}.departures"):
        _object(row, f"{where}.departure")
        actor = _text(row.get("actor"), f"{where}.departure.actor")
        if actor not in scene["cast"] or actor in seen:
            raise ValueError(f"{where} departure refers to an absent or repeated cast member {actor!r}")
        seen.add(actor)
        _clock_time(row.get("at"), f"{where}.departure.at")


def _finite_number(value, where):
    try:
        finite = type(value) in (int, float) and isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError(f"{where} needs a finite number")


def _validate_character_card(card, facts, where):
    _object(card, where)
    for field in ("goals", "fears"):
        for item in _list(card.get(field), f"{where}.{field}"):
            _text(item, f"{where}.{field}")
    if "voiceProfile" in card:
        profile = _object(card["voiceProfile"], f"{where}.voiceProfile")
        for field in ("vocabularyRules", "signatureMoves"):
            for item in _list(profile.get(field, []), f"{where}.voiceProfile.{field}"):
                _text(item, f"{where}.voiceProfile.{field}")
    for index, rule in enumerate(_list(card.get("responses", []), f"{where}.responses")):
        label = f"{where}.responses[{index}]"
        _object(rule, label)
        _text(rule.get("tag"), f"{label}.tag")
        motives = [key for key in ("goal", "fear") if key in rule]
        if len(motives) != 1:
            raise ValueError(f"{label} needs exactly one goal or fear")
        motive = motives[0]
        if _text(rule[motive], f"{label}.{motive}") not in card[motive + "s"]:
            raise ValueError(f"{label}.{motive} must appear in the card's {motive}s")
        _references(rule.get("whenKnown"), facts, f"{label}.whenKnown", required=True)
        _finite_number(rule.get("weight"), f"{label}.weight")


def _validate_scene_policy(scene, actions, earlier_actions, world_cast, where):
    hypotheses = {}
    for spec in _list(scene.get("interpretations", []), f"{where}.interpretations"):
        _object(spec, where)
        actor = _text(spec.get("actor"), f"{where}.interpretations.actor")
        if actor not in scene["cast"] or actor in hypotheses:
            raise ValueError(f"{where} needs one interpretation policy per participating actor")
        alternatives = _records(spec.get("alternatives"), f"{where}.{actor}.alternatives", required=True)
        if len(alternatives) < 2:
            raise ValueError(f"{where}.{actor} needs at least two competing interpretations")
        if "fixedInterpretation" in spec:
            fixed = _text(spec["fixedInterpretation"], f"{where}.{actor}.fixedInterpretation")
            if fixed not in alternatives:
                raise ValueError(f"{where}.{actor}.fixedInterpretation must name an alternative")
        hypotheses[actor] = alternatives
        for ident, version in alternatives.items():
            label = f"{where}.{actor}.{ident}"
            _text(version.get("text"), label)
            if "questionTag" in version:
                _text(version["questionTag"], f"{label}.questionTag")
            seen = set()
            for rule in _list(version.get("evidence", []), f"{label}.evidence"):
                _object(rule, label)
                source = _text(rule.get("action"), f"{label}.evidence.action")
                if source not in earlier_actions or source in seen:
                    raise ValueError(f"{label} needs distinct earlier evidence actions")
                seen.add(source)
                _finite_number(rule.get("weight"), f"{label}.evidence.weight")
    for action in actions.values():
        if "requiresInterpretation" in action:
            ident = _text(action["requiresInterpretation"], f"{where}.requiresInterpretation")
            if ident not in hypotheses.get(action["actor"], {}):
                raise ValueError(f"{where}.{action['id']} requires an interpretation belonging to its actor")
            expected_tag = hypotheses[action["actor"]][ident].get("questionTag")
            if expected_tag is not None and action["tag"] != expected_tag:
                raise ValueError(f"{where}.{action['id']} uses a different tag from its interpretation's questionTag")
    listeners = set()
    for rule in _list(scene.get("heardResponses", []), f"{where}.heardResponses"):
        _object(rule, where)
        actor = _text(rule.get("actor"), f"{where}.heardResponses.actor")
        source = _text(rule.get("heardAction"), f"{where}.heardResponses.heardAction")
        tag = _text(rule.get("tag"), f"{where}.heardResponses.tag")
        if source not in actions or actions[source]["actor"] == actor:
            raise ValueError(f"{where}.heardResponses needs an action spoken by another actor in this scene")
        if not any(action["actor"] == actor and action["tag"] == tag for action in actions.values()):
            raise ValueError(f"{where}.heardResponses needs a reply tag belonging to its actor")
        key = (actor, source, tag)
        if key in listeners:
            raise ValueError(f"{where} has a repeated heard-response rule")
        listeners.add(key)
        _finite_number(rule.get("weight"), f"{where}.heardResponses.weight")
        if abs(rule["weight"]) > 1:
            raise ValueError(f"{where}.heardResponses.weight must be between -1 and 1")

    passive = world_cast.keys() - set(scene["cast"])
    _references(scene.get("earshot", []), passive, f"{where}.earshot")
    staging = _object(scene.get("earshotText", {}), f"{where}.earshotText")
    _references(list(staging), passive, f"{where}.earshotText")
    for listener, description in staging.items():
        _text(description, f"{where}.earshotText.{listener}")
    seen = set()
    for rule in _list(scene.get("audienceResponses", []), f"{where}.audienceResponses"):
        label = f"{where}.audienceResponses"
        _object(rule, label)
        actor = _text(rule.get("actor"), f"{label}.actor")
        listener = _text(rule.get("listener"), f"{label}.listener")
        tag = _text(rule.get("tag"), f"{label}.tag")
        if listener not in passive:
            raise ValueError(f"{label} needs a known listener outside this scene's performing cast")
        if not any(action["actor"] == actor and action["tag"] == tag for action in actions.values()):
            raise ValueError(f"{label} needs an action tag belonging to its actor")
        key = (actor, listener, tag)
        if key in seen:
            raise ValueError(f"{label} has a repeated audience-response rule")
        seen.add(key)
        _finite_number(rule.get("weight"), f"{label}.weight")
        if abs(rule["weight"]) > 1:
            raise ValueError(f"{label}.weight must be between -1 and 1")


def validate_book(book):
    """Check an author's brief, including every fact and physical precondition."""
    _object(book, "book")
    if type(book.get("version")) is not int or book["version"] != 1:
        raise ValueError("Expected book version 1")
    _text(book.get("title"), "title")
    cast = _records(book.get("cast"), "cast", required=True)
    locations = _records(book.get("locations"), "locations", required=True)
    facts = _records(book.get("facts"), "facts")
    scenes = _records(book.get("scenes"), "scenes", required=True)
    for fact in facts.values():
        _text(fact.get("text"), f"fact {fact['id']}.text")
    for actor in cast.values():
        where = f"cast {actor['id']}"
        _text(actor.get("name"), f"{where}.name")
        _text(actor.get("motive"), f"{where}.motive")
        for tag, weight in _object(actor.get("priorities"), f"{where}.priorities").items():
            _text(tag, f"{where}.priorities")
            _finite_number(weight, f"{where}.priorities[{tag!r}]")
        _references(actor.get("knows"), facts, f"{where}.knows")
        if "characterCard" in actor:
            _validate_character_card(actor["characterCard"], facts, f"{where}.characterCard")
    for location in locations.values():
        _text(location.get("name"), f"location {location['id']}.name")
        _conditions(location.get("conditions"), f"location {location['id']}.conditions")
    earlier_actions = set()
    for scene in scenes.values():
        where = f"scene {scene['id']}"
        for field in ("title", "opening", "question", "location"):
            _text(scene.get(field), f"{where}.{field}")
        if scene["location"] not in locations:
            raise ValueError(f"{where} has an unknown location")
        local = locations[scene["location"]]["conditions"]
        _references(scene.get("cast"), cast, f"{where}.cast", required=True)
        beats = _list(scene.get("beats"), f"{where}.beats", required=True)
        _validate_clock(scene, beats, where)
        for beat in beats:
            _object(beat, f"{where}.beat")
            _text(beat.get("pressure"), f"{where}.beat.pressure")
            if "cue" in beat:
                cue = _object(beat["cue"], f"{where}.cue")
                _text(cue.get("text"), f"{where}.cue.text")
                _validate_presence(cue, scene["cast"], f"{where}.cue")
                _conditions(cue.get("requires", {}), f"{where}.cue.requires", local)
                _conditions(cue.get("set"), f"{where}.cue.set", local)
        actions = _records(scene.get("actions"), f"{where}.actions")
        for action in actions.values():
            label = f"{where} action {action['id']}"
            for field in ("actor", "tag", "text"):
                _text(action.get(field), f"{label}.{field}")
            if action["actor"] not in scene["cast"]:
                raise ValueError(f"{label} assigns a turn to an absent actor")
            for flag in ("spoken", "leaveScene"):
                if flag in action and type(action[flag]) is not bool:
                    raise ValueError(f"{label}.{flag} needs a boolean")
            _validate_presence(action, scene["cast"], label)
            for field in ("knows", "share", "observe"):
                _references(action.get(field, []), facts, f"{label}.{field}")
            for field in ("requires", "set"):
                _conditions(action.get(field, {}), f"{label}.{field}", local)
        _validate_scene_policy(scene, actions, earlier_actions, cast, where)
        earlier_actions.update(actions)


def initial_state(book):
    """Author-declared facts and conditions have no earlier scene receipt."""
    validate_book(book)
    locations = {place["id"]: dict(place["conditions"]) for place in book["locations"]}
    return {"completed": [], "locations": locations,
            "conditionSources": {place: dict.fromkeys(values) for place, values in locations.items()},
            "knowledge": {actor["id"]: dict.fromkeys(actor["knows"]) for actor in book["cast"]}}


def _rng(scene_id, seed, beat, actor):
    # Independent floor and actor streams keep other choices from spending this actor's noise.
    return Random(json.dumps([scene_id, seed, beat, actor], ensure_ascii=False))


def _interpret(scene, seed, spec, history):
    actor = spec["actor"]
    witnessed = {}
    for take in history:
        for event in take["events"]:
            if event["kind"] == "act" and actor in event["witnesses"]:
                receipt = {"event": event["id"], "scene": take["scene"]}
                witnessed.setdefault(event["action"], []).append(receipt)
    rng = _rng(scene["id"], seed, "interpretation", actor)
    considered = []
    alternatives = []
    for version in spec["alternatives"]:
        evidence = [dict(rule, **receipt) for rule in version.get("evidence", [])
                    for receipt in witnessed.get(rule["action"], ())]
        considered.extend(dict(item, interpretation=version["id"]) for item in evidence)
        weight = sum(item["weight"] for item in evidence)
        _finite_number(weight, f"Interpretation evidence for {actor}")
        alternatives.append((weight + rng.random(), version, evidence))
    fixed = spec.get("fixedInterpretation")
    if fixed is None:
        _, chosen, matched = max(alternatives, key=lambda option: option[0])
    else:
        _, chosen, matched = next(option for option in alternatives if option[1]["id"] == fixed)
    return {"scene": scene["id"], "seed": seed, "actor": actor, "id": chosen["id"], "text": chosen["text"],
            "evidence": matched, "consideredEvidence": considered,
            **({"fixedInterpretation": fixed} if fixed is not None else {})}


def _heard_responses(scene, actor, options, events):
    tags = {option["tag"] for option in options}
    rules = [rule for rule in scene.get("heardResponses", ()) if rule["actor"] == actor and rule["tag"] in tags]
    if not rules:
        return []
    heard = {event["action"]: event["id"] for event in events
             if event["kind"] == "act" and actor in event["witnesses"]}
    return [dict(rule, event=heard[rule["heardAction"]]) for rule in rules if rule["heardAction"] in heard]


def _choose_action(actor, options, memory, rng, situation):
    priorities = dict(actor["priorities"])
    matched = {}
    for rule in actor.get("characterCard", {}).get("responses", []):
        if all(fact in memory for fact in rule["whenKnown"]):
            tag = rule["tag"]
            priorities[tag] = priorities.get(tag, 0) + rule["weight"]
            _finite_number(priorities[tag], f"Adjusted priority for {actor['id']}.{tag}")
            matched.setdefault(tag, []).append(rule)
    for rule in situation:
        tag = rule["tag"]
        priorities[tag] = priorities.get(tag, 0) + rule["weight"]
        _finite_number(priorities[tag], f"Adjusted priority for {actor['id']}.{tag}")
    choice = max(options, key=lambda action: priorities.get(action["tag"], 0) + rng.random())
    return choice, matched.get(choice["tag"], [])


def perform_scene(book, state, scene_index, seed, history=()):
    """Rehearse from a selected prefix and return a detached ledger and resulting state."""
    validate_book(book)
    if type(scene_index) is not int or not 0 <= scene_index < len(book["scenes"]):
        raise ValueError("Scene index is outside this book")
    if type(seed) is not int:
        raise ValueError("Take seed must be an integer")
    prior_scenes = [scene["id"] for scene in book["scenes"][:scene_index]]
    if _object(state, "state").get("completed") != prior_scenes:
        raise ValueError("The selected history must end immediately before this scene")
    scene = book["scenes"][scene_index]
    listeners = scene.get("earshot", [])
    result = deepcopy(state)
    place = scene["location"]
    cast = {actor["id"]: actor for actor in book["cast"]}
    fact_ids = {fact["id"] for fact in book["facts"]}
    authored = next(location["conditions"] for location in book["locations"] if location["id"] == place)
    try:
        local = _object(result["locations"][place], f"conditions at {place}")
        causes = _object(result["conditionSources"][place], f"condition receipts at {place}")
        knowledge = _object(result["knowledge"], "cast knowledge")
        if local.keys() != authored.keys() or local.keys() != causes.keys():
            raise ValueError(f"Selected state is missing or has extra conditions at {place}")
        _conditions(local, f"conditions at {place}")
        for source in causes.values():
            if source is not None:
                _text(source, f"condition receipt at {place}")
        for actor in (*scene["cast"], *listeners):
            memory = _object(knowledge[actor], f"knowledge of {actor}")
            if not fact_ids.issuperset(memory) or not set(cast[actor]["knows"]).issubset(memory):
                raise ValueError(f"Selected state has inconsistent facts for {actor}")
            for fact, source in memory.items():
                if source is None and fact not in cast[actor]["knows"]:
                    raise ValueError(f"Acquired fact {fact} has no witnessing event for {actor}")
                if source is not None:
                    _text(source, f"{actor}'s receipt for {fact}")
    except (KeyError, TypeError) as error:
        raise ValueError("Selected state is missing the location or cast of this scene") from error
    events = []
    used = set()
    departures = {entry["actor"]: entry["at"] for entry in scene.get("departures", [])}
    exits = {}

    def present_at(time):
        return [person for person in scene["cast"] if person not in exits
                and (person not in departures or time < departures[person])]

    def emit(beat, kind, actor, text, refs=(), witnesses=None, **detail):
        event_id = f"{scene['id']}@{seed}:e{len(events) + 1}"
        events.append({"id": event_id, "beat": beat, "kind": kind, "actor": actor, "text": text,
                       "witnesses": list(present if witnesses is None else witnesses),
                       **({"at": at} if at is not None else {}),
                       "refs": list(dict.fromkeys(ref for ref in refs if ref is not None)), **detail})
        return event_id

    def allowed_conditions(rule):
        return (all(local[key] == value for key, value in rule.get("requires", {}).items())
                and all(person in present for person in rule.get("requiresPresent", ()))
                and all(person not in present for person in rule.get("requiresAbsent", ())))

    def condition_receipts(rule):
        refs = [causes[key] for key in rule.get("requires", {})]
        if at is not None and (rule.get("requiresPresent") or rule.get("requiresAbsent")):
            refs.append(beat_receipt)
        refs.extend(exits[person] for person in rule.get("requiresAbsent", ()) if person in exits)
        return refs

    def apply_effects(changes, receipt):
        for key, value in changes.items():
            if local[key] != value:
                local[key] = value
                causes[key] = receipt

    at = scene["beats"][0].get("at")
    present = present_at(at)
    if scene.get("interpretations"):
        if [take["scene"] for take in history] != prior_scenes:
            raise ValueError("A scene with interpretations needs the ordered selected history")
        if history and "state" in history[-1] and history[-1]["state"] != state:
            raise ValueError("Interpretation history belongs to another branch state")
        for spec in scene["interpretations"]:
            if spec["actor"] in present:
                result.setdefault("interpretations", {})[spec["actor"]] = _interpret(scene, seed, spec, history)
    staging = scene.get("earshotText", {})
    opening_text = " ".join([scene["opening"], *(staging[person] for person in listeners if person in staging)])
    opening = emit(0, "frame", None, opening_text,
                   **({"earshot": list(listeners)} if "earshot" in scene else {}))
    for number, beat in enumerate(scene["beats"], 1):
        at = beat.get("at")
        present = present_at(at)
        beat_receipt = emit(number, "frame", None, beat["pressure"])
        cue = beat.get("cue")
        if cue is not None and allowed_conditions(cue):
            refs = condition_receipts(cue)
            receipt = emit(number, "cue", None, cue["text"], refs, set=dict(cue["set"]))
            apply_effects(cue["set"], receipt)

        order = list(scene["cast"])
        _rng(scene["id"], seed, number, None).shuffle(order)
        for actor in order:
            if actor not in present:
                continue
            memory = knowledge[actor]
            belief = result.get("interpretations", {}).get(actor, {})
            options = [action for action in scene["actions"]
                       if action["actor"] == actor and action["id"] not in used
                       and allowed_conditions(action)
                       and ("requiresInterpretation" not in action or action["requiresInterpretation"] == belief.get("id"))
                       and all(fact in memory for fact in (*action.get("knows", ()), *action.get("share", ())))]
            if not options:
                emit(number, "wait", actor, f"{cast[actor]['name']} waits.")
                continue
            rng = _rng(scene["id"], seed, number, actor)
            heard = _heard_responses(scene, actor, options, events)
            tags = {option["tag"] for option in options}
            audience = [dict(rule, event=opening) for rule in scene.get("audienceResponses", ())
                        if rule["actor"] == actor and rule["listener"] in listeners and rule["tag"] in tags]
            choice, motivators = _choose_action(cast[actor], options, memory, rng, [*heard, *audience])
            used.add(choice["id"])
            shared = choice.get("share", ())
            refs = condition_receipts(choice)
            refs.extend(memory[fact] for fact in (*choice.get("knows", ()), *shared))
            refs.extend(memory[fact] for rule in motivators for fact in rule["whenKnown"])
            refs.extend(rule["event"] for rule in (*heard, *audience))
            changes = choice.get("set", {})
            witnesses = [*present, *listeners] if choice.get("spoken") else present
            receipt = emit(number, "act", actor, choice["text"], refs, action=choice["id"],
                           share=list(shared), set=dict(changes), witnesses=witnesses,
                           **({"observe": list(choice["observe"])} if choice.get("observe") else {}),
                           **({"heardResponses": heard} if heard else {}),
                           **({"audienceResponses": audience} if audience else {}),
                           **({"leaveScene": True} if choice.get("leaveScene") else {}),
                           **({"motivators": deepcopy(motivators)} if motivators else {}))
            apply_effects(changes, receipt)
            for fact in choice.get("observe", ()):
                memory.setdefault(fact, receipt)
            for witness in witnesses:
                for fact in shared:
                    knowledge[witness].setdefault(fact, receipt)
            if choice.get("leaveScene"):
                exits[actor] = receipt
                present.remove(actor)

    result["completed"].append(scene["id"])
    return {"scene": scene["id"], "title": scene["title"], "seed": seed,
            "events": events, "state": result}
