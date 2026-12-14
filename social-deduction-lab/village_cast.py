"""Build the eight permanent residents before the village clock starts."""

from random import Random

from personality import LEGACY_TRAITS, generated_humor, validate_profile


# The original cast is kept for recorded studies and the seed-27 demonstration.
PEOPLE = (
    ("Mira", "bakery", "a new oven", 28), ("Rowan", "farm", "a seed chest", 25),
    ("Inez", "mill", "a sturdy bicycle", 31), ("Theo", "workshop", "a tool chest", 29),
    ("Sana", "bakery", "a recipe book", 22), ("Hugo", "farm", "a warm coat", 24),
    ("Jun", "mill", "a writing desk", 27), ("Esme", "workshop", "a set of paints", 23),
)

_NAMES = (
    "Ada", "Alden", "Alma", "Ansel", "Arlo", "Asha", "Bea", "Bryn", "Cato", "Celia", "Cleo",
    "Dara", "Della", "Eden", "Ellis", "Elva", "Emil", "Enid", "Fenn", "Flora", "Galen", "Greta",
    "Hale", "Hana", "Ida", "Iris", "Ivan", "Jory", "Jules", "Kellan", "Kira", "Lena", "Leon",
    "Liv", "Luca", "Mabel", "Mae", "Mina", "Nell", "Nico", "Nora", "Oren", "Orla", "Otis",
    "Pax", "Pia", "Remy", "Rhea", "Rin", "Rory", "Silas", "Tess", "Uma", "Vera", "Wren", "Yara",
)

# A former occupation supplies a present workplace, a pair of practiced traits,
# and two plausible purchases. Independent draws leave room for exceptions.
_HISTORIES = (
    ("bakery", "Kept the ovens going on the night shift.", ("composure", "attention"),
     (("a new oven", 28), ("a warm coat", 24))),
    ("bakery", "Sold hand pies from a cart at the ferry.", ("assertiveness", "improvisation"),
     (("a sturdy bicycle", 31), ("a recipe book", 22))),
    ("bakery", "Copied family recipes into the bakery's ledger.", ("attention", "tact"),
     (("a writing desk", 27), ("a recipe book", 22))),
    ("bakery", "Prepared wedding breakfasts with a traveling cook.", ("improvisation", "tact"),
     (("a copper pan", 26), ("a set of paints", 23))),
    ("farm", "Tended lambs through the winter storms.", ("composure", "forgiveness"),
     (("a warm coat", 24), ("a pair of field boots", 21))),
    ("farm", "Sorted seeds for the spring exchange.", ("attention", "tact"),
     (("a seed chest", 25), ("a field journal", 19))),
    ("farm", "Organized the pickers at harvest time.", ("assertiveness", "composure"),
     (("a sturdy bicycle", 31), ("a harvest cart", 32))),
    ("farm", "Bartered orchard fruit at the county fair.", ("improvisation", "assertiveness"),
     (("a set of weighing scales", 26), ("a seed chest", 25))),
    ("mill", "Recorded the grain deliveries at the river gate.", ("attention", "composure"),
     (("a writing desk", 27), ("a pair of field boots", 21))),
    ("mill", "Carried messages between the mill and the docks.", ("improvisation", "tact"),
     (("a sturdy bicycle", 31), ("a warm coat", 24))),
    ("mill", "Mended flour sacks for neighbors after a flood.", ("forgiveness", "attention"),
     (("a sewing kit", 20), ("a tool chest", 29))),
    ("mill", "Settled disputes over turns at the millstone.", ("tact", "composure"),
     (("a field journal", 19), ("a set of paints", 23))),
    ("workshop", "Repaired fiddles for the village dances.", ("attention", "improvisation"),
     (("a fiddle", 30), ("a tool chest", 29))),
    ("workshop", "Painted signs for the market stalls.", ("improvisation", "tact"),
     (("a set of paints", 23), ("a sturdy bicycle", 31))),
    ("workshop", "Trained new hands to mend wagon wheels.", ("forgiveness", "assertiveness"),
     (("a tool chest", 29), ("a harvest cart", 32))),
    ("workshop", "Restored worn clocks from the hill farms.", ("attention", "composure"),
     (("a set of fine files", 26), ("a writing desk", 27))),
)
_WORKPLACES = {row[0] for row in _HISTORIES}
_FIELDS = {"id", "name", "employer", "goal", "price", "background", "personality"}


def generate_cast(seed):
    """Generate a reproducible cast without consuming any clock, policy or deal randomness."""
    rng = Random(f"night-ledger:villagers:v1:{seed}")
    names = rng.sample(_NAMES, 8)
    histories = rng.sample(_HISTORIES, 8)
    roster = []
    for seat, (name, history) in enumerate(zip(names, histories, strict=True)):
        employer, background, practiced, goals = history
        goal, price = rng.choice(goals)
        profile = {trait: rng.randint(10, 85) + (12 if trait in practiced else 0) for trait in LEGACY_TRAITS}
        profile["humor"] = generated_humor(seat, name)
        roster.append({"id": seat, "name": name, "employer": employer, "goal": goal, "price": price,
                       "background": background, "personality": profile})
    return roster


def validate_cast(roster):
    """Validate stored identities and return owned copies in seat order."""
    if not isinstance(roster, (list, tuple)) or len(roster) != 8:
        raise ValueError("A village needs eight residents")
    seats = {}
    names = set()
    for row in roster:
        if not isinstance(row, dict) or set(row) != _FIELDS:
            raise ValueError("Each resident needs an ID, name, employer, goal, price, background and personality")
        seat = row["id"]
        if type(seat) is not int or not 0 <= seat < 8 or seat in seats:
            raise ValueError("Villager IDs must be distinct seats from 0 to 7")
        for field in ("name", "goal", "background", "employer"):
            value = row[field]
            if not isinstance(value, str) or not value.strip() or not value.isprintable():
                raise ValueError(f"Villager {field} must be non-empty printable text")
        name = row["name"].strip()
        if name.casefold() in names:
            raise ValueError("Every villager needs a distinct name")
        names.add(name.casefold())
        if row["employer"] not in _WORKPLACES:
            raise ValueError("Unknown village workplace")
        if type(row["price"]) is not int or row["price"] <= 0:
            raise ValueError("A personal purchase must cost a positive whole number of coins")
        profile = validate_profile(row["personality"], fallback_humor=generated_humor(seat, name))
        seats[seat] = {**row, "name": name, "personality": profile}
    return [seats[seat] for seat in range(8)]
