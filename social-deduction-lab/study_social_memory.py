"""Test whether a breakfast choice depends on a remembered exchange from the hall."""

from collections import Counter
from copy import copy
import json

from object_calibration import save_calibration
from study_objects import RESULTS, cases
from village import DAY, _Village
from village_cast import generate_cast


def action(choice):
    return choice["choice"], choice["recipient"]


class BreakfastProbe(_Village):
    def roll_choice(self, person, table, day):
        chosen, alternatives = super().roll_choice(person, table, day)
        self.counts["breakfast_decisions"] += 1
        memory = chosen.get("witnessed")
        if not memory or not memory.get("uid"):
            return chosen, alternatives

        self.counts["decisions_citing_hall_memory"] += 1
        focal = copy(person)
        focal.memory = [event for event in person.memory if event is not memory]
        alternative, _ = super().roll_choice(focal, table, day)
        if action(chosen) != action(alternative):
            self.counts["different_choice_without_that_memory"] += 1
            # The evening replay has a private view for resident 2.
            if not self.example and person.id == 2:
                original_peer = self.people[chosen["recipient"]].name
                other = alternative["recipient"]
                self.example = {"day": day, "villager": person.name, "remembered": chosen["reason"],
                                "original": f"share with {original_peer}",
                                "without_this_memory": "keep" if other is None else f"share with {self.people[other].name}"}

        # Replace *only other people's private recall* in an independent evaluation.
        # The actual table and every visible past action stay fixed.
        neighbors = []
        for peer in table:
            if peer.id != person.id:
                peer = copy(peer)
                peer.memory = []
            neighbors.append(peer)
        private_control, _ = super().roll_choice(person, neighbors, day)
        if action(chosen) != action(private_control):
            self.counts["different_choice_without_others_private_memories"] += 1
        return chosen, alternatives


def study(count=24, days=6):
    weights = json.loads((RESULTS / "fear-policies.json").read_bytes())["weights"]
    counts = Counter(breakfast_decisions=0, decisions_citing_hall_memory=0,
                     different_choice_without_that_memory=0, different_choice_without_others_private_memories=0)
    examples = []
    for seed, prize, invite in cases("social-memory-v1", count):
        world = BreakfastProbe(seed, days, prize, invite, weights, False, True, True, True, "interactive",
                               object_influence=1., roster=generate_cast(seed))
        world.counts, world.example = counts, None
        world.advance_until(days * DAY - 1)
        if world.example and len(examples) < 3:
            examples.append({"seed": str(seed), "prize": prize, "invite": invite, **world.example})
    return {"generated_villages": count, "days": days, "counts": dict(counts), "examples": examples}


if __name__ == "__main__":
    report = study()
    save_calibration(RESULTS / "social-memory.json", report)
    print(json.dumps(report, indent=2))
