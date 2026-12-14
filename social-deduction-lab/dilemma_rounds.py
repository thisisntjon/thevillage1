"""Four villagers try every private pairing from the same afternoon."""

from itertools import combinations
from random import Random

from dilemma_arrangements import ACTIVE_TRAITS
from mill_replay import MILL_CALL
from mill_shift import MAX_ROUNDS, ROUND_MINUTES, play_mill_contract
from villager_humor import humor_style


def run_arrangement(seed, day, workers, profiles, *, policies=None, training=False, episode_seed=0):
    """Play six independent four-round dilemmas with one set of slider edits."""
    residents = {worker["id"]: worker for worker in workers}
    if len(workers) != 8 or set(residents) != set(range(8)):
        raise ValueError("The snapshot needs the eight village residents")
    players = range(4)
    if policies and any(i not in players or p.identity != i for i, p in policies.items()):
        raise ValueError("Policies must belong to their respective workers")
    if not isinstance(profiles, dict) or set(profiles) != set(players):
        raise ValueError("Supply slider settings for all four participants")

    for identity in players:
        edited = profiles[identity]
        if not isinstance(edited, dict) or set(edited) != set(ACTIVE_TRAITS):
            raise ValueError("Each participant needs attention, tact, forgiveness and humor")
        if any(type(value) is not int or not 0 <= value <= 100 for value in edited.values()):
            raise ValueError("Slider values must be whole numbers from 0 to 100")
        person = residents[identity]
        residents[identity] = {**person, "profile": {**person["profile"], **edited}}

    names = {identity: resident["name"] for identity, resident in residents.items()}
    styles = {identity: humor_style(identity, names) for identity in players}
    # Use a single meeting time for every pairing, including a slower traveler.
    travel_window = max(60, max(residents[i]["travel_minutes"] for i in players))
    first_minute = MILL_CALL + travel_window
    pairs = []
    for left, right in combinations(players, 2):
        pair = [left, right]
        # The opportunity to make a joke belongs to this pair, round and worker.
        # Rerunning a preset or moving a slider never redraws that opportunity.
        key = f"dilemma/{seed}/{day}/{left}/{right}"
        episodes = {}
        for actor in pair:
            if policies and actor in policies:
                rng = Random(f"{key}/explore/{episode_seed}/{actor}") if training else None
                episodes[actor] = policies[actor].episode(rng)
        contract = play_mill_contract(pair, residents, styles, first_minute, travel_window, 1, key,
                                      policy_episodes=episodes)
        pairs.append({"workers": pair, **contract})
    return {"seed": str(seed), "day": day, "first_minute": first_minute,
            "round_minutes": ROUND_MINUTES, "round_count": MAX_ROUNDS, "pairs": pairs}
