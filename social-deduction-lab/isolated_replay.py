"""Replay Night Ledger with eight local Python workers and template-generated speech."""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
from queue import Empty, Queue
from random import Random, SystemRandom
import subprocess
import sys
from threading import Thread


SCRIPT = Path(__file__).resolve()
WORKER_TIMEOUT = 10.0
FACTIONS = ("town", "mafia")
DEAL_FIELDS = {"seat", "role", "faction", "team", "contract"}


class WorkerError(RuntimeError):
    """A seat worker could not complete its request."""


def write_message(stream, message):
    stream.write(json.dumps(message, separators=(",", ":"), allow_nan=False) + "\n")
    stream.flush()


def restore_observation(observation):
    # JSON converts tuple values to lists and integer ballot keys to strings.
    for field in ("team", "alive", "legal"):
        observation[field] = tuple(observation[field])
    observation["checks"] = tuple(tuple(check) for check in observation["checks"])
    history = tuple(observation["history"])
    for event in history:
        if event["type"] == "votes":
            event["votes"] = {int(seat): target for seat, target in event["votes"].items()}
    observation["history"] = history
    if "contract" in observation:
        observation["contract"]["rules"] = tuple(observation["contract"]["rules"])
    return observation


def worker_main():
    from policy import decide

    try:
        setup = json.loads(sys.stdin.readline())
        if set(setup) != {"op", "id", "weights"} or setup["op"] != "init":
            raise ValueError("Expected the local seat setup")
        weights = {faction: tuple(values) for faction, values in setup["weights"].items()}
        write_message(sys.stdout, {"op": "ready", "pid": os.getpid()})
        rng = Random(0)
        deal = None
        settled = False
        for line in sys.stdin:
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError("Expected a worker request object")
            operation = request.get("op")
            if operation == "deal":
                if deal is not None or set(request) != {"op", "view"} or set(request["view"]) != DEAL_FIELDS:
                    raise ValueError("Expected one private deal view")
                deal = request["view"]
                write_message(sys.stdout, {"op": "dealt"})
                continue
            if deal is None or settled:
                raise ValueError("Decisions and terminal rewards require an active dealt seat")
            if operation == "result":
                reward = request.get("reward")
                if set(request) != {"op", "reward"} or type(reward) not in (float, int) or reward not in (0.0, 0.5, 1.0):
                    raise ValueError("Expected a single personal terminal reward")
                settled = True
                write_message(sys.stdout, {"op": "settled"})
                continue
            if set(request) != {"op", "observation", "rng_state"} or operation != "decide":
                raise ValueError("Expected one local decision request")
            version, bits, cached = request["rng_state"]
            rng.setstate((version, tuple(bits), cached))
            observation = restore_observation(request["observation"])
            if observation["seat"] != deal["seat"] or observation["faction"] != deal["faction"]:
                raise ValueError("This decision belongs to another seat")
            action = decide(observation, rng, weights[observation["faction"]])
            write_message(sys.stdout, {"op": "decision", "action": action})
    except (OSError, ValueError, KeyError, TypeError) as error:
        try:
            write_message(sys.stdout, {"op": "error", "message": str(error)})
        except OSError:
            pass
        return 1
    return 0


class SeatProcess:
    """One trusted policy process with a sequential, line-delimited JSON protocol."""

    def __init__(self, identity, weights):
        self.identity = identity
        self.requests = 0
        self.deal_delivered = False
        self.result_delivered = False
        self.process = subprocess.Popen(
            [sys.executable, "-B", "-u", str(SCRIPT), "--worker"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self._responses = Queue()
        self._reader = Thread(target=self._read_responses, daemon=True)
        self._reader.start()
        try:
            response = self._exchange({"op": "init", "id": identity, "weights": weights}, "ready")
            if response.get("pid") != self.process.pid:
                raise WorkerError(f"Agent {self.identity} returned an unexpected process ID")
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _read_responses(self):
        try:
            for line in self.process.stdout:
                self._responses.put(line)
        except (OSError, ValueError):
            pass
        finally:
            self._responses.put(None)

    def _exchange(self, request, expected):
        try:
            write_message(self.process.stdin, request)
            line = self._responses.get(timeout=WORKER_TIMEOUT)
        except Empty as error:
            raise WorkerError(f"Agent {self.identity} did not respond in {WORKER_TIMEOUT:g} seconds") from error
        except (OSError, ValueError) as error:
            raise WorkerError(f"Agent {self.identity} could not receive a request: {error}") from error
        if line is None:
            raise WorkerError(f"Agent {self.identity} exited during a request")
        try:
            response = json.loads(line)
        except ValueError as error:
            raise WorkerError(f"Agent {self.identity} returned invalid JSON") from error
        if not isinstance(response, dict) or response.get("op") != expected:
            message = response.get("message", "unexpected reply") if isinstance(response, dict) else "unexpected reply"
            raise WorkerError(f"Agent {self.identity} failed: {message}")
        return response

    def __call__(self, observation, rng):
        response = self._exchange({"op": "decide", "observation": observation, "rng_state": rng.getstate()}, "decision")
        if "action" not in response:
            raise WorkerError(f"Agent {self.identity} returned a decision without an action")
        self.requests += 1
        return response["action"]

    def on_deal(self, view):
        self._exchange({"op": "deal", "view": view}, "dealt")
        self.deal_delivered = True

    def on_result(self, reward):
        self._exchange({"op": "result", "reward": reward}, "settled")
        self.result_delivered = True

    def close(self):
        try:
            self.process.stdin.close()
        except OSError:
            pass
        try:
            self.process.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self._reader.join(timeout=1.0)
        self.process.stdout.close()


def load_agents(path):
    from game import SEATS
    from policy import baseline

    document = json.loads(path.read_text(encoding="utf-8"))
    raw = document.get("agents") if isinstance(document, dict) else None
    if not isinstance(raw, list) or len(raw) != len(SEATS):
        raise ValueError(f"The checkpoint needs {len(SEATS)} individual agents")
    expected = {faction: len(baseline(faction)) for faction in FACTIONS}
    agents = []
    seen = set()
    for entry in raw:
        identity = entry.get("id") if isinstance(entry, dict) else None
        if type(identity) is not int or identity not in SEATS or identity in seen:
            raise ValueError("Every agent needs a distinct integer ID from 0 through 7")
        weights = entry.get("weights")
        if not isinstance(weights, dict):
            raise ValueError(f"Agent {identity} needs local town and mafia weights")
        clean = {}
        for faction, length in expected.items():
            values = weights.get(faction)
            if not isinstance(values, list) or len(values) != length:
                raise ValueError(f"Agent {identity} needs {length} {faction} weights")
            if any(type(value) not in (int, float) for value in values):
                raise ValueError(f"Agent {identity} has nonnumeric {faction} weights")
            clean[faction] = tuple(float(value) for value in values)
            if not all(math.isfinite(value) for value in clean[faction]):
                raise ValueError(f"Agent {identity} has nonfinite {faction} weights")
        seen.add(identity)
        agents.append((identity, clean))
    return agents


def run_isolated(seated, seed, *, decision_seed):
    from game import play_individual

    with ExitStack() as stack:
        players = [stack.enter_context(SeatProcess(identity, weights)) for identity, weights in seated]
        result = play_individual(seed, tuple(players), decision_seed=decision_seed, trace=True)
        if not all(agent.deal_delivered and agent.result_delivered for agent in players):
            raise WorkerError("Every seat must acknowledge its private deal and terminal reward")
        receipt = [(agent.identity, agent.process.pid, agent.requests) for agent in players]
    return result, receipt


def render_receipt(receipt, seed, seating_seed, decision_seed, *, markdown=False, rewards=None):
    heading = "## " if markdown else ""
    bullet = "- " if markdown else "  "
    lines = ["", heading + "After-game process and replay details", "",
             "Each seat ran in a separate Python process with the current OS user's permissions.",
             "Every seat acknowledged its private deal and personal result.",
             f"Deal seed {seed} | Seating seed {seating_seed} | Decision seed {decision_seed}", ""]
    for seat, (identity, pid, requests) in enumerate(receipt, 1):
        line = f"{bullet}P{seat} | NPC {identity + 1} | PID {pid} | {requests} decisions"
        if rewards is not None:
            reward = rewards[seat - 1]
            line += f" | Earned {reward:g} {'point' if reward == 1 else 'points'}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def main():
    from replay import render_replay

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True, help="JSON checkpoint with eight agents")
    parser.add_argument("--seed", type=int, help="Deal seed. A fresh seed is generated by default")
    parser.add_argument("--seating-seed", type=int, help="Independent seating seed. Fresh by default")
    parser.add_argument("--decision-seed", type=int, help="Independent policy randomness seed. Fresh by default")
    parser.add_argument("--reveal", action="store_true", help="Show dealt roles and night actions after the outcome")
    parser.add_argument("--out", type=Path, help="Write UTF-8 text. A .md suffix selects Markdown")
    args = parser.parse_args()
    entropy = SystemRandom()
    seed, seating_seed, decision_seed = (entropy.getrandbits(64) if supplied is None else supplied
                                        for supplied in (args.seed, args.seating_seed, args.decision_seed))
    try:
        agents = load_agents(args.checkpoint)
        Random(seating_seed).shuffle(agents)
        result, receipt = run_isolated(agents, seed, decision_seed=decision_seed)
        markdown = args.out is not None and args.out.suffix.lower() == ".md"
        transcript = render_replay(result, "shown after outcome", reveal=args.reveal, markdown=markdown, trained=True)
        transcript += render_receipt(receipt, seed, seating_seed, decision_seed, markdown=markdown,
                                     rewards=result["rewards"] if args.reveal else None)
        if args.out is None:
            print(transcript, end="")
        else:
            args.out.write_text(transcript, encoding="utf-8")
    except (OSError, WorkerError, ValueError, OverflowError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        raise SystemExit(worker_main())
    main()
