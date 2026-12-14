"""Read-only integrity observer for a Book Studio branch and its exact Markdown export."""

import argparse
from copy import deepcopy
from itertools import zip_longest
import json
from pathlib import Path
import sys

from book_continuity import promise_history, validate_promises
from book_sim import validate_book
from book_studio import SAVE_NAME, check_world_extension, extend_state, fingerprint, read_json, take_record, world_of


def finding(code, owner, take, event, expected, observed, action):
    return {"code": code, "owner": owner, "scene": take.get("scene"), "take": take.get("takeId"),
            "event": event, "expected": expected, "observed": observed, "dmAction": action}


def report(findings, checked, available=True):
    status = ("flagged" if available else "unverified") if findings else "clear"
    return {"status": status, "checkedTakes": checked, "findings": findings}


def unavailable(detail, checked=0):
    issue = finding("unavailable_evidence", "archive", {}, None, "A playable packet and ordered takes",
                    detail, "Supply the scene packet and selected branch, then run the check again.")
    return report([issue], checked, False)


def check_events(take, actual, scene, initial_knowledge, earlier_ids, issues):
    """Check actor knowledge against declared actions and witnesses independently of replay."""
    actions = {a["id"]: a for a in scene["actions"]}
    scheduled = {entry["actor"]: entry["at"] for entry in scene.get("departures", [])}
    left = {}
    opening_id = None
    knowledge = deepcopy(initial_knowledge)
    prior_acts = {}
    if not isinstance(actual, list):
        issues.append(finding("invalid_events", "recorder", take, None, "event list", actual, "Restore the event ledger."))
        return knowledge
    for expected, observed in zip_longest(take["events"], actual):
        if expected is None or not isinstance(observed, dict):
            event = (expected or (observed if isinstance(observed, dict) else {})).get("id")
            issues.append(finding("event_sequence", "recorder", take, event, expected, observed,
                                  "Recover the recorded branch before continuing."))
            continue
        event = expected["id"]
        for key in sorted(set(expected) | set(observed)):
            if key in expected and key in observed and observed[key] == expected[key] and type(observed[key]) is type(expected[key]):
                continue
            owner = {"cue": "DM", "act": "actor", "wait": "actor", "frame": "DM"}[expected["kind"]]
            if key in ("id", "witnesses", "refs", "beat", "kind", "at"):
                owner = "recorder"
            issues.append(finding("event_" + key, owner, take, event, expected.get(key), observed.get(key),
                                  "Compare this event to the indicated scene and seeded performance."))
        refs = observed.get("refs")
        if isinstance(refs, list):
            for ref in refs:
                if not isinstance(ref, str) or ref not in earlier_ids:
                    issues.append(finding("missing_receipt", "recorder", take, event, "An earlier event on this branch",
                                          ref, "Restore the receipt on this branch."))
        # The listener can hear a spoken act without joining the floor or seeing private observations.
        at = scene["beats"][max(0, expected["beat"] - 1)].get("at")
        present = [actor for actor in scene["cast"] if actor not in left
                   and (actor not in scheduled or scheduled[actor] > at)]
        action_id = observed.get("action")
        action = actions.get(action_id) if isinstance(action_id, str) and observed.get("kind") == "act" else None
        witnesses = list(present)
        if action and action.get("spoken") and action["actor"] in present and observed.get("actor") == action["actor"]:
            witnesses.extend(scene.get("earshot", []))
        if observed.get("witnesses") != witnesses:
            issues.append(finding("invalid_witness_scope", "recorder", take, event, witnesses,
                                  observed.get("witnesses"), "Restore the witness list for this beat."))
        if observed.get("at") != at:
            issues.append(finding("beat_time", "recorder", take, event, at, observed.get("at"),
                                  "Check the scene clock before resolving the turn."))
        if expected["beat"] == 0 and expected["kind"] == "frame":
            opening_id = event
            if observed.get("earshot", []) != scene.get("earshot", []):
                issues.append(finding("audience_setup", "DM", take, event, scene.get("earshot", []),
                                      observed.get("earshot"), "Check who the scene places within earshot."))
        if observed.get("kind") in ("act", "wait") and observed.get("actor") not in present:
            issues.append(finding("offstage_turn", "actor", take, event, present, observed.get("actor"),
                                  "Only cast members still present may take this turn."))
        if action:
            actor = action["actor"]
            if observed.get("actor") == actor and actor in present:
                if (any(p not in present for p in action.get("requiresPresent", []))
                        or any(p in present for p in action.get("requiresAbsent", []))):
                    issues.append(finding("unavailable_action", "actor", take, event, present, action_id,
                                          "Check the action's attendance requirements against the departure schedule."))
                    continue
                for person in action.get("requiresAbsent", []):
                    if person in left and (not isinstance(refs, list) or left[person] not in refs):
                        issues.append(finding("missing_exit_receipt", "recorder", take, event, left[person], refs,
                                              "Cite the action that took this person out of the conversation."))
                audience_rules = [rule for rule in scene.get("audienceResponses", [])
                                  if rule["actor"] == actor and rule["listener"] in scene.get("earshot", [])]
                adjustments = observed.get("audienceResponses", [])
                if isinstance(adjustments, list):
                    authorized = [dict(rule, event=opening_id) for rule in audience_rules]
                    for adjustment in adjustments:
                        if (adjustment not in authorized or not isinstance(refs, list) or opening_id not in refs):
                            issues.append(finding("unfounded_audience_response", "actor", take, event,
                                                  authorized, adjustment, "Verify the listener and cite the scene setup."))
                    for rule in authorized:
                        if rule["tag"] == action["tag"] and rule not in adjustments:
                            issues.append(finding("missing_audience_response", "recorder", take, event, rule,
                                                  adjustments, "Restore the audience adjustment on the selected action."))
                requirements = [*action.get("knows", []), *action.get("share", [])]
                for fact in dict.fromkeys(requirements):
                    if fact not in knowledge[actor]:
                        issues.append(finding("unwitnessed_fact", "actor", take, event,
                                              "A previous disclosure to this actor or initial knowledge",
                                              {"actor": actor, "fact": fact}, "Review what the actor could know at this beat."))
                for fact in action.get("share", []):
                    if fact in knowledge[actor]:
                        for witness in witnesses:
                            knowledge[witness].setdefault(fact, event)
                for fact in action.get("observe", []):
                    knowledge[actor].setdefault(fact, event)
                responses = observed.get("heardResponses", [])
                if isinstance(responses, list):
                    for response in responses:
                        receipt = response.get("event") if isinstance(response, dict) else None
                        source = prior_acts.get(receipt) if isinstance(receipt, str) else None
                        if (source is None or source["action"] != response.get("heardAction")
                                or actor not in source["witnesses"] or not isinstance(refs, list) or receipt not in refs):
                            issues.append(finding("unheard_response", "actor", take, event,
                                                  "A cited earlier action heard by this actor in this scene", response,
                                                  "Check the spoken question and its audience before adjusting the reply."))
                if action.get("leaveScene"):
                    left[actor] = event
            # Ignore the recorded witness list when resolving later hearing receipts.
            prior_acts[event] = {"action": action_id, "witnesses": witnesses}
        if isinstance(observed.get("id"), str):
            earlier_ids.add(observed["id"])
    return knowledge


def check_interpretations(take, state, history, issues, scene=None):
    beliefs = state.get("interpretations", {}) if isinstance(state, dict) else {}
    for spec in (scene or {}).get("interpretations", []):
        if "fixedInterpretation" not in spec or spec["actor"] not in take["events"][0]["witnesses"]:
            continue
        belief = beliefs.get(spec["actor"]) if isinstance(beliefs, dict) else None
        ident = spec["fixedInterpretation"]
        if (not isinstance(belief, dict) or belief.get("id") != ident or belief.get("fixedInterpretation") != ident):
            issues.append(finding("fixed_interpretation", "continuity", take, None, ident, belief,
                                  "Restore the declared private interpretation for this performance."))
    if not isinstance(beliefs, dict) or not beliefs:
        return
    earlier = {event["id"]: (previous["scene"], event) for previous in history for event in previous["events"]}
    for actor, belief in beliefs.items():
        if not isinstance(belief, dict) or belief.get("scene") != take["scene"]:
            continue
        for field in ("evidence", "consideredEvidence"):
            citations = belief.get(field, [])
            if not isinstance(citations, list):
                continue
            for citation in citations:
                event = citation.get("event") if isinstance(citation, dict) else None
                source = earlier.get(event) if isinstance(event, str) else None
                if (source is None or source[0] != citation.get("scene")
                        or source[1].get("action") != citation.get("action") or actor not in source[1]["witnesses"]):
                    issues.append(finding("unwitnessed_interpretation", "continuity", take, event,
                                          "An earlier selected action witnessed by the interpreting actor", citation,
                                          "Rebuild the actor's private reading from their own encounters."))


def check_state(take, observed, expected, knowledge, issues):
    if not isinstance(observed, dict):
        issues.append(finding("invalid_state", "recorder", take, None, "state object", observed,
                              "Restore the branch checkpoint."))
        return
    recorded_knowledge = observed.get("knowledge")
    if not isinstance(recorded_knowledge, dict):
        issues.append(finding("invalid_knowledge", "recorder", take, None, "witness knowledge", recorded_knowledge,
                              "Rebuild the knowledge record from the scene's disclosures."))
    else:
        for actor in sorted(knowledge.keys() | recorded_knowledge.keys()):
            required, actual = knowledge.get(actor), recorded_knowledge.get(actor)
            if required == actual:
                continue
            if not isinstance(required, dict) or not isinstance(actual, dict):
                issues.append(finding("knowledge_actor", "recorder", take, None, {actor: required}, {actor: actual},
                                      "Restore the actor's knowledge record."))
                continue
            for fact in sorted(required.keys() | actual.keys()):
                if fact in required and fact in actual and required[fact] == actual[fact]:
                    continue
                receipt = required.get(fact) or actual.get(fact)
                issues.append(finding("knowledge_receipt", "recorder", take, receipt,
                                      {"actor": actor, "fact": fact, "known": fact in required, "receipt": required.get(fact)},
                                      {"known": fact in actual, "receipt": actual.get(fact)},
                                      "Check who heard this disclosure before briefing the next scene."))
    for key in sorted((observed.keys() | expected.keys()) - {"knowledge"}):
        if key not in expected or key not in observed or observed[key] != expected[key]:
            issues.append(finding("state_" + key, "recorder", take, None, expected.get(key), observed.get(key),
                                  "Rebuild this checkpoint from the selected history."))


def check_draft(book, takes, draft, issues):
    # Build line-to-event provenance so a renderer alert identifies the affected source.
    lines = []
    def append(text, take, event=None):
        for line in (text + "\n\n").splitlines(keepends=True):
            lines.append((line, take, event))
    append("# " + book["title"], takes[0])
    for take in takes:
        append("## " + take["title"], take)
        for event in take["events"]:
            if event["kind"] != "wait":
                append(event["text"], take, event["id"])
    lines.pop()  # Book Studio exports one trailing newline after the last event.
    actual = draft.replace("\r\n", "\n").splitlines(keepends=True)
    for number, (entry, rendered) in enumerate(zip_longest(lines, actual), 1):
        text, take, event = entry or (None, lines[-1][1], lines[-1][2])
        if text != rendered:
            issues.append(finding("draft_line", "renderer", take, event, {"line": number, "text": text},
                                  {"line": number, "text": rendered},
                                  "Compare the exact export to its source event. Store intentional edits as revisions."))
            return


def _audit(book, takes, draft, save):
    validate_book(book)
    validate_promises(book)
    if not isinstance(takes, list) or not takes:
        return unavailable("No selected takes to audit.")
    if len(takes) > len(book["scenes"]):
        return unavailable("The book is missing one or more selected scenes.")
    issues, rebuilt, earlier_ids = [], [], set()
    state = previous_world = prior_id = None
    for index, actual in enumerate(takes):
        scene = book["scenes"][index]
        if not isinstance(actual, dict) or type(actual.get("seed")) is not int:
            return unavailable(f"Missing integer seed for scene {scene['id']}.", index)
        if save is None:
            world = world_of(book)
        else:
            world_id = actual.get("world")
            world = save["worlds"].get(world_id) if isinstance(world_id, str) else None
            if not isinstance(world, dict) or fingerprint(world) != world_id:
                issues.append(finding("world_snapshot", "archive", actual, None, "Saved world matching its hash", world_id,
                                      "Restore the original world snapshot before reviewing this take."))
                return report(issues, index)
        authorized = dict(world, scenes=book["scenes"][:index + 1])
        if previous_world != world:
            if previous_world is not None:
                check_world_extension(previous_world, world)
            state = extend_state(authorized, state)
        canonical, next_state = take_record(authorized, state, index, actual["seed"], fingerprint(world), prior_id, rebuilt)
        compared = {"scene", "title"} if save is None else (set(actual) | set(canonical)) - {"events"}
        for key in sorted(compared):
            if key not in actual or key not in canonical or actual[key] != canonical[key]:
                issues.append(finding("take_" + key, "archive", canonical, None, canonical.get(key), actual.get(key),
                                      "Check the selected branch and its packet revision."))
        knowledge = check_events(canonical, actual.get("events"), scene, state["knowledge"], earlier_ids, issues)
        recorded_state = next_state
        if save is None:
            if "state" not in actual:
                return unavailable(f"Missing raw performance state for scene {scene['id']}.", index)
            recorded_state = actual["state"]
            check_state(canonical, recorded_state, next_state, knowledge, issues)
        elif index == len(takes) - 1:
            recorded_state = save.get("state")
            check_state(canonical, recorded_state, next_state, knowledge, issues)
        check_interpretations(canonical, recorded_state, rebuilt, issues, scene)
        # Also check the simulator's own knowledge state for a systematic witnessing error.
        if next_state["knowledge"] != knowledge and actual.get("events") == canonical["events"]:
            issues.append(finding("replay_witnessing", "recorder", canonical, None, knowledge, next_state["knowledge"],
                                  "Review the recorded disclosure and its witness policy."))
        rebuilt.append(canonical)
        state, prior_id, previous_world = next_state, canonical["takeId"], world
    if save is not None:
        check_world_extension(previous_world, world_of(book))
    try:
        promise_history(book, rebuilt)
    except ValueError as error:
        # The continuity decision includes its event receipt. Resolve it to this exact take.
        message = str(error)
        event = message.rsplit(" at ", 1)[-1]
        take = next((t for t in rebuilt if any(e["id"] == event for e in t["events"])), rebuilt[-1])
        issues.append(finding("promise_history", "continuity", take, event,
                              "One witnessed opening followed by a matching resolution", message,
                              "Check the promise's parties and opening action on this branch."))
    if draft is not None:
        if not isinstance(draft, str):
            return unavailable("An exact draft must be supplied as text.", len(takes))
        check_draft(book, rebuilt, draft, issues)
    return report(issues, len(takes))


def audit_takes(book, takes, draft=None):
    """Audit ordered perform_scene results from one packet, optionally against exact export text."""
    try:
        return _audit(book, takes, draft, None)
    except (KeyError, TypeError, ValueError) as error:
        return unavailable(str(error))


def audit_save(book, save, draft=None):
    """Audit an in-memory Studio snapshot against its historical worlds and optional export text."""
    if (not isinstance(save, dict) or type(save.get("version")) is not int or save["version"] != 1
            or not isinstance(save.get("worlds"), dict)):
        return unavailable("Unknown campaign save format.")
    try:
        return _audit(book, save.get("takes"), draft, save)
    except (KeyError, TypeError, ValueError) as error:
        return unavailable(str(error))


def audit_project(project, draft=None):
    """Audit a saved branch against each selected historical world and optional draft file."""
    project = Path(project)
    try:
        book = read_json(project / "book.json")
        path = project / SAVE_NAME
        if not path.is_file():
            return unavailable("No selected campaign checkpoint.")
        save = read_json(path)
        text = Path(draft).read_text(encoding="utf-8") if draft is not None else None
        return audit_save(book, save, text)
    except (OSError, UnicodeError, KeyError, TypeError, ValueError) as error:
        return unavailable(str(error))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--draft", type=Path, help="Check an exact Book Studio export")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = audit_project(args.project, args.draft)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=True))
    else:
        print(f"{result['status']} | {result['checkedTakes']} takes checked")
        for alert in result["findings"]:
            print(f"{alert['code']} | {alert['owner']} | {alert['scene']} | {alert['event']}")
            print(f"Expected {alert['expected']!r}; observed {alert['observed']!r}. {alert['dmAction']}")
    return {"clear": 0, "flagged": 1, "unverified": 2}[result["status"]]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
