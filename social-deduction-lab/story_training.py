"""Rehearse ensemble choices, then freeze four performers for a new premise."""

from collections import Counter
from hashlib import sha256
import json
from math import exp, isclose, isfinite, sqrt, tanh
from pathlib import Path
from random import Random
from statistics import fmean

from object_calibration import save_calibration
from story_engine import run_story
from story_premises import FUNERAL, HELD_OUT, PRACTICE


HERE = Path(__file__).with_name("results")
CHECKPOINT = HERE / "story-cast.json"
REPORT = HERE / "story-study.json"
DEFAULT_STAGE, MAX_STAGE = 240, 480
STAGES = (0, 24, 60, 120, DEFAULT_STAGE)
REPLAY_ABS_TOL = 1e-14
PRIMARY_SEED = 27
# First takes only. Both arms receive all 32 shocks; nobody chooses the best ending.
TEST_SEEDS = (PRIMARY_SEED, *range(811, 842))
CONTEXT = ("open_question", "evidence_public", "help_public", "asked_owner", "final_scene", "owner")
RUBRIC = {
    "answered_questions": 2, "callbacks": 2, "owner_voice": 1, "shared_contributors": 3,
}


def digest(data):
    body = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(body.encode("utf-8")).hexdigest()


def story_score(story):
    """Each of the four public, observable criteria contributes at most one point."""
    marks = story["metrics"]
    return sum(min(marks[k], cap) / cap for k, cap in RUBRIC.items())


class Performer:
    """The durable state of one performer across otherwise independent rehearsals."""

    def __init__(self, seat, record=None):
        self.seat = seat
        self.weights = {}
        self.rehearsals = self.choices = 0
        self.mean_score = 0.
        if record is not None:
            if record["seat"] != seat or any(not isfinite(w) for w in record["weights"].values()):
                raise ValueError("Invalid performer checkpoint")
            self.weights = dict(record["weights"])
            self.rehearsals, self.choices = record["rehearsals"], record["choices"]
            self.mean_score = record["mean_score"]

    def snapshot(self):
        return {"seat": self.seat, "weights": dict(self.weights), "rehearsals": self.rehearsals,
                "choices": self.choices, "mean_score": self.mean_score}


class Take:
    """The performer sees its own legal offers and what it can know in this scene."""

    def __init__(self, performer, exploration=None):
        self.performer = performer
        self.exploration = exploration
        self.gradient = Counter()
        self.decisions = 0

    def choose(self, seat, options, rng):
        if seat != self.performer.seat or not options:
            raise ValueError("A performer needs its own legal choices")
        # We learn theatrical moves across stories. No premise, fact text, peer
        # secrets, ending keys, or desired response is an input to the policy.
        active, scores, slopes = [], [], []
        for option in options:
            move = option["move"]
            keys = [move]
            keys.extend(f"{move}/{key}" for key in CONTEXT if option["context"].get(key))
            active.append(keys)
            learned = sum(self.performer.weights.get(key, 0.) for key in keys)
            # Limit the learned preference so a role's original motives still
            # matter. The deciding villager's final choice is outside this hook.
            saturation = tanh(learned / 2.5)
            scores.append(option["score"] + 2.5 * saturation)
            slopes.append(1 - saturation * saturation)
        if self.exploration is None:
            return max(range(len(scores)), key=scores.__getitem__)
        largest = max(scores)
        masses = [exp(score - largest) for score in scores]
        total = sum(masses)
        picked = self.exploration.choices(range(len(scores)), weights=masses, k=1)[0]
        for index, keys in enumerate(active):
            change = (int(index == picked) - masses[index] / total) * slopes[index]
            for key in keys:
                self.gradient[key] += change
        self.decisions += 1
        return picked

    def finish(self, reward):
        if self.exploration is None:
            return
        actor = self.performer
        # The critic gives everyone the same result after the scene sequence.
        # Credit follows only this performer's sampled choices in that sequence.
        if actor.rehearsals and self.decisions:
            scale = .45 / sqrt(1 + actor.rehearsals / 100) / sqrt(self.decisions)
            advantage = reward - actor.mean_score
            for key, delta in self.gradient.items():
                actor.weights[key] = actor.weights.get(key, 0.) + scale * advantage * delta
        actor.rehearsals += 1
        actor.choices += self.decisions
        actor.mean_score += (reward - actor.mean_score) / actor.rehearsals


def _actors(records=None):
    return {i: Performer(i, records[i] if records is not None else None) for i in range(4)}


def _snapshot(cast):
    return [cast[i].snapshot() for i in range(4)]


def _practice_once(cast, index):
    premise = PRACTICE[index % len(PRACTICE)]
    seed = Random(f"night-ledger/stories/v1/rehearsal/{index}").getrandbits(52)
    takes = {i: Take(actor, Random(f"night-ledger/stories/v1/explore/{index}/{i}")) for i, actor in cast.items()}
    story = run_story(premise, seed, policies=takes)
    value = story_score(story)
    for take in takes.values():
        take.finish(value)
    return story, value


def _frozen(premise, seed, cast):
    return run_story(premise, seed, policies={i: Take(actor) for i, actor in cast.items()})


def _summary(stories):
    moves = Counter(event["kind"] for story in stories for scene in story["scenes"]
                    for event in scene["events"] if event["actor"] is not None and event["kind"] != "resolve")
    return {"mean_score": fmean(story_score(s) for s in stories),
            "mean_metrics": {k: fmean(s["metrics"][k] for s in stories)
                             for k in (*RUBRIC, "continuity_errors")},
            "moves_per_take": {move: n / len(stories) for move, n in sorted(moves.items())},
            "endings": dict(Counter(s["ending"]["key"] for s in stories))}


def study():
    if HELD_OUT["id"] in {premise["id"] for premise in PRACTICE}:
        raise ValueError("A held-out story cannot enter rehearsal")
    cast = _actors()
    saved = {"0": _snapshot(cast)}
    for index in range(DEFAULT_STAGE):
        _practice_once(cast, index)
        if index + 1 in STAGES:
            saved[str(index + 1)] = _snapshot(cast)
    checkpoint = {"version": 1, "stages": saved, "training_ids": [p["id"] for p in PRACTICE]}
    # Record milestones against the same nine practice checks. They give the
    # performers no feedback and play no part in selecting the final checkpoint.
    practice_curve = []
    for stage in STAGES:
        actors = _actors(saved[str(stage)])
        checks = [_frozen(p, seed, actors) for p in PRACTICE for seed in (101, 102, 103)]
        practice_curve.append({"stage": stage, "takes": len(checks), "mean_score": _summary(checks)["mean_score"]})
    before, after, rows = [], [], []
    solo = {i: [] for i in cast}
    locked = digest(_snapshot(cast))
    for seed in TEST_SEEDS:
        original = run_story(HELD_OUT, seed)
        trained = _frozen(HELD_OUT, seed, cast)
        before.append(original)
        after.append(trained)
        # Isolate each learned policy against three original castmates. These
        # are four counterfactuals, not additive shares of the ensemble gain.
        for seat, actor in cast.items():
            solo[seat].append(story_score(_frozen(HELD_OUT, seed, {seat: actor})))
        rows.append({"seed": seed,
                     "untrained": {"score": story_score(original), "ending": original["ending"]["key"],
                                   "metrics": original["metrics"]},
                     "trained": {"score": story_score(trained), "ending": trained["ending"]["key"],
                                 "metrics": trained["metrics"]}})
    if digest(_snapshot(cast)) != locked:
        raise RuntimeError("Held-out evaluation modified a performer's policy")
    diffs = [round(s["trained"]["score"] - s["untrained"]["score"], 10) for s in rows]
    report = {"version": 1, "checkpoint_digest": digest(checkpoint), "training_ids": checkpoint["training_ids"],
              "heldout_id": HELD_OUT["id"], "primary_seed": PRIMARY_SEED, "stage": DEFAULT_STAGE,
              "stages": list(STAGES), "max_stage": MAX_STAGE, "rubric": dict(RUBRIC), "test_count": len(rows),
              "practice_curve": practice_curve,
              "untrained": _summary(before), "trained": _summary(after),
              "paired": {"higher": sum(d > 0 for d in diffs), "tied": diffs.count(0), "lower": sum(d < 0 for d in diffs)},
              "cast": [{"seat": a.seat, "rehearsals": a.rehearsals, "choices": a.choices,
                        "solo_mean_score": fmean(solo[a.seat])} for a in cast.values()],
              "cases": rows}
    return checkpoint, report


def _load_artifacts():
    report = json.loads(REPORT.read_bytes())
    checkpoint = json.loads(CHECKPOINT.read_bytes())
    if digest(checkpoint) != report["checkpoint_digest"]:
        raise ValueError("The story report and performer checkpoint belong to different practice runs")
    return report, checkpoint


def load_story_study():
    return _load_artifacts()[0]


def _restore_replayed_milestone(cast, records):
    # System exp/tanh implementations can differ in the last bits of a learned
    # weight. Check the replay before adopting the archived floats for the next take.
    for live, saved in zip(_snapshot(cast), records, strict=True):
        same_state = all(live[key] == saved[key] for key in ("seat", "rehearsals", "choices"))
        if not same_state or live["weights"].keys() != saved["weights"].keys():
            raise ValueError(f"Rehearsal state differs at archived seat {saved['seat']}")
        if not isclose(live["mean_score"], saved["mean_score"], rel_tol=0, abs_tol=REPLAY_ABS_TOL):
            raise ValueError(f"Rehearsal score differs at archived seat {saved['seat']}")
        for move, weight in live["weights"].items():
            if not isclose(weight, saved["weights"][move], rel_tol=0, abs_tol=REPLAY_ABS_TOL):
                raise ValueError(f"Rehearsal weight differs at archived seat {saved['seat']}, move {move}")
    return _actors(records)


def _cast_at(stage, stages=None):
    if type(stage) is not int or not 0 <= stage <= MAX_STAGE:
        raise ValueError(f"Choose a rehearsal count from 0 through {MAX_STAGE}")
    if stage == 0:
        return _actors()
    if stages is None:
        stages = _load_artifacts()[1]["stages"]
    start = max(int(n) for n in stages if int(n) <= stage)
    cast = _actors(stages[str(start)])
    for index in range(start, stage):
        _practice_once(cast, index)
    return cast


def story_replay(which="funeral", seed=PRIMARY_SEED, stage=0):
    if which not in ("funeral", "heldout"):
        raise ValueError("Choose the funeral or the held-out story")
    premise = FUNERAL if which == "funeral" else HELD_OUT
    cast = _cast_at(stage)
    return _frozen(premise, seed, cast) if stage else run_story(premise, seed)


def heldout_comparison(seed=PRIMARY_SEED, stage=DEFAULT_STAGE):
    if type(stage) is not int or not 0 <= stage <= MAX_STAGE:
        raise ValueError(f"Choose a rehearsal count from 0 through {MAX_STAGE}")
    return {"seed": seed, "stage": stage, "untrained": story_replay("heldout", seed, 0),
            "trained": story_replay("heldout", seed, stage)}


def rehearse(start=0, count=12):
    if type(start) is not int or type(count) is not int or not 1 <= count <= 24 or not 0 <= start <= MAX_STAGE-count:
        raise ValueError(f"Rehearse 1–24 episodes, up to {MAX_STAGE} in total")
    stages = _load_artifacts()[1]["stages"]
    cast = _cast_at(start, stages)
    scores = []
    for index in range(start, start + count):
        story, value = _practice_once(cast, index)
        scores.append(value)
        milestone = stages.get(str(index + 1))
        if milestone is not None:
            cast = _restore_replayed_milestone(cast, milestone)
    return {"start": start, "stage": start + count, "story": story, "last_score": scores[-1],
            "mean_score": fmean(scores), "cast_digest": digest(_snapshot(cast))}


if __name__ == "__main__":
    checkpoint, report = study()
    save_calibration(CHECKPOINT, checkpoint)
    save_calibration(REPORT, report)
    print(json.dumps({k: report[k] for k in ("stage", "heldout_id", "test_count", "untrained", "trained", "paired")},
                     indent=2))
