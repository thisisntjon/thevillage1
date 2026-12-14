"""Present a recorded meeting without running policies a second time."""

from __future__ import annotations

import json
from pathlib import Path


def resident(names, identity):
    if identity is None:
        return "Abstain"
    return str(names.get(identity, names.get(str(identity), f"#{identity}")))


def addressed(names, turn):
    return resident(names, turn["to"]) if turn.get("to") is not None else "the room"


def quote(turn):
    return str(turn.get("spoken_text", turn.get("text", "")))


def visible_changes(turn):
    return [row for row in turn.get("listeners", ()) if row.get("before") != row.get("after")]


def knowledge_lines(knowledge, names):
    if not isinstance(knowledge, dict):
        return [str(value) for value in knowledge] if isinstance(knowledge, list) else [str(knowledge)] if knowledge else []
    lines = []
    for key, value in knowledge.items():
        if value is None or value == [] or value == ():
            continue
        label = key.replace("_", " ").capitalize()
        if key in ("team", "partners", "known_mafia") and isinstance(value, (list, tuple)):
            detail = ", ".join(resident(names, member) for member in value)
        elif key == "checks" and isinstance(value, (list, tuple)):
            detail = ", ".join(f"{resident(names, entry[0])} {entry[1]}" if isinstance(entry, (list, tuple)) and len(entry) == 2
                               else str(entry) for entry in value)
        elif isinstance(value, (list, tuple)):
            detail = ", ".join(str(item) for item in value)
        else:
            detail = str(value)
        lines.append(f"{label} · {detail}")
    return lines


def export_clip(payload, path):
    """Write a self-contained, offline spectator player for one actual ballot."""
    path = Path(path)
    round_data = payload["round"]
    if not round_data.get("turns") or not round_data.get("ballots"):
        raise ValueError("An annotated replay requires a recorded discussion and ballot")
    template = Path(__file__).with_name("debate_clip.html").read_text(encoding="utf-8")
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    # Script data is raw text in HTML even with application/json as its type.
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    path.write_text(template.replace("__RECORDED_MEETING__", data), encoding="utf-8")
