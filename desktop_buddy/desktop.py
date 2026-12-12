"""Geometry in Qt logical pixels. Rectangle edges are half-open."""

from dataclasses import dataclass
from math import dist
from random import Random

from .behaviors import WINDOW_HEIGHT, WINDOW_WIDTH


Point = tuple[int, int]


@dataclass(frozen=True)
class Area:
    x: int
    y: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    def fit(self, point: Point) -> Point:
        x, y = point
        return (
            max(self.x, min(x, self.right - WINDOW_WIDTH)),
            max(self.y, min(y, self.bottom - WINDOW_HEIGHT)),
        )


class Desktop:
    def __init__(self, areas: list[Area]):
        usable = [a for a in areas if a.width >= WINDOW_WIDTH and a.height >= WINDOW_HEIGHT]
        self.areas = usable or areas

    def closest(self, point: Point) -> Area:
        return min(self.areas, key=lambda area: dist(point, area.fit(point)))

    def _covers(self, left: int, top: int, right: int, bottom: int) -> bool:
        # Split at monitor edges. Each resulting tile must be covered in full.
        xs = sorted({left, right} | {
            edge for a in self.areas for edge in (a.x, a.right) if left < edge < right
        })
        ys = sorted({top, bottom} | {
            edge for a in self.areas for edge in (a.y, a.bottom) if top < edge < bottom
        })
        return all(
            any(a.x <= x0 and x1 <= a.right and a.y <= y0 and y1 <= a.bottom for a in self.areas)
            for x0, x1 in zip(xs, xs[1:])
            for y0, y1 in zip(ys, ys[1:])
        )

    def destination(self, start: Point, distance: int, rng: Random) -> Point:
        area = self.closest(start)
        x, y = start
        if rng.random() < 0.32:
            crossings = []
            for other in self.areas:
                if other == area:
                    continue
                end = other.fit(start)
                ex, ey = end
                if (ex == x or ey == y) and 0 < dist(start, end) <= distance:
                    if self._covers(
                        min(x, ex), min(y, ey),
                        max(x, ex) + WINDOW_WIDTH, max(y, ey) + WINDOW_HEIGHT,
                    ):
                        crossings.append(end)
            if crossings:
                return rng.choice(crossings)

        # Pick the first of several random strides with enough visible movement.
        best = start
        for _ in range(8):
            dx = rng.choice((-1, 1)) * rng.randint(max(1, distance // 2), distance)
            dy = rng.randint(-distance // 2, distance // 2)
            end = area.fit((x + dx, y + dy))
            if dist(start, end) >= distance * 0.36:
                return end
            if dist(start, end) > dist(start, best):
                best = end
        return best

    def jump(self, start: Point, direction: int, rng: Random) -> tuple[Point, int]:
        area = self.closest(start)
        x, y = start
        end = area.fit((x + direction * rng.randint(18, 46), y))
        if end == start:
            end = area.fit((x - direction * rng.randint(18, 46), y))
        return end, min(rng.randint(29, 43), max(0, y - area.y))
