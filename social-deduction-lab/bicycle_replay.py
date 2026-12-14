"""Stage a matched bicycle loan using one morning's villagers, assets and shift times."""

from random import Random

from bicycle_loan import run_bicycle_experiment
from evening_replay import checkpoint
from village import PLACES, _distance, trip_duration


BEFORE_ERRANDS = 5 * 60


def square_commute(workplace, weather):
    """Scheduled walking and riding times from the handoff in the square."""
    distance = _distance(PLACES["square"], PLACES[workplace])
    pace = 1 + .13 * weather
    return trip_duration(distance, pace, False), trip_duration(distance, pace, True)


def bicycle_case(seed, day, profiles, *, prize=40, invite=1140, object_influence=None, roster=None):
    village = checkpoint(seed, day, profiles, prize, invite, object_influence, roster=roster,
                         minute_of_day=BEFORE_ERRANDS)
    pairing = Random(f"night-ledger:bicycle:pair:v1:{seed}:{day}")
    owners = [p for p in village.people if p.bicycle_id]
    lender = pairing.choice(owners or village.people)
    others = [p for p in village.people if p.id != lender.id]
    borrower = pairing.choice([p for p in others if p.bicycle_id is None] or others)
    if lender.bicycle_id is not None:
        item = village.object_world.objects[lender.bicycle_id]
        bicycle = {"id": lender.bicycle_id, "source": f"{lender.name} bought this bicycle on day {item['day']}."}
    else:
        bicycle = {"id": f"workshop-cycle-{day}-{lender.id}",
                   "source": f"The workshop assigned its spare bicycle to {lender.name} for both days of this experiment."}

    # The incident is fixed before either version of the lender gets any evidence.
    # Real work calls set the bells; this experiment books morning errands around them.
    today, tomorrow = village.calendar[day - 1:day + 1]
    timing = Random(f"night-ledger:bicycle:errand:v1:{seed}:{day}")
    work_start = today["jobs"][lender.id][0]
    _, ride_today = square_commute(lender.employer, today["weather"])
    _, errand_ride_today = square_commute(borrower.employer, today["weather"])
    margin = timing.randint(3, 10)
    due_at = work_start - ride_today - margin
    delay = timing.randint(16, 36)
    walk_next, ride_next = square_commute(lender.employer, tomorrow["weather"])
    errand_walk, errand_ride = square_commute(borrower.employer, tomorrow["weather"])
    next_depart = tomorrow["jobs"][lender.id][0] - ride_next
    next_due = tomorrow["jobs"][borrower.id][0] - timing.randint(8, 28)
    next_request = min(next_due - 2 * errand_ride - 6, next_depart - 8)
    appointment = {
        "workplace": lender.employer, "loan_at": due_at - 2 * errand_ride_today - 6,
        "due_at": due_at, "returned_at": due_at + delay, "ride_to_work": ride_today,
        "work_start": work_start, "next_request_at": next_request,
        "next_due_at": next_due, "next_depart_at": next_depart,
        "own_minutes_saved": walk_next - ride_next,
        "borrower_minutes_saved": 2 * (errand_walk - errand_ride),
    }
    return {"seed": seed, "day": day,
            "lender": {"id": lender.id, "name": lender.name, "profile": village.effective_profile(lender),
                       "trust": lender.practical_trust[borrower.id]},
            "borrower": {"id": borrower.id, "name": borrower.name},
            "appointment": appointment, "bicycle": bicycle}


def replay_bicycle(seed, day, profiles, **village):
    return run_bicycle_experiment(**bicycle_case(seed, day, profiles, **village))
