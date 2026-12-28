# Flying through the whole hypergraph: the eye, what it sees, and what a click meets. It knows shapes, but no window.

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

from hypergraph_library.whole import Whole, folder_and_id
from workspace_shell_dpg.drawing import ARROW, BRIGHT, DIM, GROUND, SELECTED, STYLES, Ball, Color, Line, Words
from workspace_shell_dpg.text_layout import shorten, text_width

# How strongly things grow when they come nearer: 1 would be an eye that sees a quarter of the whole around.
LENS = 1.1
# Nearer than this nothing is drawn.
NEAREST = 0.05
# How big a thing and a knot are, in space, and at least on the screen.
BALL, KNOT, SMALLEST = 0.16, 0.07, 1.6
# So many names are shown at a time, because more would only cover each other.
MOST_NAMES = 60
NAME_SIZE, WIDEST_NAME = 13.0, 170.0
# A pointer that moved less than this while pressed did not drag.
STILL = 4.0
# How long flying to a thing takes, in seconds.
FLIGHT_TIME = 0.6
# Knots of groups, and things without a kind of their own.
GROUP_KNOT: Color = (214, 184, 92, 255)
OTHER: Color = (150, 156, 172, 255)
# How bright the farthest things still are, and those that have nothing to do with the chosen one.
FARTHEST, ASIDE = 0.3, 0.16


@dataclass
class Eye:
    # Looks at a point from some distance. Around and tilt say from which side.
    middle: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    far: float = 10.0
    around: float = 0.0
    tilt: float = 0.0

    # Give the directions to the right, up and forward, as the eye sees them.
    def axes(self) -> tuple[tuple[float, float, float], ...]:
        sin_a, cos_a, sin_t, cos_t = math.sin(self.around), math.cos(self.around), math.sin(self.tilt), math.cos(self.tilt)
        return (cos_a, 0.0, -sin_a), (-sin_a * sin_t, cos_t, -cos_a * sin_t), (-sin_a * cos_t, -sin_t, -cos_a * cos_t)

    # Say where the eye is.
    def place(self) -> tuple[float, ...]:
        return tuple(at - way * self.far for at, way in zip(self.middle, self.axes()[2]))

    # Say where a point appears on the screen, and how far in front of the eye it is.
    def see(self, point: Sequence[float], width: float, height: float) -> tuple[float, float, float]:
        right, up, forward = self.axes()
        away = [one - at for one, at in zip(point, self.place())]
        across, high, depth = (sum(a * b for a, b in zip(away, way)) for way in (right, up, forward))
        scale = LENS * min(width, height) / max(depth, NEAREST)
        return width / 2 + across * scale, height / 2 - high * scale, depth

    # Turn everything around the middle. It never turns over.
    def turn(self, around: float, tilt: float) -> None:
        self.around = (self.around + around) % (2 * math.pi)
        self.tilt = max(-1.5, min(1.5, self.tilt + tilt))

    # Move the middle, and the eye with it.
    def go(self, right: float, up: float, forward: float) -> None:
        for way, much in zip(self.axes(), (right, up, forward)):
            self.middle = [at + one * much for at, one in zip(self.middle, way)]


class Flight:
    # Everything that is flown through, and the eye that flies.
    def __init__(self, colours: Mapping[str, Color] | None = None):
        self.eye = Eye()
        # Kinds of relations with a colour of their own, by their word.
        self._colours = colours or {}
        self.whole: Whole | None = None
        self.places: dict[str, tuple[float, ...]] = {}
        self._left_out = 0
        self._lines: list[tuple[str, str, str]] = []
        self._joins: dict[str, list[str]] = {}
        self.chosen: str | None = None
        # What was drawn last: where, how big, how far away, and what it is.
        self.seen: list[tuple[float, float, float, float, str]] = []
        self._pressed: tuple[float, float] | None = None
        self._last = (0.0, 0.0)
        self._sliding = self._dragged = False
        # Where the eye is flying to: from where, to where, and how much of the way is done.
        self._way: tuple[list[float], float, list[float], float, float] | None = None
        self._height = 600.0

    # Take in what there is and where it lies. The eye stays where it is.
    def show(self, whole: Whole, places: Mapping[str, Sequence[float]], left_out: int) -> None:
        self.whole, self._left_out = whole, left_out
        self.places = {name: tuple(place) for name, place in places.items()}
        self._lines, joins = [], defaultdict(list)
        for name, edge in whole.edges.items():
            ends = [end for end in edge.ends if end in self.places]
            for end in ends:
                joins[end].append(name)
            if name in self.places:
                self._lines += [(name, end, name) for end in ends]
            elif len(ends) == 2:
                self._lines.append((*ends, name))
        self._joins = dict(joins)
        if self.chosen not in self.places:
            self.chosen = None

    # What is joined with the chosen thing, itself and the relations between them.
    @property
    def beside(self) -> set[str]:
        if self.chosen is None or self.whole is None:
            return set()
        edges = {*self._joins.get(self.chosen, ()), *([self.chosen] if self.chosen in self.whole.edges else [])}
        return {self.chosen, *edges, *(end for name in edges for end in self.whole.edges[name].ends)}

    # ---- moving ----

    # Go back so far that everything is in sight.
    def see_all(self, width: float, height: float) -> None:
        self._way = None
        if not self.places:
            return
        middle = [(min(axis) + max(axis)) / 2 for axis in zip(*self.places.values())]
        right, up, forward = self.eye.axes()
        lens, far = LENS * min(width, height), 1.5
        for place in self.places.values():
            away = [one - at for one, at in zip(place, middle)]
            across, high, deep = (sum(a * b for a, b in zip(away, way)) for way in (right, up, forward))
            # So far away it is still inside the picture, with some room at the border for names.
            far = max(far, abs(across) * lens / (width * 0.42) - deep, abs(high) * lens / (height * 0.45) - deep)
        self.eye.middle, self.eye.far = middle, far

    # A button went down. The second kind of dragging pushes everything sideways.
    def press(self, x: float, y: float, slide: bool = False) -> None:
        self._pressed, self._last, self._sliding, self._dragged = (x, y), (x, y), slide, False

    # The pointer moved. Say whether the picture changed.
    def move(self, x: float, y: float) -> bool:
        if self._pressed is None:
            return False
        if not self._dragged and math.dist(self._pressed, (x, y)) < STILL:
            return False
        self._dragged, self._way = True, None
        dx, dy = x - self._last[0], y - self._last[1]
        self._last = (x, y)
        if self._sliding:
            # What is in the middle stays under the pointer.
            step = self.eye.far / (LENS * self._height)
            self.eye.go(-dx * step, dy * step, 0.0)
        else:
            self.eye.turn(-dx * 0.006, dy * 0.006)
        return True

    # The button went up. Without a drag it was a click, and chooses what is there.
    def release(self, x: float, y: float) -> None:
        if self._pressed is not None and not self._dragged and not self._sliding:
            self.chosen = self.at(x, y)
        self._pressed = None

    # The wheel brings everything nearer or takes it farther away.
    def wheel(self, nearer: bool) -> None:
        self._way = None
        self.eye.far = max(0.3, min(5000.0, self.eye.far * (0.87 if nearer else 1.15)))

    # Fly for a moment in some directions. Far from everything it goes faster.
    def fly(self, ways: Collection[str], seconds: float) -> None:
        self._way = None
        step = max(1.0, self.eye.far * 0.9) * min(seconds, 0.2)
        right, up, forward = (step * ((one in ways) - (other in ways)) for one, other in (("right", "left"), ("up", "down"), ("forward", "back")))
        self.eye.go(right, up, forward)

    # Choose a thing and fly there.
    def look_at(self, name: str) -> None:
        if name in self.places:
            self.chosen = name
            self._way = (list(self.eye.middle), self.eye.far, list(self.places[name]), min(self.eye.far, 6.0), 0.0)

    # Let time pass. Say whether the eye is flying by itself.
    def tick(self, seconds: float) -> bool:
        if self._way is None:
            return False
        middle, far, goal, near, done = self._way
        done = min(1.0, done + seconds / FLIGHT_TIME)
        # Softly away and softly there.
        share = done * done * (3 - 2 * done)
        self.eye.middle = [one + (other - one) * share for one, other in zip(middle, goal)]
        self.eye.far = far + (near - far) * share
        self._way = (middle, far, goal, near, done) if done < 1.0 else None
        return True

    # ---- seeing ----

    # Say what is under a point of the last picture: the nearest thing there, with a little room around small ones.
    def at(self, x: float, y: float) -> str | None:
        met = [(depth, name) for left, top, size, depth, name in self.seen if math.hypot(x - left, y - top) <= max(size, 6.0)]
        return min(met)[1] if met else None

    # Choose the colour of a thing or of the knot of a relation.
    def _colour(self, name: str) -> Color:
        edge = self.whole.edges.get(name)
        if edge is not None:
            return GROUP_KNOT if edge.kind != "relation" else self._colours.get(" ".join(edge.label.split()).casefold(), ARROW)
        kind = self.whole.things[name].kind if name in self.whole.things else ""
        return STYLES[kind][1] if kind in STYLES else OTHER

    # Draw all of it: lines first, then things from far to near, then names.
    def draw(self, width: float, height: float) -> list:
        self._height, self.seen = min(width, height), []
        if self.whole is None or not self.places:
            return []
        right, up, forward = self.eye.axes()
        eye, scale = self.eye.place(), LENS * min(width, height)
        # Every point as the eye sees it: across, high, deep. Written out, because it is done for all of them in every picture.
        turned = {}
        for name, (x, y, z) in self.places.items():
            x, y, z = x - eye[0], y - eye[1], z - eye[2]
            turned[name] = (x * right[0] + y * right[1] + z * right[2], x * up[0] + y * up[1] + z * up[2], x * forward[0] + y * forward[1] + z * forward[2])
        depths = [max(depth, NEAREST) for _across, _high, depth in turned.values()]
        near, span = min(depths), max(max(depths) - min(depths), 2.0)
        beside = self.beside

        # Mix a colour with the ground, the farther away the more.
        def faded(colour: Color, depth: float, bright: bool) -> Color:
            share = (1.0 - (1.0 - FARTHEST) * max(0.0, min(1.0, (depth - near) / span))) * (1.0 if bright else ASIDE)
            return (*(int(ground + (one - ground) * share) for one, ground in zip(colour[:3], GROUND)), 255)

        # Say where a turned point is on the screen.
        def flat(point: tuple[float, float, float]) -> tuple[float, float]:
            return width / 2 + point[0] * scale / point[2], height / 2 - point[1] * scale / point[2]

        shapes: list = []
        lines = []
        for one, other, edge in self._lines:
            a, b = turned[one], turned[other]
            if a[2] < NEAREST and b[2] < NEAREST:
                continue
            # What comes from behind the eye begins just before it.
            if a[2] < NEAREST or b[2] < NEAREST:
                a, b = (a, b) if a[2] < b[2] else (b, a)
                share = (NEAREST - a[2]) / (b[2] - a[2])
                a = tuple(p + (q - p) * share for p, q in zip(a, b))
            cut = _cut(*flat(a), *flat(b), width, height)
            if cut is not None:
                lines.append(((a[2] + b[2]) / 2, edge, cut))
        lines.sort(reverse=True)
        for depth, edge, cut in lines:
            bright = not beside or (edge in beside and self.chosen is not None)
            shapes.append(Line(*cut, faded(self._colour(edge), depth, bright), 2.0 if beside and bright else 1.0))
        for name, point in turned.items():
            if point[2] < NEAREST:
                continue
            x, y = flat(point)
            size = max(SMALLEST, (KNOT if name in self.whole.edges else BALL) * scale / point[2])
            # Very near things would only be a wall.
            if size < height and -size < x < width + size and -size < y < height + size:
                self.seen.append((x, y, size, point[2], name))
        self.seen.sort(key=lambda one: -one[3])
        for x, y, size, depth, name in self.seen:
            bright = not beside or name in beside
            shapes.append(Ball(x, y, size, faded(self._colour(name), depth, bright), SELECTED if name == self.chosen else None))
        return shapes + self._names(beside, lines, width, height, faded)

    # Write names beside things: the chosen one and its neighbours first, then the nearest, and none over another.
    def _names(self, beside: set[str], lines: list, width: float, height: float, faded) -> list[Words]:
        wanted = [(name != self.chosen, name not in beside, depth, x + size + 4, y - NAME_SIZE * 0.7, name) for x, y, size, depth, name in self.seen]
        if beside:
            # Relations without a knot have their word in the middle of their line.
            wanted = [one for one in wanted if not one[1]]
            wanted += [(True, False, depth, (x1 + x2) / 2, (y1 + y2) / 2, edge) for depth, edge, (x1, y1, x2, y2) in lines if edge in beside and edge not in self.places]
        taken: dict[tuple[int, int], list[tuple[float, float, float, float]]] = defaultdict(list)
        found: list[Words] = []
        for not_chosen, _aside, depth, x, y, name in sorted(wanted):
            if len(found) == MOST_NAMES:
                break
            words = shorten(" ".join(self.whole.name_of(name).split()), WIDEST_NAME, NAME_SIZE)
            box = (x, y, x + text_width(words, NAME_SIZE), y + NAME_SIZE * 1.3)
            if not words or box[0] > width or box[2] < 0 or box[1] > height or box[3] < 0:
                continue
            # Only what lies in the same squares can cover it.
            squares = [(across, high) for across in range(int(box[0] // 200), int(box[2] // 200) + 1) for high in range(int(box[1] // 200), int(box[3] // 200) + 1)]
            if any(box[0] < other[2] and other[0] < box[2] and box[1] < other[3] and other[1] < box[3] for square in squares for other in taken[square]):
                continue
            for square in squares:
                taken[square].append(box)
            colour = SELECTED if not not_chosen else ARROW if name in self.whole.edges and beside else BRIGHT if beside else DIM
            found.append(Words(x, y, words, NAME_SIZE, faded(colour, depth, True) if not beside else colour))
        return found

    # ---- telling ----

    # Say what is seen, or what is chosen.
    def status(self) -> str:
        if self.whole is None:
            return "3D · Arranging everything…"
        if not self.places:
            return "3D · No relations here or in the folders below yet. Esc leads back."
        if self.chosen is not None:
            edge = self.whole.edges.get(self.chosen)
            count = len(self._joins.get(self.chosen, ()))
            what = ("group" if edge.kind != "relation" else "relation") if edge is not None else self.whole.things[self.chosen].kind or "thing"
            way = folder_and_id(self.chosen)[0]
            joined = f"joins {len(edge.ends)}" if edge is not None else f"in {count} relation{'s' if count != 1 else ''}"
            where = f" · in {way}/" if way != "." else ""
            return f"3D · {self.whole.name_of(self.chosen)} · {what} · {joined}{where} · double-click goes there"
        things, edges = len(self.whole.things), len(self.whole.edges)
        more = f" · {self._left_out} left out, joined least" if self._left_out else ""
        return f"3D · {things} thing{'s' if things != 1 else ''} · {edges} relation{'s' if edges != 1 else ''}{more} · drag turns, W A S D flies, Esc leads back"

    # List everything that can be flown to, as (what is shown, its id).
    def entries(self) -> list[tuple[str, str]]:
        found = []
        for name in self.places:
            way = folder_and_id(name)[0]
            found.append((" ".join(self.whole.name_of(name).split()) + (f"   ({way}/)" if way != "." else ""), name))
        return sorted(found, key=lambda one: one[0].casefold())


# Cut a line to the picture, or give None when it is all outside.
def _cut(x1: float, y1: float, x2: float, y2: float, width: float, height: float) -> tuple[float, float, float, float] | None:
    begin, end, dx, dy = 0.0, 1.0, x2 - x1, y2 - y1
    for way, room in ((-dx, x1), (dx, width - x1), (-dy, y1), (dy, height - y1)):
        if way == 0:
            if room < 0:
                return None
            continue
        share = room / way
        if way < 0:
            begin = max(begin, share)
        else:
            end = min(end, share)
    return (x1 + dx * begin, y1 + dy * begin, x1 + dx * end, y1 + dy * end) if begin < end else None
