"""Replay a seeded eight-player game with template-generated speech."""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path

from game import play
from policy import baseline, decide


FACTIONS = ("town", "mafia")


def checkpoint_weights(path):
    defaults = {faction: baseline(faction) for faction in FACTIONS}
    if path is None:
        return defaults
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or not isinstance(document.get("weights"), dict):
        raise ValueError("Checkpoint must contain a weights object with town and mafia arrays")
    weights = {}
    for faction, original in defaults.items():
        values = document["weights"].get(faction)
        if not isinstance(values, list) or len(values) != len(original):
            raise ValueError(f"Checkpoint needs {len(original)} {faction} weights")
        if any(type(value) not in (int, float) for value in values):
            raise ValueError(f"All {faction} weights must be numbers")
        weights[faction] = tuple(float(value) for value in values)
        if not all(math.isfinite(value) for value in weights[faction]):
            raise ValueError(f"All {faction} weights must be finite")
    return weights


def player(seat):
    return f"P{int(seat) + 1}"


def role_name(role):
    return role.replace("_", " ").title()


def speech(event):
    claim = event.get("claim")
    suspect = event.get("suspect")
    result = event.get("result")
    parts = []
    if claim:
        parts.append(f"Claims {role_name(claim)}.")
    if suspect is not None:
        if result == "mafia":
            parts.append(f"Reports {player(suspect)} as Mafia.")
        elif result == "clear":
            parts.append(f"Reports {player(suspect)} as clear.")
        else:
            parts.append(f"Accuses {player(suspect)}.")
    return f"{player(event['seat'])}: {' '.join(parts) or 'Passes.'}"


def tally(event):
    threshold = event["majority"]
    result = [f"Vote with {threshold} needed to eliminate"]
    groups = defaultdict(list)
    for voter, target in event["votes"].items():
        groups[target].append(int(voter))
    candidates = sorted((target for target in groups if target is not None), key=lambda target: (-len(groups[target]), target))
    for target in candidates:
        voters = groups[target]
        gap = threshold - len(voters)
        standing = "majority" if gap <= 0 else f"{gap} short"
        names = ", ".join(player(voter) for voter in sorted(voters))
        result.append(f"{player(target)} <- {names} ({len(voters)}, {standing})")
    if groups[None]:
        result.append("Abstained: " + ", ".join(player(voter) for voter in sorted(groups[None])))
    if not any(len(groups[target]) >= threshold for target in candidates):
        result.append("No elimination this vote.")
    return result


def render_night(action):
    details = []
    advice = action.get("advice") or {}
    kill = action.get("kill") or {}
    protect = action.get("protect") or {}
    investigate = action.get("investigate") or {}
    if advice.get("actor") is not None and advice.get("target") is not None:
        details.append(f"{player(advice['actor'])} recommends {player(advice['target'])} as the Mafia target.")
    if kill.get("actor") is not None and kill.get("target") is not None:
        line = f"{player(kill['actor'])} selects {player(kill['target'])} as the Mafia target."
        if kill.get("executor") is not None:
            line += f" {player(kill['executor'])} carries out the attempt."
        details.append(line)
    if protect.get("actor") is not None and protect.get("target") is not None:
        details.append(f"{player(protect['actor'])} protects {player(protect['target'])}.")
    if investigate.get("actor") is not None and investigate.get("target") is not None:
        result = investigate.get("result")
        line = f"{player(investigate['actor'])} investigates {player(investigate['target'])}"
        details.append(f"{line}: {result}." if result is not None else f"{line}.")
    return details or ["No private action was recorded."]


def render_replay(result, seed, *, reveal=False, markdown=False, trained=False):
    def heading(label, level):
        return f"{'#' * level} {label}" if markdown else label

    bullet = "- " if markdown else "  "
    source = "Checkpoint policies" if trained else "Baseline policies"
    lines = [heading("Night Ledger replay", 1), "", f"Seed {seed} | {source} | Template-generated speech."]
    day = None
    for event in result["history"]:
        if day != event["day"]:
            day = event["day"]
            lines.extend(("", heading(f"Day {day}", 2)))
            if markdown:
                lines.append("")
        kind = event["type"]
        if kind == "dawn":
            victim = event.get("victim")
            lines.append(bullet + ("Dawn. Nobody was eliminated overnight." if victim is None
                                   else f"Dawn. {player(victim)} was eliminated overnight."))
        elif kind == "death":
            seat, role = player(event["seat"]), role_name(event["role"])
            line = (f"{seat}'s revealed role was {role}." if event["cause"] == "night"
                    else f"{seat} was eliminated by vote. Revealed role was {role}.")
            lines.append(bullet + line)
        elif kind == "talk":
            lines.append(bullet + speech(event))
        elif kind == "votes":
            title, *rows = tally(event)
            lines.append(bullet + title)
            lines.extend(("  - " if markdown else "    ") + row for row in rows)

    winner = result["winner"]
    message = "Draw" if winner == "draw" else f"{role_name(winner)} wins"
    day_count = result["days"]
    elapsed = f"{day_count} {'day' if day_count == 1 else 'days'}"
    lines.extend(("", heading(f"{message} after {elapsed}", 2)))
    if reveal:
        lines.extend(("", heading("After-game reveal", 2), "", heading("Dealt roles", 3)))
        if markdown:
            lines.append("")
        for seat, role in enumerate(result["initial_roles"]):
            lines.append(bullet + f"{player(seat)}: {role_name(role)}")
        lines.extend(("", heading("Night audit", 3)))
        for action in result["night_actions"]:
            lines.extend(("", heading(f"Night before Day {action['day']}", 4)))
            if markdown:
                lines.append("")
            lines.extend(bullet + detail for detail in render_night(action))
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42, help="Game seed (default: 42)")
    parser.add_argument("--checkpoint", type=Path, help="JSON file with weights.town and weights.mafia arrays")
    parser.add_argument("--reveal", action="store_true", help="Show dealt roles and night actions after the outcome")
    parser.add_argument("--out", type=Path, help="Write the transcript as UTF-8. A .md suffix selects Markdown")
    args = parser.parse_args()
    try:
        weights = checkpoint_weights(args.checkpoint)
    except (OSError, ValueError, OverflowError) as error:
        parser.error(str(error))

    def policy(obs, rng):
        return decide(obs, rng, weights[obs["faction"]])

    result = play(args.seed, policy, trace=True)
    markdown = args.out is not None and args.out.suffix.lower() == ".md"
    transcript = render_replay(result, args.seed, reveal=args.reveal, markdown=markdown, trained=args.checkpoint is not None)
    if args.out is None:
        print(transcript, end="")
    else:
        try:
            args.out.write_text(transcript, encoding="utf-8")
        except OSError as error:
            parser.error(str(error))


if __name__ == "__main__":
    main()
