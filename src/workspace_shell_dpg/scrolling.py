# Where one is inside the contents of a card that scrolls. This belongs to the window and is not saved.

from __future__ import annotations

from dataclasses import dataclass

Rect = tuple[float, float, float, float]

# One notch of the wheel goes so far, in the units of the card's contents.
NOTCH = 48.0
# How thick a bar is, and how short its handle may get, on the screen.
BAR, SHORTEST = 10.0, 24.0


@dataclass
class Scrolled:
    # How far the contents are moved, how big they are, and how much of them is seen.
    x: float = 0.0
    y: float = 0.0
    full: tuple[float, float] = (0.0, 0.0)
    seen: tuple[float, float] = (0.0, 0.0)
    # The tracks of the bars on the screen, across and down, or None where everything is seen.
    tracks: tuple[Rect | None, Rect | None] = (None, None)

    # Note how big everything is, and stay inside.
    def settle(self, full: tuple[float, float], seen: tuple[float, float]) -> None:
        self.full, self.seen = full, seen
        self.go(0.0, 0.0)

    # Go on by some distance, but not over an end.
    def go(self, dx: float, dy: float) -> None:
        self.x = max(0.0, min(self.full[0] - self.seen[0], self.x + dx))
        self.y = max(0.0, min(self.full[1] - self.seen[1], self.y + dy))

    # Give the handles of the bars on the screen, across and down.
    @property
    def bars(self) -> tuple[Rect | None, Rect | None]:
        found = []
        for way, (track, now) in enumerate(zip(self.tracks, (self.x, self.y))):
            if track is None:
                found.append(None)
                continue
            long = track[way + 2] - track[way]
            size = min(long, max(SHORTEST, long * self.seen[way] / self.full[way]))
            start = track[way] + (long - size) * now / (self.full[way] - self.seen[way])
            found.append((start, track[1], start + size, track[3]) if way == 0 else (track[0], start, track[2], start + size))
        return found[0], found[1]

    # Say which bar lies at a point of the screen: 0 across, 1 down, or None.
    def bar_at(self, x: float, y: float) -> int | None:
        return next((way for way, track in enumerate(self.tracks) if track is not None and track[0] <= x <= track[2] and track[1] <= y <= track[3]), None)

    # Move the contents as a bar is dragged by some distance on the screen.
    def drag(self, way: int, by: float) -> None:
        track, bar = self.tracks[way], self.bars[way]
        if track is None or bar is None:
            return
        free = (track[way + 2] - track[way]) - (bar[way + 2] - bar[way])
        part = by / free * (self.full[way] - self.seen[way]) if free > 0 else 0.0
        self.go(part, 0.0) if way == 0 else self.go(0.0, part)
