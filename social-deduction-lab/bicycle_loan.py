"""A late handoff, the lender's account of it, and tomorrow's loan decision."""

from dataclasses import dataclass


RETURN_CLAIM = "The bridge was blocked. I had to take the long way back."


def clock(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}"


@dataclass(frozen=True)
class ReturnObservation:
    """Only the testimony and the lender's own sightline at the agreed time."""
    statement: str
    sight: str | None


def assess_return(trust, forgiveness, observation):
    """Update beliefs from a late return accompanied by this specific explanation."""
    # Authored likelihoods given that the borrower has already arrived late.
    # A trusted neighbor is less likely to invent an obstruction. A sighting at
    # the right time supports the story but cannot account for every minute.
    blocked = .30 * .90
    other_delay = .70 * (.08 + .80 * (1 - trust))
    if observation.sight == "blocked":
        blocked *= .92
        other_delay *= .12
        source = "I saw the barrier across the bridge when the bicycle was due."
    elif observation.sight == "clear":
        blocked *= .08
        other_delay *= .88
        source = "I saw a clear crossing when the bicycle was due."
    else:
        source = "I heard the explanation at the handoff. I had no view of the crossing."
    credibility = blocked / (blocked + other_delay)
    # Felt blame also depends on how readily this lender forgives an avoidable delay.
    blame = (1 - credibility) * (1 - .52 * forgiveness / 100)
    trust_after = (3 * trust + credibility) / 4
    return {"credibility": credibility, "accepts": credibility >= .5, "blame": blame,
            "trust_before": trust, "trust_after": trust_after, "statement": observation.statement,
            "sight": observation.sight, "reason": source + f" I put the chance that it explains the delay at {credibility:.0%}."}


def decide_loan(profile, assessment, *, delay, missed, next_due_at, next_depart_at,
                own_minutes_saved, borrower_minutes_saved):
    """Compare helping a neighbor with protecting the lender's commute.

    All inputs are things the lender knows before answering the second request.
    Costs and benefits use the lender's valuation of one minute of time.
    """
    trust = assessment["trust_after"]
    concern = .23 + .40 * profile["tact"] / 100 + .12 * trust
    help_value = concern * borrower_minutes_saved
    buffer = next_depart_at - next_due_at
    # Make an ex-ante comparison of two feasible plans. Waiting incurs any
    # delay beyond departure time. Leaving at that time on foot incurs the
    # longer journey only if the bicycle is still out.
    on_time_wait = max(0, -buffer)
    repeat_wait = max(0, delay - buffer)
    risk = .12 + .40 * (1 - trust) + .20 * (1 - assessment["credibility"])
    wait_cost = (1 - risk) * on_time_wait + risk * repeat_wait
    missing_at_departure = (1 - risk) * (on_time_wait > 0) + risk * (repeat_wait > 0)
    walk_cost = missing_at_departure * own_minutes_saved
    commute_cost = min(wait_cost, walk_cost)
    grievance = missed * assessment["blame"] * (.18 + .12 * profile["assertiveness"] / 100)
    terms = {"helping": help_value, "commute": -commute_cost, "grievance": -grievance}
    margin = sum(terms.values())
    lend = margin > 0
    if buffer < 0:
        schedule = f"Even a punctual return comes {-buffer} minutes after I need to set off."
    elif buffer >= delay:
        schedule = f"I have {buffer} minutes to spare. Yesterday's {delay}-minute delay would fit."
    else:
        schedule = f"I have {buffer} minutes to spare after the promised handoff. Yesterday they were {delay} minutes late."
    if lend:
        reason = (f"{schedule} Riding saves them {borrower_minutes_saved} minutes. "
                  "That favor is worth the cost to me.")
    elif commute_cost >= grievance and commute_cost > 0:
        fallback = (f"Walking would add {own_minutes_saved} minutes to my trip."
                    if walk_cost <= wait_cost else f"I give another {delay}-minute delay a {risk:.0%} chance.")
        reason = f"{schedule} {fallback} Keeping the bicycle protects my trip."
    elif grievance > 0:
        reason = (f"I missed {missed} minutes of work. I still hold them responsible enough "
                  "that helping with this trip doesn't outweigh what happened.")
    else:
        reason = "Lending would save them no travel time. I'll keep the bicycle."
    return {"lend": lend, "reason": reason, "terms": terms, "margin": margin, "delay_risk": risk,
            "wait_cost": wait_cost, "walk_cost": walk_cost,
            "buffer_minutes": buffer, "own_minutes_saved": own_minutes_saved,
            "borrower_minutes_saved": borrower_minutes_saved}


def run_bicycle_branch(day, lender, borrower, appointment, bicycle, *, can_see_bridge, hidden_cause="blocked_bridge"):
    """Resolve the same custody and clock events with one lender's observation channel."""
    if hidden_cause not in ("blocked_bridge", "missed_turn"):
        raise ValueError("Unknown cause of the late bicycle return")
    if lender["id"] == borrower["id"]:
        raise ValueError("A bicycle loan needs two different villagers")
    a = appointment
    if not a["loan_at"] < a["due_at"] < a["returned_at"] or a["next_request_at"] >= a["next_due_at"]:
        raise ValueError("The loan and request need a return time after the handoff")
    if a["due_at"] + a["ride_to_work"] > a["work_start"]:
        raise ValueError("An on-time return must allow the lender to reach work")
    start_work = a["returned_at"] + a["ride_to_work"]
    missed = start_work - a["work_start"]
    if missed <= 0:
        raise ValueError("This late return must cost the lender some work time")
    delay = a["returned_at"] - a["due_at"]
    owner, neighbor = lender["name"], borrower["name"]
    sight = None
    if can_see_bridge:
        sight = "blocked" if hidden_cause == "blocked_bridge" else "clear"
    observation = ReturnObservation(RETURN_CLAIM, sight)
    assessment = assess_return(lender["trust"], lender["profile"]["forgiveness"], observation)
    decision = decide_loan(lender["profile"], assessment, delay=delay, missed=missed,
                           next_due_at=a["next_due_at"], next_depart_at=a["next_depart_at"],
                           own_minutes_saved=a["own_minutes_saved"], borrower_minutes_saved=a["borrower_minutes_saved"])
    if sight is None:
        evidence = f"{owner} waits at the return point with no view of the crossing."
    elif sight == "blocked":
        evidence = f"From the return point, {owner} sees a barrier across the bridge."
    else:
        evidence = f"From the return point, {owner} sees a clear crossing."

    def event(stage, title, text, on_day, minute, holder, **details):
        return {"stage": stage, "title": title, "text": text, "day": on_day, "minute": minute,
                "holder": holder, "object_id": bicycle["id"], **details}

    events = [
        event("loan", "The first loan", f"{owner} hands the bicycle to {neighbor} in the square. "
              f"They agree to meet back here at {clock(a['due_at'])}.",
              day, a["loan_at"], borrower["id"]),
        event("due", "The promised time", f"The bicycle is due. {evidence}",
              day, a["due_at"], borrower["id"]),
        event("return", "The late return", f"{neighbor} hands the bicycle back {delay} minutes late. "
              f"“{RETURN_CLAIM}”", day, a["returned_at"], lender["id"], assessment=assessment),
        event("work", "Time missed at work", f"{owner} arrives at the {a['workplace']} for the shift that "
              f"started at {clock(a['work_start'])}, missing {missed} minutes of work.",
              day, start_work, lender["id"], missed_minutes=missed),
        event("request", "Another request", f"{neighbor} asks to borrow the bicycle again and promises to return "
              f"it by {clock(a['next_due_at'])}. Riding saves {neighbor} {a['borrower_minutes_saved']} minutes. "
              f"{owner} needs to leave by {clock(a['next_depart_at'])} to cycle to work.",
              day + 1, a["next_request_at"], lender["id"]),
        event("decision", "The lender answers",
              f"{owner} hands the bicycle to {neighbor} again." if decision["lend"] else f"{owner} keeps the bicycle.",
              day + 1, a["next_request_at"], borrower["id"] if decision["lend"] else lender["id"], decision=decision),
    ]
    return {"events": events, "assessment": assessment, "decision": decision}


def run_bicycle_experiment(seed, day, lender, borrower, appointment, bicycle):
    """One fixed late return; two ways for the lender to receive evidence."""
    branches = {key: run_bicycle_branch(day, lender, borrower, appointment, bicycle, can_see_bridge=see)
                for key, see in (("witnessed", True), ("reported", False))}
    return {"seed": str(seed), "day": day, "lender": {"id": lender["id"], "name": lender["name"]},
            "borrower": {"id": borrower["id"], "name": borrower["name"]}, "appointment": dict(appointment),
            "bicycle": dict(bicycle), "branches": branches}
