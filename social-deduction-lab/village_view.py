"""Watch an autonomous Night Ledger village session in a local Pygame window."""

from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import gzip
import json
import math
import os
from pathlib import Path
from random import Random, SystemRandom
import re

from debate_view import addressed, knowledge_lines, quote, resident, visible_changes

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame as pg


ROOT = Path(__file__).resolve().parent
CHECKPOINT = ROOT / "results" / "village-policies.json"
FEAR_CHECKPOINT = ROOT / "results" / "fear-policies.json"
SIZE = (1420, 900)
MAP = pg.Rect(26, 109, 865, 535)
ROSTER = pg.Rect(913, 109, 481, 396)
FEED = pg.Rect(26, 665, 865, 209)
DETAIL = pg.Rect(913, 522, 481, 352)
RUN = pg.Rect(1253, 32, 141, 48)
PAUSE = pg.Rect(1137, 32, 102, 48)
SPEED = pg.Rect(1042, 32, 81, 48)
VILLAGE_TAB = pg.Rect(704, 679, 78, 27)
HALL_TAB = pg.Rect(790, 679, 78, 27)
MEETING_TOGGLE = pg.Rect(845, 32, 175, 48)
EVENING_REPLAY = pg.Rect(325, 32, 194, 48)
REMARK_BACK = pg.Rect(49, 570, 128, 39)
REMARK_NEXT = pg.Rect(185, 570, 128, 39)
REVIEW = pg.Rect(610, 570, 252, 39)
EARLIER_BALLOT = pg.Rect(931, 816, 213, 37)
LISTENER_NEXT = pg.Rect(1153, 816, 220, 37)
INK = (246, 234, 210)
MUTED = (164, 179, 169)
DARK = (25, 39, 37)
PANEL = (32, 51, 46)
RULE = (64, 86, 72)
MINT = (159, 215, 159)
GOLD = (244, 200, 105)
CLAY = (234, 140, 108)
AVATARS = ((230, 149, 101), (150, 188, 120), (196, 147, 211), (100, 186, 200),
           (229, 181, 85), (228, 124, 150), (114, 150, 224), (174, 188, 108))
SPEEDS = (1, 2, 4, 8)
GAME_MINUTES_PER_SECOND = 30.0
TERM_NAMES = {"prize": "Prize", "purchase_leverage": "Purchase leverage", "social": "Neighbors",
              "daily_preference": "Today's preference", "hunger": "Hunger", "fatigue": "Fatigue",
              "travel": "Travel", "work_or_meal_wait": "Work or meal wait", "reservation": "Threshold",
              "nonattendance_risk": "Avoided risk", "personal_game": "Game value", "community": "Village care"}
FALLBACK_PLACES = {"hall": (.76, .22), "square": (.49, .51), "market": (.41, .38), "tavern": (.64, .64),
                   "farm": (.27, .67), "mill": (.18, .42), "workshop": (.76, .46), "bakery": (.40, .60),
                   **{f"home{i}": (.14 + (i % 4) * .23, .16 + (i // 4) * .69) for i in range(8)}}


@lru_cache(maxsize=36)
def font(size, bold=False, mono=False):
    file = ("consolab.ttf" if bold else "consola.ttf") if mono else ("segoeuib.ttf" if bold else "segoeui.ttf")
    path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / file
    return pg.font.Font(str(path), size) if path.is_file() else pg.font.SysFont("arial,dejavusans", size, bold=bold)


def text(surface, value, position, size=17, color=INK, *, bold=False, mono=False, right=False, center=False):
    image = font(size, bold, mono).render(str(value), True, color)
    rect = image.get_rect()
    if right:
        rect.topright = position
    elif center:
        rect.center = position
    else:
        rect.topleft = position
    surface.blit(image, rect)
    return rect


def fitted(value, width, size, bold=False):
    value = str(value)
    face = font(size, bold)
    if face.size(value)[0] <= width:
        return value
    while value and face.size(value + "…")[0] > width:
        value = value[:-1]
    return value.rstrip() + "…"


def wrapped(value, width, size):
    lines, line = [], ""
    face = font(size)
    for word in str(value).split():
        joined = f"{line} {word}".strip()
        if line and face.size(joined)[0] > width:
            lines.append(line)
            line = word
        else:
            line = joined
    return lines + ([line] if line else [])


def panel(surface, rect):
    pg.draw.rect(surface, PANEL, rect, border_radius=15)
    pg.draw.rect(surface, RULE, rect, width=1, border_radius=15)


def clock(value):
    hours, minute = divmod(int(value) % 1440, 60)
    return f"{hours:02d}:{minute:02d}"


def title(value):
    return str(value or "").replace("_", " ").strip().capitalize()


def place_title(value):
    if isinstance(value, str) and value.startswith("home") and value[4:].isdigit():
        return f"Home {int(value[4:]) + 1}"
    return title(value)


def number(value, default=0):
    return default if value is None else value


def badge(surface, center, identity, *, radius=13):
    color = AVATARS[int(identity) % len(AVATARS)]
    pg.draw.circle(surface, (25, 45, 39), center, radius + 2)
    pg.draw.circle(surface, color, center, radius)
    text(surface, int(identity) + 1, center, 13, DARK, bold=True, center=True)


@lru_cache(maxsize=128)
def figure_colors(name):
    appearance = Random(f"night-ledger:portrait:{name}")
    skin = appearance.choice(((214, 175, 136), (180, 131, 93), (226, 186, 151), (151, 107, 79)))
    hair = appearance.choice(((69, 52, 43), (89, 61, 45), (139, 106, 73), (118, 114, 101)))
    return skin, hair


def village_figure(surface, x, y, identity, name):
    coat = AVATARS[identity]
    skin, hair = figure_colors(name)
    pg.draw.rect(surface, DARK, (x - 7, y + 6, 5, 6), border_radius=2)
    pg.draw.rect(surface, DARK, (x + 2, y + 6, 5, 6), border_radius=2)
    pg.draw.rect(surface, DARK, (x - 10, y - 4, 20, 14), border_radius=5)
    pg.draw.rect(surface, coat, (x - 9, y - 3, 18, 12), border_radius=4)
    pg.draw.circle(surface, DARK, (x, y - 8), 7)
    pg.draw.circle(surface, skin, (x, y - 8), 6)
    pg.draw.arc(surface, hair, (x - 6, y - 14, 12, 10), 0, math.pi, 3)
    text(surface, identity + 1, (x, y + 3), 11, DARK, bold=True, center=True)


def coin(surface, center):
    pg.draw.circle(surface, (143, 96, 44), center, 8)
    pg.draw.circle(surface, GOLD, center, 7)
    pg.draw.circle(surface, (174, 124, 52), center, 4, 1)


def meter(surface, x, y, label, value, color):
    value = min(100, max(0, number(value)))
    text(surface, label, (x, y - 8), 12, MUTED)
    pg.draw.rect(surface, (57, 75, 64), (x + 46, y, 46, 5), border_radius=3)
    if value:
        pg.draw.rect(surface, color, (x + 46, y, max(2, round(value * .46)), 5), border_radius=3)
    text(surface, round(value), (x + 116, y - 8), 12, INK, mono=True, right=True)


def public_event(event):
    return isinstance(event, dict) and event.get("audience", "public") == "public" and bool(event.get("text"))


def risk_caption(label, estimate):
    probability = float(estimate.get("probability", 0))
    spread = float(estimate.get("std", 0))
    count = int(estimate.get("samples", 0))
    observations = f"{count} {'day' if count == 1 else 'days'} observed" if count else "prior estimate"
    return f"{label} {probability:.0%}  ·  ±{spread * 100:.0f} pp spread  ·  {observations}"


def trait_caption(traits):
    labels = (("care", "Village care"), ("win_value", "Win"), ("loss_aversion", "Loss aversion"), ("cautiousness", "Caution"))
    return "  ·  ".join(f"{label} {float(traits[key]):.2f}" for key, label in labels if key in traits)


def belief_change(event, field, *, context=None):
    before = event.get("belief_before") or {}
    after = event.get("belief_after") or {}
    if context:
        before = before.get(context) or {}
        after = after.get(context) or {}
    if field in before and field in after:
        return f"{before[field]:.0%} → {after[field]:.0%}"
    return None


def tactic_change(tactics):
    updates = tactics.get("updates", ())
    if not updates:
        return None
    update = max(updates, key=lambda item: abs(item["after_mean"] - item["before_mean"]))
    name = title(update["tactic"])
    return f"Tactic value  ·  {name} {update['before_mean']:+.2f} → {update['after_mean']:+.2f}"


def hall_text(event, names):
    kind = event.get("type")

    def resident(identity):
        return names.get(int(identity), f"#{identity}")

    if kind == "game_debate":
        return f"{resident(event['actor'])} → {addressed(names, event)}  ·  {event['text']}"
    if kind == "game_talk":
        words = re.sub(r"#(\d+)", lambda match: resident(match.group(1)), str(event["text"]))
        return f"{resident(event['seat'])}  ·  {words}"
    if kind == "game_dawn":
        victim = event.get("victim")
        return "Dawn. Everyone survives the night." if victim is None else f"Dawn. {resident(victim)} was eliminated overnight."
    if kind == "game_death":
        reason = " by vote" if event.get("cause") == "vote" else ""
        return f"{resident(event['seat'])} is out{reason}. Revealed role was {title(event['role'])}."
    if kind == "game_votes":
        tally = Counter(event["votes"].values())
        abstained = tally.pop(None, 0)
        votes = [f"{resident(target)} {count}" for target, count in tally.most_common()]
        if abstained:
            votes.append(f"{abstained} abstained")
        needed = event["majority"]
        outcome = "" if max(tally.values(), default=0) >= needed else " No majority."
        return f"Vote ({needed} needed)  ·  {' / '.join(votes)}.{outcome}"
    if kind == "game_result":
        winner = title(event.get("winner"))
        return "The match ends in a draw." if winner in ("", "Draw") else f"{winner} wins the match."
    if kind == "game_end":
        return None
    if event["text"] != "A public game event.":
        return event["text"]
    return None


class Playback:
    """Read a fixed simulator trace. The presentation clock never calls a policy."""

    def __init__(self, result):
        self.result = result
        self.frames = result["frames"]
        self.times = [int(frame["minute"]) for frame in self.frames]
        if not self.times or self.times != sorted(self.times):
            raise ValueError("Replay needs frames ordered by simulation minute")
        self.minute = float(self.times[0])
        self.events = result.get("events") or [event for frame in self.frames for event in frame.get("events", ())]
        self.evenings = {evening["day"]: evening for evening in result.get("evenings", ())}
        self.village = []
        self.hall = []
        self.private_events = {}
        self.debate_reviews = {}
        self.held_until = 0.0
        self.active_hall = None
        self.next_hall = 0
        self.hall_groups = []
        self.finished = False
        names = self.names = {int(person["id"]): person["name"] for person in result.get("people", ())}
        for event in self.events:
            when = event.get("minute", (event.get("day", 1) - 1) * 1440 + event.get("time", 0))
            if event.get("type") == "game_debate_review":
                key = (event["day"], event["match_day"])
                self.debate_reviews[key] = (when, event["round"])
                continue
            if event.get("audience") == "private" and event.get("type") in ("afternoon_choice", "household_feedback", "personal_game"):
                for witness in event.get("witnesses", ()):
                    self.private_events.setdefault((int(witness), event["type"]), []).append((float(when), event))
            if not public_event(event):
                continue
            if str(event.get("type", "")).startswith("game_") or event.get("type") == "no_game":
                visible = hall_text(event, names)
                if visible:
                    row = {**event, "text": visible}
                    if event.get("type") == "game_debate":
                        row["spoken_text"] = event["text"]
                    self.hall_groups.append((float(when), row))
            else:
                self.village.append((float(when), event))
        self.hall_groups.sort(key=lambda entry: entry[0])
        for entries in self.private_events.values():
            entries.sort(key=lambda entry: entry[0])

    def jump_day(self, direction):
        destination = self.minute + 1440 * direction
        if not self.times[0] // 1440 <= destination // 1440 <= self.times[-1] // 1440:
            return
        target = min(self.times[-1], max(self.times[0], destination))
        self.minute = target
        self.next_hall = bisect_right(self.hall_groups, target, key=lambda entry: entry[0])
        self.hall = self.hall_groups[:self.next_hall]
        self.active_hall = None
        self.held_until = 0.0
        self.finished = target == self.times[-1]

    def advance(self, seconds):
        if self.finished:
            return False
        if self.active_hall is not None:
            self.held_until -= seconds
            if self.held_until > 0:
                return False
            self.active_hall = None
        index = max(0, bisect_right(self.times, self.minute) - 1)
        next_time = self.times[min(index + 1, len(self.times) - 1)]
        sleeping = (next_time - self.minute > 35
                    and all(agent["action"] == "sleep" for agent in self.frames[index]["agents"]))
        rate = 150 if sleeping else GAME_MINUTES_PER_SECOND
        limit = next_time if sleeping else self.times[-1]
        target = min(limit, self.minute + seconds * rate)
        if self.next_hall < len(self.hall_groups) and self.hall_groups[self.next_hall][0] <= target:
            when, event = self.hall_groups[self.next_hall]
            self.minute = max(self.minute, when)
            self.hall.append((when, event))
            self.next_hall += 1
            self.active_hall = event
            if event["type"] == "game_debate":
                self.held_until = min(8, max(2.6, len(quote(event).split()) * .24 + 1))
            elif event["type"] == "game_votes" and "match_day" in event:
                self.held_until = 5.5
            else:
                self.held_until = 0.79
            return True
        self.minute = target
        self.finished = self.minute >= self.times[-1]
        return False

    def state(self):
        index = max(0, bisect_right(self.times, self.minute) - 1)
        current = self.frames[index]
        if index + 1 == len(self.frames):
            return current, {}
        following = self.frames[index + 1]
        span = self.times[index + 1] - self.times[index]
        if span <= 0 or span > 40:
            return current, {}
        ratio = (self.minute - self.times[index]) / span
        upcoming = {agent["id"]: agent["position"] for agent in following["agents"]}
        moved = {agent["id"]: tuple(a + (b - a) * ratio for a, b in zip(agent["position"], upcoming.get(agent["id"], agent["position"])))
                 for agent in current["agents"]}
        return current, moved

    def feed(self, mode):
        source = self.hall if mode == "hall" else self.village
        return [item for when, item in source if when <= self.minute]

    def debate_key(self, *, completed=False):
        kind = "game_votes" if completed else "game_debate"
        for when, event in reversed(self.hall):
            if when <= self.minute and event["type"] == kind and "match_day" in event:
                key = (event["day"], event["match_day"])
                if not completed or key in self.debate_reviews:
                    return key
        return None

    def debate_turns(self, key):
        return [event for when, event in self.hall if when <= self.minute and event["type"] == "game_debate"
                and (event.get("day"), event.get("match_day")) == key]

    def review_for(self, key):
        review = self.debate_reviews.get(key)
        if not review or review[0] > self.minute:
            return None
        for when, event in reversed(self.hall):
            if when <= self.minute and event["type"] == "game_votes" and (event["day"], event.get("match_day")) == key:
                return review[1]
        return None

    def latest_experience(self, identity, kind):
        entries = self.private_events.get((identity, kind), ())
        return next((item for when, item in reversed(entries) if when <= self.minute), None)

    def afternoon_choice(self, identity):
        choice = self.latest_experience(identity, "afternoon_choice")
        day = int(self.minute // 1440) + 1
        if choice is None or choice["day"] != day:
            return None
        comparisons = []
        for option in choice.get("alternatives", ()):
            label = title(option["action"])
            score = option.get("score")
            comparisons.append(f"{label} {score:+.2f}" if score is not None else f"{label} unavailable")
        return title(choice["selected"]), choice["reason"], "  ·  ".join(comparisons)

    def invitation(self, identity):
        day = int(self.minute // 1440) + 1
        evening = self.evenings.get(day)
        if evening is None or self.minute < (day - 1) * 1440 + evening["deadline"]:
            return None
        explanation = evening["reasons"][identity]
        terms = evening["decision_terms"][identity]
        answer = "Accepted" if evening["accepted"][identity] else "Declined" if terms.get("feasible") else "Unable to attend"
        amounts = terms.get("amounts", {})
        gap = terms.get("coins_short_of_goal")
        if terms.get("fear_pivotal"):
            avoided_risk = amounts["nonattendance_risk"]
            evidence = f"Score without risk {terms['score'] - avoided_risk:+.2f}  ·  Avoided risk {avoided_risk:+.2f}"
        elif terms.get("prize_covers_gap") and gap:
            evidence = f"{evening['prize']}-coin prize  ·  {gap} coins short of goal"
        elif terms.get("feasible"):
            largest = sorted(amounts.items(), key=lambda item: abs(item[1]), reverse=True)
            evidence = "  ·  ".join(f"{TERM_NAMES.get(name, title(name))} {amount:+.2f}"
                                     for name, amount in largest[:2] if amount)
        else:
            evidence = f"Travel {terms.get('travel_minutes', 0)} min  ·  Already busy {terms.get('busy_minutes', 0)} min"
        return answer, explanation, evidence


def map_position(place):
    return (round(37 + float(place[0]) * (MAP.width - 74)), round(29 + float(place[1]) * (MAP.height - 58)))


def path_points(start, end, bend=.06):
    ax, ay = start
    bx, by = end
    control = ((ax + bx) / 2 + (by - ay) * bend, (ay + by) / 2 - (bx - ax) * bend)
    points = []
    for index in range(11):
        t = index / 10
        points.append(tuple(round((1 - t) ** 2 * a + 2 * t * (1 - t) * c + t * t * b)
                            for a, c, b in zip(start, control, end)))
    return points


def roof(surface, x, y, width, depth, base, color, *, awning=False, columns=False):
    half = width // 2
    pg.draw.ellipse(surface, (137, 145, 104), (x - half - 6, y + depth // 3, width + 13, 20))
    pg.draw.rect(surface, (97, 99, 73), (x - half - 1, y - 10, width + 2, depth + 11), border_radius=3)
    pg.draw.rect(surface, base, (x - half, y - 13, width, depth + 11), border_radius=2)
    pg.draw.rect(surface, (134, 107, 77), (x - half, y + depth - 6, width, 6))
    pg.draw.polygon(surface, (83, 79, 61), [(x - half - 6, y - 11), (x, y - 38), (x + half + 6, y - 11), (x, y + 4)])
    pg.draw.polygon(surface, color, [(x - half - 4, y - 12), (x, y - 37), (x, y + 2)])
    pg.draw.polygon(surface, tuple(max(0, p - 26) for p in color), [(x, y - 37), (x + half + 4, y - 12), (x, y + 2)])
    pg.draw.line(surface, (241, 213, 170), (x, y - 36), (x, y + 1), 1)
    for offset in (-half + 10, half - 17):
        pg.draw.rect(surface, (95, 107, 92), (x + offset, y + 4, 8, max(5, depth // 3)), border_radius=1)
        pg.draw.line(surface, (213, 194, 140), (x + offset + 4, y + 4), (x + offset + 4, y + 4 + max(5, depth // 3)), 1)
    pg.draw.rect(surface, (87, 81, 62), (x - 5, y + depth - 14, 10, 13), border_radius=2)
    if columns:
        for dx in (-half + 3, half - 6):
            pg.draw.rect(surface, (247, 226, 188), (x + dx, y - 3, 4, depth))
    if awning:
        for dx in range(-half + 4, half - 4, 7):
            pg.draw.polygon(surface, (248, 224, 168) if dx % 2 else (167, 101, 62),
                            [(x + dx, y + 1), (x + dx + 7, y + 1), (x + dx + 5, y + 8), (x + dx - 2, y + 8)])


def map_label(surface, label, position):
    image = font(13, True).render(label, True, (52, 70, 52))
    box = image.get_rect(center=position).inflate(13, 5)
    pg.draw.rect(surface, (233, 223, 188), box, border_radius=5)
    pg.draw.rect(surface, (146, 151, 109), box, 1, border_radius=5)
    surface.blit(image, image.get_rect(center=position))


def paint_terrain(places):
    surface = pg.Surface(MAP.size)
    surface.fill((191, 200, 151))
    rng = Random(813)
    for _ in range(230):
        x, y = rng.randrange(MAP.width), rng.randrange(MAP.height)
        pg.draw.circle(surface, rng.choice(((182, 192, 145), (198, 208, 163), (207, 211, 170))), (x, y), rng.choice((1, 2, 3)))
    points = {place: map_position(position) for place, position in places.items()}
    square = points.get("square", map_position((.5, .5)))
    for name, point in points.items():
        if name == "square":
            continue
        road = path_points(square, point, -.12 if name.startswith("home") else .12)
        pg.draw.lines(surface, (143, 153, 111), False, road, 19 if name == "hall" else 11)
        pg.draw.lines(surface, (224, 205, 162), False, road, 15 if name == "hall" else 8)
    occupied = list(points.values())
    for _ in range(75):
        x, y = rng.randrange(13, MAP.width - 13), rng.randrange(14, MAP.height - 15)
        if 60 < x < MAP.width - 60 and 38 < y < MAP.height - 38 and rng.random() < .63:
            continue
        if any((x - px) ** 2 + (y - py) ** 2 < 42 ** 2 for px, py in occupied):
            continue
        r = rng.randrange(6, 14)
        pg.draw.ellipse(surface, (150, 161, 111), (x - r, y - 2, r * 2 + 7, r))
        pg.draw.circle(surface, (101, 133, 92), (x, y), r)
        pg.draw.circle(surface, (129, 161, 108), (x - 2, y - 3), max(4, r - 3))
    pg.draw.circle(surface, (166, 168, 123), square, 33)
    pg.draw.circle(surface, (218, 205, 167), square, 29, 5)
    pg.draw.circle(surface, (113, 154, 139), square, 12)
    pg.draw.circle(surface, (163, 189, 151), square, 7, 2)
    for name, (x, y) in sorted(points.items(), key=lambda entry: entry[1][1]):
        if name == "square":
            continue
        if name.startswith("home"):
            roof(surface, x, y, 47, 19, (218, 188, 139), (133, 111, 89))
            map_label(surface, f"Home {int(name[4:]) + 1}" if name[4:].isdigit() else "Home", (x, y + 27))
            continue
        if name == "farm":
            pg.draw.rect(surface, (150, 129, 88), (x - 36, y - 24, 72, 47), border_radius=7)
            for row in range(5):
                pg.draw.line(surface, (119, 150, 91), (x - 27, y - 17 + row * 8), (x + 27, y - 17 + row * 8), 4)
        elif name == "market":
            for dx, shade in ((-18, (179, 121, 88)), (18, (138, 161, 108))):
                roof(surface, x + dx, y + 3, 28, 15, (218, 184, 134), shade, awning=True)
        else:
            palette = {"hall": (89, 128, 114), "workshop": (101, 125, 141), "bakery": (189, 139, 81),
                       "tavern": (172, 108, 87), "mill": (136, 115, 151)}
            roof(surface, x, y, 77 if name == "hall" else 63, 26, (230, 202, 153), palette.get(name, (138, 117, 89)),
                 awning=name in ("bakery", "tavern"), columns=name == "hall")
            if name == "mill":
                for dx, dy in ((-12, -12), (12, -12), (12, 12), (-12, 12)):
                    pg.draw.line(surface, (232, 218, 172), (x, y - 16), (x + dx, y - 16 + dy), 3)
                pg.draw.circle(surface, (108, 89, 94), (x, y - 16), 3)
        map_label(surface, title(name), (x, y + 33))
    return surface


def run_session(seed, days, prize, invite, saved_cast=False):
    from object_calibration import load_gain
    from personality_lab import read_saved_cast
    from village import simulate
    from village_cast import generate_cast

    checkpoint = FEAR_CHECKPOINT if FEAR_CHECKPOINT.is_file() else CHECKPOINT
    policies = json.loads(checkpoint.read_text(encoding="utf-8"))["weights"] if checkpoint.is_file() else None
    if saved_cast:
        try:
            roster, profiles = read_saved_cast()
        except FileNotFoundError as error:
            raise ValueError("Save a cast in the Personalities tab before using --saved-cast") from error
    else:
        roster = generate_cast(seed)
        profiles = {p["id"]: p["personality"] for p in roster}
    gain = load_gain()
    result = simulate(seed, days, prize=prize, invite=invite, policies=policies, fear=True, fear_response=True,
                      debate_mode="interactive", personalities=profiles, trace=True, object_influence=gain, roster=roster)
    result.update(seed=seed, days=days, prize=prize, invite=invite, profiles=profiles, object_influence=gain,
                  roster=roster)
    if not result.get("frames"):
        raise ValueError("The simulator did not produce a village replay")
    result["policy_source"] = ("Trained NPC policies" if policies is not None else
                               "Trained debate policies")
    return result


def load_replay(path):
    if path.suffix.lower() == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            return json.load(stream)
    return json.loads(path.read_text(encoding="utf-8"))


class Viewer:
    def __init__(self, args):
        self.args = args
        self.window = pg.display.set_mode((1290, 818), pg.RESIZABLE)
        pg.display.set_caption("Night Ledger · Village")
        self.canvas = pg.Surface(SIZE)
        self.timer = pg.time.Clock()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.playback = None
        self.loading_error = None
        self.preview = FALLBACK_PLACES
        self.terrain = paint_terrain(self.preview)
        self.pause = False
        self.speed_index = 0
        self.run_number = 0
        self.selected = None
        self.marker_hits = []
        self.rows = []
        self.meeting_open = False
        self.meeting_key = None
        self.remark_index = 0
        self.reviewing = False
        self.listener_index = 0
        self.feed_tab = "village"
        self.feed_offset = 0
        self.alive = True
        if args.replay:
            self.load(load_replay(args.replay), paused=True)

    def load(self, result, *, paused=False):
        self.playback = Playback(result)
        self.preview = result.get("places", FALLBACK_PLACES)
        self.terrain = paint_terrain(self.preview)
        self.pause = paused
        self.meeting_open = self.reviewing = False
        self.meeting_key = None
        self.feed_tab = "village"
        self.feed_offset = 0
        agents = self.playback.state()[0]["agents"]
        requested = result.get("example_person")
        identities = [agent["id"] for agent in agents]
        self.selected = requested if requested in identities else next(iter(identities), None)

    def start_run(self):
        if self.pending is not None:
            return
        self.loading_error = None
        seed = (SystemRandom().getrandbits(63) if self.args.seed is None else self.args.seed + self.run_number)
        self.run_number += 1
        self.pending = self.pool.submit(run_session, seed, self.args.days, self.args.prize, self.args.invite,
                                        getattr(self.args, "saved_cast", False))

    def update(self, seconds):
        if self.pending is not None and self.pending.done():
            try:
                self.load(self.pending.result())
            except Exception as error:
                self.loading_error = str(error)
            self.pending = None
        if self.playback is not None and not self.pause and self.pending is None:
            new_debate = self.playback.advance(seconds * SPEEDS[self.speed_index])
            if new_debate:
                self.feed_tab, self.feed_offset = "hall", 0
                event = self.playback.active_hall
                if event["type"] == "game_debate":
                    key = (event["day"], event["match_day"])
                    if key != self.meeting_key:
                        self.meeting_open, self.reviewing, self.meeting_key = True, False, key
                    self.remark_index = len(self.playback.debate_turns(key)) - 1
                    self.listener_index = 0
                elif event["type"] == "game_result":
                    self.meeting_open, self.reviewing = False, False

    def viewport(self):
        width, height = self.window.get_size()
        scale = min(width / SIZE[0], height / SIZE[1])
        rect = pg.Rect(0, 0, max(1, round(SIZE[0] * scale)), max(1, round(SIZE[1] * scale)))
        rect.center = width // 2, height // 2
        return rect

    def to_canvas(self, position):
        view = self.viewport()
        return (round((position[0] - view.x) * SIZE[0] / view.width), round((position[1] - view.y) * SIZE[1] / view.height))

    def key(self, key):
        if key == pg.K_ESCAPE:
            if self.meeting_open:
                self.meeting_open = self.reviewing = False
            else:
                self.alive = False
        elif key in (pg.K_RETURN, pg.K_r):
            self.start_run()
        elif key == pg.K_SPACE and self.playback is not None:
            self.reviewing = False
            self.pause = not self.pause
        elif key == pg.K_m:
            self.toggle_meeting()
        elif key == pg.K_p:
            self.open_evening_replay()
        elif key == pg.K_a and self.meeting_open:
            self.toggle_review()
        elif key in (pg.K_LEFTBRACKET, pg.K_RIGHTBRACKET) and self.meeting_open:
            self.step_remark(-1 if key == pg.K_LEFTBRACKET else 1)
        elif key in (pg.K_1, pg.K_2, pg.K_3, pg.K_4):
            self.speed_index = key - pg.K_1
        elif key in (pg.K_UP, pg.K_DOWN):
            self.scroll(1 if key == pg.K_UP else -1)
        elif key in (pg.K_LEFT, pg.K_RIGHT) and self.playback is not None and self.pending is None:
            self.playback.jump_day(-1 if key == pg.K_LEFT else 1)
            self.feed_offset = 0
            self.meeting_open = self.reviewing = False
            self.meeting_key = None

    def toggle_meeting(self):
        if self.playback is None:
            return
        key = self.playback.debate_key()
        if key is None:
            return
        self.meeting_open = not self.meeting_open
        self.meeting_key, self.reviewing = key, False
        self.remark_index = max(0, len(self.playback.debate_turns(key)) - 1)

    def current_evening(self):
        if self.playback is not None:
            data = self.playback.result
            day = int(self.playback.minute // 1440) + 1
            if (data.get("profiles") and data.get("seed") is not None and "object_influence" in data
                    and day <= data.get("days", day)):
                return (data["seed"], day, data["prize"], data["invite"], data["profiles"], data["object_influence"],
                        data.get("roster"))
        return None

    def open_evening_replay(self):
        from personality_lab import open_from_viewer

        try:
            open_from_viewer(*(self.current_evening() or (None, 1, 40, 1140, None)))
        except (OSError, ValueError) as error:
            self.loading_error = str(error)
        else:
            self.pause = True

    def step_remark(self, direction):
        turns = self.playback.debate_turns(self.meeting_key)
        if turns:
            self.pause, self.listener_index = True, 0
            self.remark_index = max(0, min(len(turns) - 1, self.remark_index + direction))

    def toggle_review(self):
        if self.playback.review_for(self.meeting_key):
            self.pause, self.listener_index, self.reviewing = True, 0, not self.reviewing

    def open_last_vote(self):
        key = self.playback.debate_key(completed=True)
        if key and self.playback.review_for(key):
            self.meeting_key = key
            self.meeting_open = self.reviewing = self.pause = True
            self.remark_index = len(self.playback.debate_turns(key)) - 1
            self.listener_index = 0

    def scroll(self, by):
        if self.playback is not None:
            total = len(self.playback.feed(self.feed_tab))
            self.feed_offset = max(0, min(max(0, total - 1), self.feed_offset + by))

    def select(self, point):
        if RUN.collidepoint(point):
            self.start_run()
        elif EVENING_REPLAY.collidepoint(point):
            self.open_evening_replay()
        elif PAUSE.collidepoint(point) and self.playback is not None:
            self.reviewing = False
            self.pause = not self.pause
        elif SPEED.collidepoint(point):
            self.speed_index = (self.speed_index + 1) % len(SPEEDS)
        elif VILLAGE_TAB.collidepoint(point):
            self.feed_tab, self.feed_offset = "village", 0
        elif HALL_TAB.collidepoint(point):
            self.feed_tab, self.feed_offset = "hall", 0
        elif MEETING_TOGGLE.collidepoint(point):
            self.toggle_meeting()
        elif self.meeting_open and REMARK_BACK.collidepoint(point):
            self.step_remark(-1)
        elif self.meeting_open and REMARK_NEXT.collidepoint(point):
            self.step_remark(1)
        elif self.meeting_open and REVIEW.collidepoint(point):
            self.toggle_review()
        elif self.meeting_open and EARLIER_BALLOT.collidepoint(point):
            self.open_last_vote()
        elif self.meeting_open and self.reviewing and LISTENER_NEXT.collidepoint(point):
            self.listener_index += 1
        else:
            chosen = next((identity for rect, identity in (*self.rows, *self.marker_hits) if rect.collidepoint(point)), None)
            if chosen is not None:
                self.selected = chosen

    def button(self, rect, caption, *, primary=False, enabled=True):
        active = enabled and rect.collidepoint(self.to_canvas(pg.mouse.get_pos()))
        fill = ((182, 230, 164) if active else MINT) if primary else ((57, 77, 57) if active else (42, 60, 50))
        if not enabled:
            fill = (48, 60, 51)
        pg.draw.rect(self.canvas, fill, rect, border_radius=9)
        pg.draw.rect(self.canvas, (105, 141, 100) if primary else RULE, rect, 1, border_radius=9)
        text(self.canvas, caption, rect.center, 17, DARK if primary and enabled else INK if enabled else MUTED,
             bold=True, center=True)

    def header(self, state):
        icon = (53, 55)
        pg.draw.circle(self.canvas, (56, 78, 59), icon, 27)
        pg.draw.circle(self.canvas, MINT, (52, 55), 16)
        pg.draw.circle(self.canvas, (56, 78, 59), (59, 49), 15)
        pg.draw.circle(self.canvas, GOLD, (63, 46), 2)
        text(self.canvas, "Night Ledger", (93, 26), 35, bold=True)
        text(self.canvas, "Village spectator", (95, 69), 15, MUTED)
        self.button(EVENING_REPLAY, "Replay this evening" if self.current_evening() else "Personality sandbox")
        if state is not None:
            minute = self.playback.minute
            day = int(minute // 1440) + 1
            text(self.canvas, f"DAY {day}", (550, 37), 18, MINT, bold=True, mono=True)
            text(self.canvas, clock(minute), (627, 32), 29, bold=True, mono=True)
            status = "Complete" if self.playback.finished else "Paused" if self.pause else "Hall debate" if self.playback.active_hall else "Village life"
            source = self.playback.result.get("policy_source")
            if source:
                if source in ("Trained policies", "Baseline policies"):
                    source = source.replace("policies", "village policies")
                status += f"  ·  {source}"
            text(self.canvas, fitted(status, 208 if self.playback.debate_key() else 392, 14), (627, 69), 14, MUTED)
        self.button(SPEED, f"{SPEEDS[self.speed_index]}×")
        self.button(PAUSE, "Play" if self.pause else "Pause", enabled=self.playback is not None and not self.playback.finished)
        self.button(RUN, "Running…" if self.pending is not None else "Run", primary=True, enabled=self.pending is None)
        if self.playback and self.playback.debate_key():
            self.button(MEETING_TOGGLE, "Village map" if self.meeting_open else "Watch meeting")
        if state is not None:
            text(self.canvas, "← / →   Previous / next day", (1394, 87), 13, MUTED, right=True)

    def map(self, state, positions):
        world = self.terrain.copy()
        minute = int(self.playback.minute) % 1440 if self.playback is not None else 760
        alpha = round(min(76, max(0, (minute - 1010) * .24, (395 - minute) * .15)))
        if alpha:
            shade = pg.Surface(MAP.size, pg.SRCALPHA)
            shade.fill((37, 49, 82, alpha))
            world.blit(shade, (0, 0))
        if minute >= 1030 and "hall" in self.preview:
            x, y = map_position(self.preview["hall"])
            glow = pg.Surface((88, 29), pg.SRCALPHA)
            for at in (20, 69):
                pg.draw.ellipse(glow, (255, 172, 70, 36), (at - 13, 3, 27, 23))
                pg.draw.rect(glow, (251, 196, 110, 243), (at - 4, 10, 8, 8), border_radius=2)
            world.blit(glow, (x - 44, y - 6))
        self.marker_hits = []
        hit_centers = []
        labels = []
        agents = state["agents"] if state else ()
        actual = {agent["id"]: map_position(positions.get(agent["id"], agent["position"])) for agent in agents}
        for agent in sorted(agents, key=lambda a: a["position"][1]):
            identity = agent["id"]
            base = actual[identity]
            x, y = base
            if any((x - a) ** 2 + (y - b) ** 2 < 24 ** 2 for a, b in hit_centers):
                angle = identity * math.pi / 4
                for radius in (18, 27, 36, 48, 56):
                    x, y = round(base[0] + radius * math.cos(angle)), round(base[1] + radius * math.sin(angle))
                    if all((x - a) ** 2 + (y - b) ** 2 >= 21 ** 2 for a, b in hit_centers):
                        break
                pg.draw.line(world, (85, 99, 71), base, (x, y), 1)
            hit_centers.append((x, y))
            if identity == self.selected:
                pg.draw.circle(world, (243, 238, 202), (x, y), 17, 3)
            pg.draw.ellipse(world, (127, 143, 96), (x - 12, y + 8, 24, 7))
            village_figure(world, x, y, identity, agent["name"])
            neighbors = sum((base[0] - other[0]) ** 2 + (base[1] - other[1]) ** 2 <= 32 ** 2 for other in actual.values())
            if neighbors < 3 or identity == self.selected:
                labels.append((identity, agent["name"], (x, y)))
            self.marker_hits.append((pg.Rect(MAP.x + x - 14, MAP.y + y - 14, 28, 28), identity))
        bounds = world.get_rect().inflate(-8, -8)
        reserved = [pg.Rect(x - 13, y - 13, 26, 26) for x, y in hit_centers]
        for name, position in self.preview.items():
            if name == "square":
                continue
            width, height = font(13, True).size(place_title(name))
            x, y = map_position(position)
            building = pg.Rect(0, 0, width + 15, height + 7)
            building.center = (x, y + (27 if name.startswith("home") else 33))
            reserved.append(building)
        for identity, name, (x, y) in sorted(labels, key=lambda row: row[0] != self.selected):
            label = font(13, True).render(str(name), True, (44, 59, 43))
            width, height = label.get_width() + 8, label.get_height() + 2
            choices = []
            for dx, dy in ((0, -23), (0, 23), (width // 2 + 16, 0), (-width // 2 - 16, 0),
                           (0, -43), (0, 43), (29, -25), (-29, -25), (29, 25), (-29, 25),
                           (0, -66), (0, 66), (65, 0), (-65, 0)):
                candidate = pg.Rect(0, 0, width, height)
                candidate.center = (x + dx, y + dy)
                candidate.clamp_ip(bounds)
                choices.append(candidate)
            place = next((option for option in choices if not option.collidelistall(reserved)), None)
            if place is None:
                continue
            dx, dy = place.centerx - x, place.centery - y
            distance = max(1, math.hypot(dx, dy))
            root = (round(x + dx * 12 / distance), round(y + dy * 12 / distance))
            edge = (min(max(x, place.left), place.right), min(max(y, place.top), place.bottom))
            pg.draw.line(world, (99, 111, 79), root, edge, 1)
            pg.draw.rect(world, (245, 231, 193), place, border_radius=4)
            world.blit(label, label.get_rect(center=place.center))
            reserved.append(place.inflate(4, 3))
        self.canvas.blit(world, MAP.topleft)
        pg.draw.rect(self.canvas, (102, 130, 92), MAP, 2, border_radius=5)
        if state is None or self.loading_error:
            label = self.loading_error or ("Simulating the village…" if self.pending is not None else "Run to watch the villagers")
            box = pg.Rect(0, 0, min(670, MAP.width - 88), 70)
            box.center = MAP.center
            pg.draw.rect(self.canvas, DARK, box, border_radius=12)
            pg.draw.rect(self.canvas, RULE, box, 1, border_radius=12)
            text(self.canvas, fitted(label, box.width - 34, 22, True), box.center, 22, bold=True, center=True)

    def roster(self, state):
        panel(self.canvas, ROSTER)
        text(self.canvas, "Villagers", (ROSTER.x + 17, ROSTER.y + 13), 22, bold=True)
        self.rows = []
        if not state:
            return
        y = ROSTER.y + 45
        for agent in state["agents"]:
            row = pg.Rect(ROSTER.x + 12, y, ROSTER.w - 24, 41)
            selected = agent["id"] == self.selected
            if selected:
                pg.draw.rect(self.canvas, (56, 79, 60), row, border_radius=8)
            self.rows.append((row, agent["id"]))
            badge(self.canvas, (row.x + 19, y + 20), agent["id"], radius=11)
            text(self.canvas, fitted(agent["name"], 116, 16, True), (row.x + 40, y + 2), 16, bold=True)
            action = title(agent.get("action"))
            if agent.get("mood"):
                action += " · " + agent["mood"]["name"]
            text(self.canvas, fitted(action, 150, 13), (row.x + 40, y + 21), 13, MUTED)
            meter(self.canvas, row.x + 201, y + 12, "Hunger", agent.get("hunger"), CLAY)
            meter(self.canvas, row.x + 201, y + 28, "Energy", agent.get("energy"), MINT)
            coin(self.canvas, (row.right - 63, y + 20))
            text(self.canvas, number(agent.get("coins")), (row.right - 13, y + 10), 17, GOLD, bold=True, mono=True, right=True)
            if not selected:
                pg.draw.line(self.canvas, (59, 76, 65), (row.x + 40, row.bottom), (row.right - 8, row.bottom))
            y += 43

    def draw_feed(self):
        panel(self.canvas, FEED)
        text(self.canvas, "Activity" if self.feed_tab == "village" else "Hall debate", (FEED.x + 17, FEED.y + 12), 22, bold=True)
        for name, button in (("village", VILLAGE_TAB), ("hall", HALL_TAB)):
            chosen = self.feed_tab == name
            pg.draw.rect(self.canvas, (63, 87, 65) if chosen else (40, 59, 51), button, border_radius=5)
            text(self.canvas, name.title(), button.center, 14, INK if chosen else MUTED, bold=chosen, center=True)
        if self.playback is None:
            return
        events = self.playback.feed(self.feed_tab)
        if not events:
            label = "The hall has no public debate yet." if self.feed_tab == "hall" else "Village events will appear here."
            text(self.canvas, label, (FEED.x + 17, FEED.y + 64), 17, MUTED)
            return
        bottom = FEED.bottom - 14
        stop = max(0, len(events) - self.feed_offset)
        for event in reversed(events[:stop]):
            lines = wrapped(event["text"], FEED.w - 133, 16)
            top = bottom - max(22, 20 * len(lines))
            if top < FEED.y + 51:
                break
            short = f"D{event.get('day', 1)} {clock(event.get('time', 0))}"
            text(self.canvas, short, (FEED.x + 17, top), 14, GOLD, mono=True)
            for index, line in enumerate(lines):
                text(self.canvas, line, (FEED.x + 112, top + index * 20), 16)
            bottom = top - 7

    def fear_detail(self, fear, x, y):
        pg.draw.line(self.canvas, RULE, (x + 17, y + 114), (DETAIL.right - 17, y + 114))
        beliefs = fear.get("beliefs", {})
        decline = beliefs.get("risk_after_decline")
        otherwise = beliefs.get("risk_without_declining")
        if decline:
            text(self.canvas, fitted(risk_caption("Est. risk if declining", decline), DETAIL.w - 34, 14), (x + 17, y + 121), 14, CLAY)
        if otherwise:
            text(self.canvas, fitted(risk_caption("Est. risk otherwise", otherwise), DETAIL.w - 34, 14), (x + 17, y + 140), 14, MUTED)
        values = trait_caption(fear.get("traits", {}))
        if values:
            text(self.canvas, fitted(values, DETAIL.w - 34, 13), (x + 17, y + 159), 13, MINT)

    def experience_detail(self, identity, x, y):
        household = self.playback.latest_experience(identity, "household_feedback")
        game = self.playback.latest_experience(identity, "personal_game")
        if household is None and game is None:
            return
        pg.draw.line(self.canvas, RULE, (x + 17, y + 261), (DETAIL.right - 17, y + 261))
        if household:
            cost = household.get("cost")
            if household.get("setback") is True:
                label = (f"{cost:g}-coin household setback" if cost is not None else "Household setback")
            else:
                label = "Uneventful household check"
            status = household.get("status")
            context = "risk_after_decline" if status == "declined" else "risk_without_declining"
            history = belief_change(household, "probability", context=context)
            choice = f"{title(status)}  ·  " if status else ""
            caption = f"D{household['day']}  ·  {choice}{label}"
            text(self.canvas, fitted(caption, DETAIL.w - 34, 14), (x + 17, y + 269), 14, GOLD)
            if history:
                text(self.canvas, f"Household estimate {history}", (x + 17, y + 287), 13, MUTED)
        if game:
            payoff = game.get("payoff")
            outcome = title(game.get("outcome")) or {0: "Loss", .5: "Draw", 1: "Win"}.get(payoff, "Game finished")
            value = game.get("subjective_utility")
            result = f"D{game['day']}  ·  {outcome}" + (f"  ·  Personal value {value:+.2f}" if value is not None else "")
            history = belief_change(game, "game_win_probability")
            if history:
                result += f"  ·  Win estimate {history}"
            text(self.canvas, fitted(result, DETAIL.w - 34, 14), (x + 17, y + 306), 14, INK)
            tactics = game.get("tactics") or {}
            if tactics:
                learning = tactic_change(tactics)
                if learning is None:
                    learning = f"Tactical updates 0  ·  Decisions {len(tactics.get('choices', ()))}"
                text(self.canvas, fitted(learning, DETAIL.w - 34, 14), (x + 17, y + 327), 14, MINT)

    def detail(self, state):
        panel(self.canvas, DETAIL)
        agent = next((item for item in state["agents"] if item["id"] == self.selected), None) if state else None
        if agent is None:
            return
        x, y = DETAIL.topleft
        badge(self.canvas, (x + 27, y + 26), agent["id"])
        text(self.canvas, fitted(agent["name"], 277, 22, True), (x + 48, y + 12), 22, bold=True)
        text(self.canvas, place_title(agent.get("place")), (DETAIL.right - 16, y + 17), 15, MUTED, right=True)
        text(self.canvas, f"Trust {round(number(agent.get('trust')))}", (DETAIL.right - 16, y + 36), 12, MUTED, mono=True, right=True)
        want = str(agent.get("goal") or "").strip()
        if want:
            price = agent.get("goal_price")
            progress = "  ·  Purchased" if agent.get("bought") else f"  ·  {price} coins" if price is not None else ""
            caption = f"Bought {want}" if agent.get("bought") else f"Wants {want}{progress}"
            text(self.canvas, fitted(caption, DETAIL.w - 34, 16, True), (x + 17, y + 53), 16, GOLD, bold=True)
        action = title(agent.get("action"))
        if agent.get("mood"):
            action += " · " + agent["mood"]["name"]
        reason = agent.get("reason")
        text(self.canvas, fitted(action, DETAIL.w - 34, 16, True), (x + 17, y + 78), 16, MINT, bold=True)
        if reason:
            text(self.canvas, fitted(reason, DETAIL.w - 34, 15), (x + 17, y + 100), 15)
        fear = agent.get("fear")
        if fear:
            self.fear_detail(fear, x, y)
        decision = self.playback.invitation(agent["id"])
        heading = "Hall invitation"
        if decision is None and fear:
            decision = self.playback.afternoon_choice(agent["id"])
            heading = "Afternoon choice"
        if decision is not None:
            answer, explanation, evidence = decision
            invitation_y = y + (185 if fear else 131)
            pg.draw.line(self.canvas, RULE, (x + 17, invitation_y - 5), (DETAIL.right - 17, invitation_y - 5))
            text(self.canvas, f"{heading}  ·  {answer}", (x + 17, invitation_y), 15, MINT, bold=True)
            lines = wrapped(explanation, DETAIL.w - 34, 15)[:2]
            for index, line in enumerate(lines):
                text(self.canvas, line, (x + 17, invitation_y + 21 + 17 * index), 15)
            if evidence:
                text(self.canvas, fitted(evidence, DETAIL.w - 34, 13), (x + 17, invitation_y + 57), 13, GOLD, mono=True)
        if fear:
            self.experience_detail(agent["id"], x, y)

    def meeting(self):
        turns = self.playback.debate_turns(self.meeting_key)
        if not turns:
            return False
        self.rows, self.marker_hits = [], []
        area = self.canvas
        names = self.playback.names
        i = min(self.remark_index, len(turns) - 1)
        current = turns[i]
        review = self.playback.review_for(self.meeting_key)
        entry = (next((t for t in review["turns"] if t["public"]["uid"] == current["uid"]), None)
                 if self.reviewing and review else None)
        panel(area, MAP)
        panel(area, ROSTER)
        panel(area, DETAIL)
        text(area, "Town hall", (49, 131), 30, bold=True)
        text(area, f"Round {self.meeting_key[1]}    {current.get('minutes_left', 0)} min remain", (861, 143),
             17, GOLD, mono=True, right=True)
        pg.draw.line(area, RULE, (49, 190), (862, 190))
        actor = current["actor"]
        badge(area, (73, 238), actor, radius=19)
        text(area, resident(names, actor), (111, 208), 29, bold=True)
        text(area, f"Speaking to {addressed(names, current)}", (112, 249), 17, MUTED)
        y = 299
        for line in wrapped(quote(current), 791, 24):
            text(area, line, (51, y), 24)
            y += 32
        if current.get("ref") is not None:
            # Search only earlier remarks heard in this particular village night.
            prior = next((e for when, e in reversed(self.playback.hall)
                          if when <= current["minute"] and e["type"] == "game_debate"
                          and e["day"] == current["day"] and e["uid"] == current["ref"]), None)
            if prior:
                y += 11
                text(area, "In reply to " + resident(names, prior["actor"]), (52, y), 15, MINT, bold=True)
                for line in wrapped(quote(prior), 784, 17)[:3]:
                    y += 22
                    text(area, line, (52, y), 17, MUTED)
        text(area, f"Remark {i+1} of {len(turns)} heard", (50, 525), 15, MUTED, mono=True)
        cues = []
        if "latency" in current:
            delay = current["latency"]
            cues.append(f"{delay} extra {'beat' if delay == 1 else 'beats'}")
        if isinstance(current.get("specificity"), (int, float)):
            cues.append(f"Specificity {current['specificity']:.0%}")
        text(area, "   ·   ".join(cues), (862, 525), 15, MUTED, right=True)
        self.button(REMARK_BACK, "Earlier line", enabled=i > 0)
        self.button(REMARK_NEXT, "Later line", enabled=i < len(turns) - 1)
        self.button(REVIEW, "Public floor" if entry else "Inspect after vote", enabled=bool(review))
        text(area, "Speaker's perspective" if entry else "Public record", (934, 126), 23, bold=True)

        def paragraph(value, at, size=16, color=INK, limit=4):
            for line in wrapped(value, ROSTER.w - 43, size)[:limit]:
                text(area, line, (935, at), size, color)
                at += size + 5
            return at

        if entry:
            priv = entry["private"]
            y = paragraph("What " + resident(names, actor) + " knew", 176, 15, GOLD)
            for fact in knowledge_lines(priv.get("knowledge"), names):
                if y > 270:
                    break
                y = paragraph(fact, y + 3, 16, MUTED)
            y = paragraph("What they wanted to achieve", max(307, y + 11), 15, GOLD)
            y = paragraph(priv.get("intent", ""), y + 5, 17)
            objective = priv.get("objective") or {}
            if priv.get("listener") is not None and objective.get("target") is not None:
                aim = "more" if objective.get("direction", 0) > 0 else "less"
                y = paragraph(f"Wanted {resident(names, priv['listener'])} to suspect {resident(names, objective['target'])} {aim}.",
                              y + 5, 15, MUTED)
            if priv.get("lie"):
                paragraph("The speaker knowingly made a false claim.", y + 11, 15, CLAY)
        else:
            prior_facts = [event for when, event in self.playback.hall if when <= current["minute"]
                           and event.get("day") == current["day"] and event["type"] in ("game_death", "game_votes", "game_dawn")]
            shown = prior_facts[-4:]
            y = 176
            for fact in shown:
                y = paragraph(fact["text"], y, 17) + 14
            if not shown:
                paragraph("The floor has opened.", y, 17, MUTED)

        text(area, "Listening in the hall" if entry else "Ballot", (934, 540), 23, bold=True)
        if entry:
            changed = visible_changes(entry)
            listeners = changed + [r for r in entry.get("listeners", ()) if r not in changed]
            if listeners:
                j = self.listener_index % len(listeners)
                response = listeners[j]
                who = response["listener"]
                y = paragraph(f"{resident(names, who)}   ·   Listener {j+1}/{len(listeners)}", 595, 19, MINT)
                y = paragraph(f"Intention    {resident(names, response['before'])} → {resident(names, response['after'])}", y + 12, 17)
                y = paragraph(response.get("reason", ""), y + 7, 16, MUTED)
                votes = review["ballots"]
                paragraph(f"Ballot cast    {resident(names, votes.get(who, votes.get(str(who))))}", y + 10, 16, GOLD)
                self.button(LISTENER_NEXT, "Next listener", enabled=len(listeners) > 1)
            else:
                paragraph("No listener recorded a response to this remark.", 599, 17, MUTED)
        elif review:
            out = review.get("eliminated")
            y = paragraph("No majority." if out is None else resident(names, out) + " was voted out.", 597, 21, MINT)
            paragraph("Inspect the exchange to see which testimony moved a listener's vote.", y + 18, 17, MUTED)
        else:
            paragraph("The floor is open. The speakers' intentions and listeners' responses become available after the vote.", 600, 17, MUTED)
        self.button(EARLIER_BALLOT, "Inspect last ballot", enabled=self.playback.debate_key(completed=True) is not None)
        return True

    def draw(self):
        self.canvas.fill(DARK)
        state, positions = self.playback.state() if self.playback else (None, {})
        self.header(state)
        has_floor = self.meeting_open and self.playback and self.meeting()
        if not has_floor:
            self.map(state, positions)
            self.roster(state)
            self.detail(state)
        self.draw_feed()
        view = self.viewport()
        self.window.fill((18, 29, 28))
        frame = self.canvas if view.size == SIZE else pg.transform.smoothscale(self.canvas, view.size)
        self.window.blit(frame, view)
        pg.display.flip()

    def run(self):
        while self.alive:
            seconds = self.timer.tick(60) / 1000
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    self.alive = False
                elif event.type == pg.KEYDOWN:
                    self.key(event.key)
                elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                    self.select(self.to_canvas(event.pos))
                elif event.type == pg.MOUSEWHEEL and FEED.collidepoint(self.to_canvas(pg.mouse.get_pos())):
                    self.scroll(event.y)
            self.update(min(.12, seconds))
            self.draw()

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Use Left and Right to jump one day at the current clock time.")
    parser.add_argument("--replay", type=Path, help="Open a saved village trace in .json or .json.gz format")
    parser.add_argument("--seed", type=int, help="Seed for the first fresh session")
    parser.add_argument("--saved-cast", action="store_true", help="Reuse the villagers saved in Personalities")
    parser.add_argument("--days", type=int, default=10, help="Days in a fresh fear-mode run. Default 10")
    parser.add_argument("--prize", type=int, default=40, help="Posted prize in coins for a fresh run. Default 40")
    parser.add_argument("--invite", type=int, default=1140,
                        help="Hall invitation in minutes after midnight for a fresh run. Default 1140 (19:00)")
    args = parser.parse_args()
    if args.days < 1 or args.prize < 0 or not 0 <= args.invite < 1440:
        parser.error("Use at least one day, a nonnegative prize and an invitation minute from 0 through 1439")
    pg.init()
    viewer = None
    try:
        viewer = Viewer(args)
        viewer.run()
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    finally:
        if viewer is not None:
            viewer.close()
        pg.quit()


if __name__ == "__main__":
    main()
