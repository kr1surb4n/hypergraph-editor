# Drawn shapes: what they are, where their lines run, and what a point on the canvas touches. No window code.

from __future__ import annotations

import json
import math
import random
from dataclasses import asdict, dataclass, fields
from typing import Any

from workspace_shell_dpg.scene import clip_line
from workspace_shell_dpg.text_layout import line_pitch, text_width

# The kind of such a card, and where it keeps what it looks like.
DRAWING = "drawing"

SHAPES = {"rectangle": "Rectangle", "ellipse": "Ellipse", "diamond": "Diamond", "line": "Line", "arrow": "Arrow", "pen": "Drawing", "text": "Text"}
OPEN_SHAPES = ("line", "arrow", "pen")
FILLS = {"none": "No fill", "light": "Light", "full": "Full", "hatch": "Hatched"}
LINES = {"solid": "Full line", "dashed": "Dashed", "dotted": "Dotted"}
WIDTHS = {"Thin": 1.5, "Medium": 3.0, "Thick": 6.0}

# The usual colour, the smallest size of a shape, and how many points a pen may have.
INK = "#d8dce8"
LEAST_SIDE, MOST_POINTS = 1.0, 3000
# How near, in dots on the screen, one has to be to a line to hit it.
NEAR = 7.0

Point = tuple[float, float]


@dataclass(frozen=True)
class Sketch:
    # How a drawing looks. The points of lines are parts of its box, from 0 to 1.
    shape: str = "rectangle"
    points: tuple[Point, ...] = ()
    fill: str = "none"
    width: float = 3.0
    line: str = "solid"
    rough: bool = False


# Read what a card keeps. What is damaged counts as usual, and None means that it is no drawing.
def sketch_of(card: Any) -> Sketch | None:
    kept = getattr(card, "extra", {}).get(DRAWING) if getattr(card, "kind", None) == DRAWING else None
    return sketch_from(kept) if isinstance(kept, dict) else None


# Read a drawing from saved values.
def sketch_from(kept: dict) -> Sketch | None:
    shape, width, points = kept.get("shape"), kept.get("width"), []
    if shape not in SHAPES:
        return None
    for one in kept.get("points") or () if isinstance(kept.get("points"), (list, tuple)) else ():
        if isinstance(one, (list, tuple)) and len(one) == 2 and all(isinstance(part, (int, float)) and math.isfinite(part) for part in one):
            points.append((max(0.0, min(1.0, float(one[0]))), max(0.0, min(1.0, float(one[1])))))
    if shape in OPEN_SHAPES and len(points) < 2:
        points = [(0.0, 0.0), (1.0, 1.0)]
    usable = isinstance(width, (int, float)) and not isinstance(width, bool) and 0.5 <= width <= 40
    return Sketch(
        shape, tuple(points[:MOST_POINTS]) if shape in OPEN_SHAPES else (), kept.get("fill") if kept.get("fill") in FILLS else "none",
        float(width) if usable else 3.0, kept.get("line") if kept.get("line") in LINES else "solid", kept.get("rough") is True,
    )  # fmt: skip


# Write a drawing as values that can be saved.
def kept_sketch(sketch: Sketch) -> dict:
    return {**asdict(sketch), "points": [[round(x, 5), round(y, 5)] for x, y in sketch.points]}


# Change some values of a drawing. Unknown ones are left out.
def restyled(sketch: Sketch, style: dict) -> Sketch:
    known = {one.name for one in fields(Sketch)} - {"shape", "points"}
    return sketch_from({**kept_sketch(sketch), **{name: value for name, value in style.items() if name in known}}) or sketch


# ---- drawing with the mouse ----


# Take the points out of a stroke that change nothing one could see.
def simplified(points: list[Point], least: float) -> list[Point]:
    kept, waiting = {0, len(points) - 1}, [(0, len(points) - 1)]
    while waiting:
        first, last = waiting.pop()
        far, where = least, None
        for at in range(first + 1, last):
            distance = _distance(points[at], points[first], points[last])
            if distance > far:
                far, where = distance, at
        if where is not None:
            kept.add(where)
            waiting += [(first, where), (where, last)]
    return [points[at] for at in sorted(kept)]


# Make a drawing of a path of the mouse: its box and its look. Straight means as high as wide, or in steps of 15 degrees.
def drawn(shape: str, path: list[Point], style: dict, straight: bool = False, zoom: float = 1.0) -> tuple[float, float, float, float, Sketch]:
    (x1, y1), (x2, y2) = path[0], path[-1]
    if shape == "pen":
        path = simplified(path, 0.6 / zoom)[:MOST_POINTS]
    elif straight and shape in OPEN_SHAPES:
        long, angle = math.hypot(x2 - x1, y2 - y1), round(math.atan2(y2 - y1, x2 - x1) / (math.pi / 12)) * (math.pi / 12)
        path = [(x1, y1), (x1 + long * math.cos(angle), y1 + long * math.sin(angle))]
    elif straight:
        side = max(abs(x2 - x1), abs(y2 - y1))
        path = [(x1, y1), (x1 + math.copysign(side, x2 - x1), y1 + math.copysign(side, y2 - y1))]
    else:
        path = [(x1, y1), (x2, y2)]
    left, top = min(x for x, _y in path), min(y for _x, y in path)
    wide, high = max(LEAST_SIDE, max(x for x, _y in path) - left), max(LEAST_SIDE, max(y for _x, y in path) - top)
    points = tuple(((x - left) / wide, (y - top) / high) for x, y in path) if shape in OPEN_SHAPES else ()
    return left, top, wide, high, restyled(Sketch(shape, points), style)


# ---- where the lines run ----


# Give the corners of a drawing on the canvas, in order. The closed ones end where they began.
def outline(sketch: Sketch, x: float, y: float, w: float, h: float) -> list[Point]:
    if sketch.shape in OPEN_SHAPES:
        return [(x + u * w, y + v * h) for u, v in sketch.points]
    if sketch.shape == "ellipse":
        # Bigger ones need more corners to look round.
        count = max(24, min(96, int((w + h) / 8)))
        return [(x + w / 2 + w / 2 * math.cos(turn), y + h / 2 + h / 2 * math.sin(turn)) for turn in (2 * math.pi * at / count for at in range(count + 1))]
    if sketch.shape == "diamond":
        return [(x + w / 2, y), (x + w, y + h / 2), (x + w / 2, y + h), (x, y + h / 2), (x + w / 2, y)]
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]


# Draw a path as a hand would: twice, and never quite straight. The same drawing always looks the same.
def by_hand(path: list[Point], seed: str, much: float) -> list[list[Point]]:
    chance, strokes = random.Random(seed), []
    for _time in range(2):
        stroke = []
        for (x1, y1), (x2, y2) in zip(path, path[1:]):
            long = math.hypot(x2 - x1, y2 - y1)
            off = min(much, long * 0.08)
            # A long side bends a little in its middle.
            steps = (0.0, 0.35, 0.7) if long > 12 * much else (0.0,)
            stroke += [(x1 + (x2 - x1) * at + chance.uniform(-off, off), y1 + (y2 - y1) * at + chance.uniform(-off, off)) for at in steps]
        stroke.append((path[-1][0] + chance.uniform(-much, much) * 0.5, path[-1][1] + chance.uniform(-much, much) * 0.5))
        strokes.append(stroke)
    return strokes


# Cut a path into dashes that go round its corners. Only the parts that are in sight are cut.
def dashes(path: list[Point], mark: float, gap: float, clip: tuple[float, float, float, float]) -> list[tuple[Point, Point]]:
    found, along = [], 0.0
    for (x1, y1), (x2, y2) in zip(path, path[1:]):
        long = math.hypot(x2 - x1, y2 - y1)
        seen = clip_line((x1, y1, x2, y2), clip) if long else None
        if seen is not None:
            near, far = math.hypot(seen[0] - x1, seen[1] - y1), math.hypot(seen[2] - x1, seen[3] - y1)
            at = math.floor((along + near) / (mark + gap)) * (mark + gap) - along
            while at < far:
                one, other = max(at, near), min(at + mark, far)
                if one < other:
                    found.append(tuple((x1 + (x2 - x1) * part / long, y1 + (y2 - y1) * part / long) for part in (one, other)))
                at += mark + gap
        along += long
    return found


# Give the slanted strokes that fill a closed path.
def hatching(path: list[Point], gap: float) -> list[tuple[Point, Point]]:
    found = []
    sums = [x + y for x, y in path]
    at = (math.floor(min(sums) / gap) + 1) * gap
    while at < max(sums):
        # Where the slanted line x + y = at crosses the sides.
        cuts = []
        for (x1, y1), (x2, y2) in zip(path, path[1:]):
            one, other = x1 + y1 - at, x2 + y2 - at
            if (one <= 0) != (other <= 0):
                share = one / (one - other)
                cuts.append((x1 + (x2 - x1) * share, y1 + (y2 - y1) * share))
        cuts.sort()
        found += list(zip(cuts[::2], cuts[1::2]))
        at += gap
    return found


# Cut the flat inside of a path without dents to a rectangle.
def cut_area(path: list[Point], clip: tuple[float, float, float, float]) -> list[Point]:
    for axis, limit, sign in ((0, clip[0], 1), (0, clip[2], -1), (1, clip[1], 1), (1, clip[3], -1)):
        kept = []
        for one, other in zip(path, path[1:] + path[:1]):
            inside, next_inside = (one[axis] - limit) * sign >= 0, (other[axis] - limit) * sign >= 0
            if inside:
                kept.append(one)
            if inside != next_inside:
                share = (limit - one[axis]) / (other[axis] - one[axis])
                kept.append((one[0] + (other[0] - one[0]) * share, one[1] + (other[1] - one[1]) * share))
        path = kept
        if not path:
            return []
    return path


# How big letters are in a text of its own and in a shape, and what is left free around them.
TEXT_SIZE, INNER_SIZE, TEXT_ROOM = 22.0, 16.0, 6.0


# Say how much room a text of its own takes.
def text_box(text: str, letters: float = 1.0) -> tuple[float, float]:
    size = TEXT_SIZE * letters
    lines = text.split("\n")
    return max(20.0, max(text_width(line, size) for line in lines) + 2 * TEXT_ROOM), len(lines) * line_pitch(size) + 2 * TEXT_ROOM


# ---- touching ----


# Say how far a point is from a line between two others.
def _distance(point: Point, one: Point, other: Point) -> float:
    dx, dy = other[0] - one[0], other[1] - one[1]
    long = dx * dx + dy * dy
    share = max(0.0, min(1.0, ((point[0] - one[0]) * dx + (point[1] - one[1]) * dy) / long)) if long else 0.0
    return math.hypot(point[0] - one[0] - share * dx, point[1] - one[1] - share * dy)


# Say whether a point touches a drawing: its line, or its inside when there is something to see.
def touches(sketch: Sketch, box: tuple[float, float, float, float], x: float, y: float, zoom: float, wordy: bool = False) -> bool:
    left, top, wide, high = box
    if sketch.shape == "text":
        return left <= x <= left + wide and top <= y <= top + high
    path = outline(sketch, *box)
    reach = NEAR / zoom + sketch.width / 2
    if any(_distance((x, y), one, other) <= reach for one, other in zip(path, path[1:])):
        return True
    if sketch.shape in OPEN_SHAPES:
        return False
    if sketch.fill == "none":
        # The words in an empty shape can be hit as well.
        return wordy and abs(x - left - wide / 2) < wide / 4 and abs(y - top - high / 2) < min(high / 4, 20.0)
    inside = False
    for (x1, y1), (x2, y2) in zip(path, path[1:]):
        if (y1 > y) != (y2 > y) and x < x1 + (x2 - x1) * (y - y1) / (y2 - y1):
            inside = not inside
    return inside


# ---- lining up ----

ALIGN = {
    "left": "Left sides", "center": "Middles, one below the other", "right": "Right sides", "top": "Upper sides", "middle": "Middles, side by side",
    "bottom": "Lower sides", "across": "Same distance across", "down": "Same distance down",
}  # fmt: skip


# Say how far each box has to move to be in line with the others.
def lined_up(boxes: dict[str, tuple[float, float, float, float]], way: str) -> dict[str, Point]:
    if not boxes:
        return {}
    left, top = min(x for x, _y, _w, _h in boxes.values()), min(y for _x, y, _w, _h in boxes.values())
    right, bottom = max(x + w for x, _y, w, _h in boxes.values()), max(y + h for _x, y, _w, h in boxes.values())
    if way in ("across", "down"):
        axis = 0 if way == "across" else 1
        row = sorted(boxes, key=lambda name: (boxes[name][axis] + boxes[name][axis + 2] / 2, name))
        whole = (right - left) if axis == 0 else (bottom - top)
        # The first and the last one stay, and the rest of the room is shared.
        gap = (whole - sum(boxes[name][axis + 2] for name in row)) / max(1, len(row) - 1)
        moves, at = {}, left if axis == 0 else top
        for name in row:
            by = at - boxes[name][axis]
            moves[name] = (by, 0.0) if axis == 0 else (0.0, by)
            at += boxes[name][axis + 2] + gap
        return moves
    to = {
        "left": lambda x, y, w, h: (left - x, 0.0), "right": lambda x, y, w, h: (right - x - w, 0.0), "center": lambda x, y, w, h: ((left + right - w) / 2 - x, 0.0),
        "top": lambda x, y, w, h: (0.0, top - y), "bottom": lambda x, y, w, h: (0.0, bottom - y - h), "middle": lambda x, y, w, h: (0.0, (top + bottom - h) / 2 - y),
    }.get(way)  # fmt: skip
    return {name: to(*box) for name, box in boxes.items()} if to is not None else {}


# ---- copying ----

# So begins what this program puts on the clipboard.
MARK = "hypergraph-cards"


# Write cards for the clipboard.
def packed(records: list[dict]) -> str:
    return json.dumps({"type": MARK, "cards": records}, ensure_ascii=False)


# Read cards from the clipboard, or None when something else is there.
def unpacked(text: str) -> list[dict] | None:
    if MARK not in text[:60]:
        return None
    try:
        cards = json.loads(text)["cards"]
    except (ValueError, KeyError, TypeError, RecursionError):
        return None
    return [one for one in cards if isinstance(one, dict)] if isinstance(cards, list) else None
