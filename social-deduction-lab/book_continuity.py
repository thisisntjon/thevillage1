"""Project selected scene receipts into director briefs and limited actor memories."""

from copy import deepcopy

from book_sim import _list, _object, _text


def validate_promises(book):
    cast = {actor["id"] for actor in book["cast"]}
    for scene in book["scenes"]:
        for action in scene["actions"]:
            label = f"{scene['id']}.{action['id']}.promiseEvents"
            seen = set()
            for item in _list(action.get("promiseEvents", []), label):
                _object(item, label)
                ident = _text(item.get("id"), f"{label}.id")
                if ident in seen:
                    raise ValueError(f"Repeated promise {ident!r} on {label}")
                seen.add(ident)
                status = item.get("status")
                if status not in ("open", "kept", "missed"):
                    raise ValueError(f"Promise {ident!r} needs status open, kept or missed")
                if "acknowledges" in item:
                    if type(item["acknowledges"]) is not bool or (item["acknowledges"] and status == "open"):
                        raise ValueError(f"Promise {ident!r} can acknowledge only a terminal status")
                for key in ("debtor", "creditor"):
                    person = _text(item.get(key), f"{label}.{key}")
                    if person not in cast or (status == "open" and person not in scene["cast"]):
                        raise ValueError(f"Promise {ident!r} needs a known {key} present at its opening")
                if status == "open" or "text" in item:
                    _text(item.get("text"), f"{label}.text")


def _receipt(take, event):
    receipt = {"takeId": take["takeId"], "scene": take["scene"], "event": event["id"]}
    if "at" in event:
        receipt["at"] = event["at"]
    return receipt


def promise_history(book, takes, actor=None):
    """List selected promises with debtor, creditor, text and receipt history.

    Passing an actor returns the latest status that actor witnessed for each opening they saw.
    Takes are studio records with takeId, scene and events.
    """
    scenes = {s["id"]: s for s in book["scenes"]}
    promises = {}
    for take in takes:
        actions = {a["id"]: a for a in scenes[take["scene"]]["actions"]}
        for event in take["events"]:
            if event["kind"] != "act":
                continue
            for item in actions[event["action"]].get("promiseEvents", []):
                ident, status = item["id"], item["status"]
                acknowledgment = item.get("acknowledges", False)
                if status == "open":
                    if ident in promises:
                        raise ValueError(f"Promise {ident!r} already opened on this branch at {event['id']}")
                    if not {item["debtor"], item["creditor"]}.issubset(event["witnesses"]):
                        raise ValueError(f"Promise {ident!r} needs both parties at its opening at {event['id']}")
                    promises[ident] = {k: item[k] for k in ("id", "text", "debtor", "creditor")}
                    promises[ident]["history"] = []
                else:
                    previous = promises.get(ident)
                    expected = status if acknowledgment else "open"
                    if (previous is None or previous["status"] != expected
                            or any(previous[k] != item[k] for k in ("debtor", "creditor"))):
                        if acknowledgment:
                            raise ValueError(f"Promise {ident!r} has no matching resolution to report at {event['id']}")
                        raise ValueError(f"Promise {ident!r} has no matching open commitment at {event['id']}")
                    if acknowledgment and not any(entry["status"] == status and event["actor"] in entry["witnesses"]
                                                  for entry in previous["history"]):
                        raise ValueError(f"Actor lacks a receipt for promise {ident!r} at {event['id']}")
                promise = promises[ident]
                promise["status"] = status
                entry = dict(_receipt(take, event), status=status, witnesses=list(event["witnesses"]))
                if acknowledgment:
                    entry["acknowledges"] = True
                promise["history"].append(entry)
    history = list(promises.values())
    return _visible_promises(history, actor) if actor is not None else history


def _selected(takes):
    return {"count": len(takes), "head": takes[-1]["takeId"] if takes else None}


def _knowledge(book, state, actor, receipts):
    facts = {fact["id"]: fact["text"] for fact in book["facts"]}
    memory = state["knowledge"].get(actor["id"], dict.fromkeys(actor["knows"]))
    return [{"id": key, "text": facts[key],
             "source": receipts[event] if event else {"authoredIn": "cast", "actor": actor["id"]}}
            for key, event in memory.items()]


def _visible_promises(promises, actor):
    visible = []
    for promise in promises:
        # A witnessed fulfillment alone doesn't establish what the absent actor promised earlier.
        if actor not in promise["history"][0]["witnesses"]:
            continue
        entries = [e for e in promise["history"] if actor in e["witnesses"]]
        visible.append(dict(promise, history=entries, status=entries[-1]["status"]))
    return visible


def continuity_brief(book, save, actor=None):
    """Build a pre-scene handoff from a verified branch. Actor views contain no DM-only brief."""
    takes, state = save["takes"], save["state"]
    receipts = {event["id"]: _receipt(take, event) for take in takes for event in take["events"]}
    cast = {person["id"]: person for person in book["cast"]}
    readings = state.get("interpretations", {})
    if actor is not None:
        if actor not in cast:
            raise ValueError(f"Unknown actor {actor!r}")
        view = {"audience": "actor", "actor": actor, "branch": _selected(takes),
                "knownFacts": _knowledge(book, state, cast[actor], receipts),
                "promises": promise_history(book, takes, actor)}
        overheard = []
        for scene, take in zip(book["scenes"], takes):
            if actor not in scene.get("earshot", ()):
                continue
            spoken = {a["id"] for a in scene["actions"] if a.get("spoken")}
            for event in take["events"]:
                if event.get("action") in spoken and actor in event["witnesses"]:
                    overheard.append({"speaker": event["actor"], "action": event["action"], "text": event["text"],
                                      "source": receipts[event["id"]]})
        if overheard:
            view["overheard"] = overheard
        if actor in readings:
            view["privateInterpretation"] = deepcopy(readings[actor])
        return view

    index = len(takes)
    promises = promise_history(book, takes)
    next_scene = book["scenes"][index] if index < len(book["scenes"]) else None
    scene_brief = None
    if next_scene is not None:
        scene_brief = {k: next_scene[k] for k in ("id", "title", "location", "cast", "question")}
        if "earshot" in next_scene:
            scene_brief["earshot"] = list(next_scene["earshot"])
        if "at" in next_scene["beats"][0]:
            scene_brief["beatTimes"] = [beat["at"] for beat in next_scene["beats"]]
            scene_brief["departures"] = [dict(entry) for entry in next_scene.get("departures", [])]
    metadata = book.get("metadata")
    questions = metadata.get("openQuestions", []) if isinstance(metadata, dict) else []
    locations = {}
    for place in book["locations"]:
        ident = place["id"]
        values = state["locations"].get(ident, place["conditions"])
        sources = state["conditionSources"].get(ident, {})
        locations[ident] = {key: {"value": value,
                                  "source": receipts[sources[key]] if sources.get(key)
                                  else {"authoredIn": "locations", "location": ident}}
                            for key, value in values.items()}
    return {"audience": "dm", "kind": "beforeScene", "branch": _selected(takes), "title": book["title"],
            "nextScene": scene_brief,
            "authorQuestions": questions if isinstance(questions, list) else [],
            "factsByActor": {key: _knowledge(book, state, person, receipts) for key, person in cast.items()},
            "locations": locations, "promises": promises,
            **({"privateInterpretations": deepcopy(readings)} if readings else {}),
            "lastScene": _scene_update(save, promises)}


def _scene_update(save, promises):
    takes = save["takes"]
    if not takes:
        return None
    take = takes[-1]
    actions = [{"action": e.get("action"), "kind": e["kind"], "actor": e["actor"], "text": e["text"],
                "witnesses": list(e["witnesses"]), "source": _receipt(take, e)}
               for e in take["events"] if e["kind"] in ("act", "cue")]
    sources = {e["id"]: _receipt(take, e) for e in take["events"]}
    learned = [{"actor": actor, "fact": fact, "source": sources[receipt]}
               for actor, memory in save["state"]["knowledge"].items()
               for fact, receipt in memory.items() if receipt in sources]
    changes = [{"location": place, "condition": key, "value": save["state"]["locations"][place][key],
                "source": sources[receipt]}
               for place, fields in save["state"]["conditionSources"].items()
               for key, receipt in fields.items() if receipt in sources]
    updates = [{"id": p["id"], "text": p["text"], "debtor": p["debtor"], "creditor": p["creditor"], **entry}
               for p in promises for entry in p["history"] if entry["takeId"] == take["takeId"]]
    readings = {actor: deepcopy(reading) for actor, reading in save["state"].get("interpretations", {}).items()
                if reading["scene"] == take["scene"]}
    return {"scene": take["scene"], "title": take["title"], "takeId": take["takeId"],
            **({"privateInterpretations": readings} if readings else {}),
            "decisions": actions, "learned": learned, "changedConditions": changes,
            "promiseEvents": updates}


def continuity_review(book, save):
    return {"audience": "dm", "kind": "afterScene", "branch": _selected(save["takes"]),
            "lastScene": _scene_update(save, promise_history(book, save["takes"]))}


def format_handoff(report):
    """Print the same limited view that has already been projected for the intended recipient."""
    selected = report["branch"]["count"]
    lines = [f"Continuity • {report['audience']} • {selected} selected scene(s)"]
    if report["audience"] == "actor":
        lines.append(f"Actor: {report['actor']}")
        for fact in report["knownFacts"]:
            lines.append(f"  {fact['text']} [{fact['source'].get('event', 'starting knowledge')}]")
        for line in report.get("overheard", []):
            lines.append(f"  Heard {line['speaker']}: {line['text']} [{line['source']['event']}]")
        if "privateInterpretation" in report:
            lines.append(f"  Private interpretation: {report['privateInterpretation']['text']}")
    elif report["kind"] == "beforeScene":
        scene = report["nextScene"]
        lines.append(f"Next: {scene['title']} ({scene['id']})" if scene else "Current brief completed.")
        if scene:
            lines.append(f"Scene question: {scene['question']}")
            if scene.get("earshot"):
                lines.append("Within earshot: " + ", ".join(scene["earshot"]))
            if "beatTimes" in scene:
                lines.append("Scene times: " + ", ".join(scene["beatTimes"]))
                for departure in scene["departures"]:
                    lines.append(f"  {departure['actor']} leaves at {departure['at']}")
        for actor, facts in report["factsByActor"].items():
            lines.append(f"  {actor} knows: " + ", ".join(fact["id"] for fact in facts))
        for question in report["authorQuestions"]:
            lines.append(f"Author review: {question}")
    for promise in report.get("promises", []):
        last = promise["history"][-1]["event"]
        lines.append(f"  {promise['debtor']} → {promise['creditor']}: {promise['text']} [{promise['status']}, {last}]")
    scene = report.get("lastScene")
    if scene:
        lines.append(f"Last selected scene: {scene['title']} ({scene['takeId']})")
        for move in scene["decisions"]:
            lines.append(f"  {move['actor'] or 'DM'}: {move['text']} [{move['source']['event']}]")
        for actor, reading in scene.get("privateInterpretations", {}).items():
            lines.append(f"  {actor}'s private interpretation: {reading['text']}")
        for change in scene["learned"]:
            lines.append(f"  {change['actor']} learned {change['fact']} [{change['source']['event']}]")
        for change in scene["changedConditions"]:
            lines.append(f"  {change['location']}.{change['condition']} = {change['value']} [{change['source']['event']}]")
        for change in scene["promiseEvents"]:
            lines.append(f"  {change['id']} {change['status']} [{change['event']}]")
    elif report.get("kind") == "afterScene":
        lines.append("No scene has been selected.")
    return "\n".join(lines)
