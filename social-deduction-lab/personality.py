"""Stable resident traits, independent of the role dealt on any particular evening."""

from collections.abc import Mapping
from random import Random


LEGACY_TRAITS = ("attention", "improvisation", "assertiveness", "tact", "composure", "forgiveness")
TRAITS = (*LEGACY_TRAITS[:-1], "humor", "forgiveness")
LABELS = {trait: trait.capitalize() for trait in TRAITS}
SHARED_BELIEF = "I want this village to be a good place to live tomorrow."

# In PEOPLE order. These are authored starting temperaments, separate from learned policies.
_STARTING = (
    (82, 43, 61, 72, 60, 60, 42),  # Mira
    (48, 86, 73, 34, 69, 67, 31),  # Rowan
    (76, 64, 45, 61, 39, 63, 46),  # Inez
    (55, 49, 86, 25, 47, 61, 57),  # Theo
    (89, 38, 34, 90, 73, 58, 75),  # Sana
    (37, 71, 60, 49, 32, 68, 84),  # Hugo
    (69, 54, 27, 64, 84, 56, 38),  # Jun
    (59, 78, 54, 83, 56, 65, 64),  # Esme
)


def default_profiles():
    return {i: dict(zip(TRAITS, values)) for i, values in enumerate(_STARTING)}


def generated_humor(seat, name):
    # This stream is also available when loading a saved roster without its original seed.
    return Random(f"night-ledger:humor:v1:{seat}:{name}").randint(56, 68)


def validate_profile(profile, *, fallback_humor=62):
    if isinstance(profile, Mapping) and set(profile) == set(LEGACY_TRAITS):
        profile = {**profile, "humor": fallback_humor}
    if not isinstance(profile, Mapping) or set(profile) != set(TRAITS):
        raise ValueError(f"A profile must contain exactly {', '.join(TRAITS)}")
    for trait in TRAITS:
        if type(profile[trait]) is not int or not 0 <= profile[trait] <= 100:
            raise ValueError(f"{trait} must be a whole number from 0 to 100")
    return {trait: profile[trait] for trait in TRAITS}


def validate_profiles(profiles, *, roster=None):
    if not isinstance(profiles, Mapping):
        raise ValueError("Supply one personality for each of the eight villagers")
    result = {}
    for raw, profile in profiles.items():
        # JSON object keys are strings. Reject aliases such as "02" and repeated identities.
        if type(raw) not in (str, int) or str(raw) not in tuple(map(str, range(8))):
            raise ValueError(f"Unknown villager ID {raw!r}")
        identity = int(raw)
        if identity in result:
            raise ValueError(f"Repeated villager ID {identity}")
        fallback = (roster[identity]["personality"]["humor"] if roster is not None
                    else _STARTING[identity][TRAITS.index("humor")])
        result[identity] = validate_profile(profile, fallback_humor=fallback)
    if set(result) != set(range(8)):
        raise ValueError("Supply personalities for all eight villagers")
    return result


def mood(profile, hunger, energy, pressure=0.0):
    """Temporary strain, from the resident's bodily state and experienced pressure."""
    hunger = min(100, max(0, hunger))
    energy = min(100, max(0, energy))
    pressure = min(1, max(0, pressure))
    patience = profile["composure"] / 100
    discomfort = .78 * max(0, hunger - 12) / 88 + .37 * max(0, 70 - energy) / 70
    strain = round(min(1, (discomfort + .30 * pressure) * (1 - .48 * patience)), 4)
    name = "irritable" if strain >= .52 else "on edge" if strain >= .28 else "settled"
    return {"name": name, "strain": strain}
