"""Fork one real village clock before supper and follow both histories through breakfast."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from object_calibration import resolve_gain
from personality import mood, validate_profiles
from village import DAY, PEOPLE, SUPPER, _Village

FOCUS = 2
INEZ = FOCUS  # Original named cast; retained for existing callers.
CLASSIC_NAMES = tuple(row[0] for row in PEOPLE)
MORNING_END = 7 * 60 + 30
ATTENDANCE = Path(__file__).with_name("results") / "fear-policies.json"


def checkpoint(seed, day, profiles, prize, invite, object_influence=None, *, roster=None, minute_of_day=None):
    start = (day - 1) * DAY + (min(SUPPER, invite) - 1 if minute_of_day is None else minute_of_day)
    weights = json.loads(ATTENDANCE.read_bytes())["weights"]
    if roster is None:
        profiles = validate_profiles(profiles)
    world = _Village(seed, day + 1, prize, invite, weights, False, True, True, True,
                     "interactive", personalities=profiles, object_influence=resolve_gain(object_influence), roster=roster)
    if start >= 0:
        world.advance_until(start)
    return world


def place_name(key, names=CLASSIC_NAMES):
    if key.startswith("home") and key[4:].isdigit():
        return names[int(key[4:])] + "’s home"
    return key.title()


def state(world, day, names=None):
    person = world.people[FOCUS]
    hunger, energy = person.needs(world.now)
    effective = world.effective_profile(person)
    outlook = mood(effective, hunger, energy)
    if names is None:
        names = tuple(p.name for p in world.people)
    location = person.journey[1] if person.journey else person.place
    place = place_name(location, names)
    if person.journey:
        place = "To " + place
    breakfast = person.breakfast.get(day + 1, {})
    return {"minute": world.now, "hunger": round(hunger, 2), "energy": round(energy, 2),
            "mood": outlook["name"], "mood_strain": round(outlook["strain"], 3), "place": place,
            "action": person.mode.title(), "coins": person.coins, "assertiveness": person.personality["assertiveness"],
            "base_composure": person.personality["composure"], "composure": round(effective["composure"], 3),
            "supper": day in person.supper, "breakfast": breakfast.get("finished", False),
            "reason": person.reason, "practical_trust": {i: round(t, 3) for i, t in person.practical_trust.items()},
            "trust": {i: round(t, 3) for i, t in person.trust.items()}}


def spectator_event(event, names=CLASSIC_NAMES):
    audience = event.get("audience", "public")
    if audience != "public" and (audience != "private" or FOCUS not in event.get("witnesses", ())):
        return None
    # Outcome reviews and nested referee receipts are never part of the branch feed.
    row = {k: event[k] for k in ("minute", "type", "text", "actors", "audience", "actor", "to", "subject",
                                 "uid", "ref", "move", "match_day", "minutes_left", "meal", "choice",
                                 "recipient") if k in event}
    if event["type"] == "object_action":
        row.update({k: event[k] for k in ("object_id", "object_kind", "action", "holder", "support", "place", "state",
                                          "destination", "walking_minutes", "riding_minutes") if k in event})
    if event["type"] in ("object_intent", "object_interpretation"):
        # Only the owner of a private receipt can supply the inspector's perspective.
        if audience != "private" or event.get("actor") != FOCUS:
            return None
        if event["type"] == "object_intent":
            fields = ("object_id", "goal", "reason", "source_uid")
        else:
            fields = ("object_id", "giver", "inference", "familiarity", "trust_before", "trust_after",
                      "trust_delta", "base_composure", "composure_before", "composure_after", "composure_delta")
        row.update({k: event[k] for k in fields if k in event})
    if event["type"] == "breakfast_choice":
        row.update({k: event[k] for k in ("witnessed", "terms", "score") if k in event})
    if event["type"] == "game_votes" and FOCUS in event["votes"]:
        choice = event["votes"][FOCUS]
        action = "abstained" if choice is None else f"voted for {names[choice]}"
        row["text"] += f" {names[FOCUS]} {action}."
    return row


def run_branch(world, day, end, label, *, supper=None, assertiveness=None):
    if supper is not None:
        world.supper_override = (day, supper)
    if assertiveness is not None:
        world.people[FOCUS].personality["assertiveness"] = assertiveness
    names = tuple(p.name for p in world.people)
    world.trace = True
    frames = [state(world, day, names)]
    opening_objects = []
    for record in world.object_world.interactions:
        fact = record["public"]
        if fact["action"] == "purchase":
            opening_objects.append({k: fact[k] for k in ("object_id", "kind", "minute", "actor", "place")})
    events = []
    cursor = len(world.events)
    while world.now < end:
        # Keep the state on the spectator's clock even on an entirely quiet night.
        when = min(end, world.now + 15, world.queue[0][0] if world.queue else end)
        world.advance_until(when)
        for event in world.events[cursor:]:
            row = spectator_event(event, names)
            if row is not None:
                events.append(row)
        cursor = len(world.events)
        frames.append(state(world, day, names))
        world.frames.clear()
    ate = day in world.people[FOCUS].supper
    return {"label": label, "frames": frames, "events": events, "opening_objects": opening_objects,
            "eaten": ate, "requested": supper}


def replay_evening(seed, day, profiles, mode, assertiveness, *, prize=40, invite=1140, object_influence=None,
                   roster=None):
    if mode not in ("supper", "assertiveness"):
        raise ValueError("Choose supper or assertiveness")
    if type(day) is not int or day < 1:
        raise ValueError("Choose a positive village day")
    if type(prize) is not int or prize < 0 or type(invite) is not int or not 0 <= invite < DAY:
        raise ValueError("Invalid evening offer")
    if mode == "assertiveness" and (type(assertiveness) is not int or not 0 <= assertiveness <= 100):
        raise ValueError("Assertiveness must be an integer from 0 to 100")
    gain = resolve_gain(object_influence)
    original = checkpoint(seed, day, profiles, prize, invite, gain, roster=roster)
    profiles = {p.id: p.personality.copy() for p in original.people}
    name = original.people[FOCUS].name
    start, end = original.now, day * DAY + MORNING_END
    # Copy the queue, private memories, trained minds and already sampled future
    # together. No subsequent choice draws fresh roles or resets either village.
    other = deepcopy(original)
    inputs = [str(seed), day, profiles, prize, invite, start, gain]
    if roster is not None:
        roster = [{**p, "personality": profiles[p["id"]]} for p in original.roster]
        inputs.append(roster)
    recipe = json.dumps(inputs, sort_keys=True)
    token = sha256(recipe.encode()).hexdigest()[:12]
    if mode == "supper":
        left = run_branch(original, day, end, f"{name} tries to eat supper", supper="eat")
        right = run_branch(other, day, end, f"{name} skips supper", supper="skip")
    else:
        initial = profiles[FOCUS]["assertiveness"]
        left = run_branch(original, day, end, f"{name} at {initial} assertiveness")
        right = run_branch(other, day, end, f"{name} at {assertiveness} assertiveness", assertiveness=assertiveness)
    return {"seed": str(seed), "day": day, "mode": mode, "start": start, "end": end,
            "prize": prize, "invite": invite, "object_influence": gain, "checkpoint": token, "branches": [left, right],
            **({"roster": roster} if roster is not None else {})}
