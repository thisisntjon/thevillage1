"""One hundred prespecified slider arrangements for the four-resident mill study."""

from itertools import combinations, permutations, product


NAMES = ("Mira", "Rowan", "Inez", "Theo")
ACTIVE_TRAITS = ("attention", "tact", "forgiveness", "humor")
_SEATS = range(len(NAMES))
_MID = {"attention": 50, "tact": 50, "forgiveness": 50, "humor": 62}
_ADJECTIVES = ("attentive", "tactful", "forgiving", "quick to joke")


def arrangements(base_profiles):
    """Use the classic cast's four starting profiles for the baseline and individual edits."""
    rows = []

    def add(family, name, profiles):
        rows.append({"id": len(rows) + 1, "family": family, "name": name,
                     "profiles": {i: profiles[i].copy() for i in _SEATS}})

    original = {i: {trait: base_profiles[i][trait] for trait in ACTIVE_TRAITS} for i in _SEATS}
    add("Reference", "Original personalities", original)
    add("Reference", "Everyone at midpoint, humor at 62", dict.fromkeys(_SEATS, _MID))

    # Compare each of these with the original, or compare the low and high pair directly.
    for seat in _SEATS:
        for trait in ACTIVE_TRAITS:
            for value in ((56, 68) if trait == "humor" else (0, 100)):
                change = {**original, seat: {**original[seat], trait: value}}
                add("One slider", f"{NAMES[seat]}’s {trait} at {value}", change)

    # Every combination of two levels for each trait, shared by the entire group.
    for levels in product((5, 95), (5, 95), (5, 95), (56, 68)):
        profile = dict(zip(ACTIVE_TRAITS, levels, strict=True))
        high = [trait for trait, value in profile.items() if value in (95, 68)]
        name = "All four at the lower levels"
        if high:
            name = "All four higher in " + ", ".join(high)
        add("Shared sliders", name, dict.fromkeys(_SEATS, profile))

    # Each of the six pairs takes the higher tact setting in every split.
    splits = (
        ("higher tact", {"tact": 85}, {"tact": 15}),
        ("higher tact and forgiveness", {"tact": 85, "forgiveness": 85},
         {"tact": 15, "forgiveness": 15}),
        ("higher tact, lower attention", {"tact": 85, "attention": 15},
         {"tact": 15, "attention": 85}),
    )
    for description, pair_changes, others_changes in splits:
        for first, second in combinations(_SEATS, 2):
            profiles = {i: _MID | (pair_changes if i in (first, second) else others_changes)
                        for i in _SEATS}
            add("Two and two", f"{NAMES[first]} and {NAMES[second]} with {description}", profiles)

    # Assign each high trait to one person, then rotate without changing the four profiles.
    low = {"attention": 20, "tact": 20, "forgiveness": 20, "humor": 56}
    for assignment in permutations(range(len(ACTIVE_TRAITS))):
        profiles = {}
        titles = []
        for i, slot in enumerate(assignment):
            trait = ACTIVE_TRAITS[slot]
            profiles[i] = low | {trait: 68 if trait == "humor" else 90}
            titles.append(f"{NAMES[i]} {_ADJECTIVES[slot]}")
        add("Four specialties", " · ".join(titles), profiles)

    # One person's tact and forgiveness diverge together from those of the other three.
    for seat in _SEATS:
        for value, others in ((10, 90), (90, 10)):
            profiles = {i: _MID | dict.fromkeys(("tact", "forgiveness"), value if i == seat else others)
                        for i in _SEATS}
            level = "low" if value == 10 else "high"
            add("One outlier", f"Only {NAMES[seat]} {level} in tact and forgiveness", profiles)
    return rows
