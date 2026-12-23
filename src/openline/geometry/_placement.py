"""Rigid translations from drawing coordinates to an installation."""

from collections.abc import Callable
from dataclasses import dataclass, replace

from openline.structures.geometry import Point
from openline.structures.schedule import Prism, Solid, Tube
from openline.units import Length, m

from ._model import Item, Segment


@dataclass(frozen=True, slots=True)
class Placement:
    across: Length
    along: Length
    up: Length

    @classmethod
    def between(cls, a: Point, b: Point) -> "Placement":
        return cls(b.across - a.across, b.along - a.along, b.height - a.height)

    def point(self, p: Point) -> Point:
        return Point(p.across + self.across, p.along + self.along, p.height + self.up)

    def segment(self, axis: Segment) -> Segment:
        return Segment(self.point(axis.start), self.point(axis.end))

    def shape(self, shape: Solid | Segment | Point) -> Solid | Segment | Point:
        if not (self.across.si or self.along.si or self.up.si):
            return shape
        return transform(shape, self.point)


def transform(
    shape: Solid | Segment | Point, point: Callable[[Point], Point]
) -> Solid | Segment | Point:
    """Apply one rigid motion to all defining points, preserving section properties."""
    if isinstance(shape, Point):
        return point(shape)
    if isinstance(shape, Prism):
        return Prism(tuple(map(point, shape.first)), tuple(map(point, shape.last)))
    if isinstance(shape, Tube):
        return replace(shape, path=tuple(map(point, shape.path)))
    return replace(shape, start=point(shape.start), end=point(shape.end))


def installed(items: tuple[Item, ...], station: Length, height: Length) -> tuple[Item, ...]:
    place = Placement(m(0), station, height)
    return tuple(
        replace(
            item,
            shape=place.shape(item.shape),
            axis=place.segment(item.axis) if item.axis is not None else None,
            anchor=place.point(item.anchor) if item.anchor is not None else None,
            station=station,
        )
        for item in items
    )
