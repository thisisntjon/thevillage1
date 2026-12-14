"""Start both mill rosters from the same afternoon in the ordinary village."""

from evening_replay import checkpoint
from mill_shift import run_mill_experiment


MILL_CALL = 16 * 60


def mill_workers(seed, day, profiles, *, prize=40, invite=1140, object_influence=None, roster=None):
    village = checkpoint(seed, day, profiles, prize, invite, object_influence, roster=roster,
                         minute_of_day=MILL_CALL)
    workers = []
    for p in village.people:
        hunger, energy = p.needs(village.now)
        workers.append({
            "id": p.id, "name": p.name, "profile": village.effective_profile(p),
            "coins": p.coins, "goal": p.goal, "price": p.price, "bought": p.bought,
            "hunger": hunger, "energy": energy, "practical_trust": dict(p.practical_trust),
            "travel_minutes": village.travel_minutes(p, "mill", day),
        })
    return workers


def replay_mill(seed, day, profiles, **village):
    workers = mill_workers(seed, day, profiles, **village)
    return run_mill_experiment(seed, day, workers, start_minute=MILL_CALL)
