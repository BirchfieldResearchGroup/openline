"""Wind each installed rod set round the solved conductor, at its own stations."""

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import replace

from openline.structures.components import Owner
from openline.structures.geometry import Point
from openline.structures.solids import Tube
from openline.units import Length, m

from ._model import Item, SpanWire


def wrap(parts: tuple[Item, ...], wires: tuple[SpanWire, ...], height: Length) -> Iterator[Item]:
    """Preserve rod clocking and pitch on each side of a level suspension.

    A complete, equally spaced wrap defines its own datum at every station.
    Each rod belongs to a scheduled wire in the installed bundle.
    """
    bundles: dict[tuple[str | None, Length], list[SpanWire]] = defaultdict(list)
    for wire in wires:
        bundles[wire.phase, wire.start.along].append(wire)

    sets: dict[str, list[Tube]] = defaultdict(list)
    targets: dict[str, SpanWire] = {}
    for part in parts:
        if part.owner is not Owner.ARMOUR:
            continue
        rod = part.shape
        if not isinstance(rod, Tube):
            raise ValueError(f"{part.mark} needs a rod path")
        mid = rod.path[len(rod.path) // 2].raised(height)
        choices = bundles[part.phase, mid.along]
        if part.wire is None or not 0 <= part.wire < len(choices):
            raise ValueError(f"{part.mark} has no scheduled wire at its clamp")
        wire = choices[part.wire]
        sets[wire.mark].append(rod)
        targets[part.mark] = wire

    paths: dict[str, list[tuple[Point, Point]]] = {}
    for wire in wires:
        rods = sets[wire.mark]
        if not rods:
            continue
        if len(rods) < 3:
            raise ValueError(f"{wire.mark} needs a complete armour wrap")
        centers = []
        for ring in zip(*(r.path for r in rods), strict=True):
            along = ring[0].along
            if any(p.along != along for p in ring):
                raise ValueError(f"unequal armour stations on {wire.mark}")
            q = wire.at(abs(along - wire.start.along)).raised(-height)
            center = Point(
                sum((p.across for p in ring), m(0)) / len(ring),
                along,
                sum((p.height for p in ring), m(0)) / len(ring),
            )
            radius = ring[0].distance(center)
            if not radius or any(abs(p.distance(center) - radius) > 1e-8 for p in ring):
                raise ValueError(f"{wire.mark} needs a concentric armour wrap")
            centers.append((q, center))
        paths[wire.mark] = centers

    for part in parts:
        if part.owner is not Owner.ARMOUR:
            yield part
            continue
        wire = targets[part.mark]
        rod = part.shape
        assert isinstance(rod, Tube)
        points = []
        for p, (q, c), radius in zip(rod.path, paths[wire.mark], rod.radii, strict=True):
            scale = (wire.radius + radius).si / p.distance(c)
            points.append(
                Point(
                    q.across + (p.across - c.across) * scale,
                    p.along,
                    q.height + (p.height - c.height) * scale,
                )
            )
        yield replace(part, shape=replace(rod, path=tuple(points)))
