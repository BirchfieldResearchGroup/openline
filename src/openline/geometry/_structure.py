"""Structural framing in the coordinate system of its drawing."""

import math
from collections.abc import Iterator
from itertools import pairwise
from typing import Any

from openline.structures import Frame, Pole, PoleTop, Structure
from openline.structures.geometry import Face, Point, TransversePoint
from openline.structures.members import Beam, Davit, Truss
from openline.structures.panels import Bracing, Edge, Panel, PanelRun
from openline.structures.schedule import Owner, Prism, Schedule
from openline.units import Length, m

from ._model import Item, Segment


def point(p: Point | TransversePoint) -> Point:
    """Project front-only points onto the datum plane for schematic linework."""
    return p if isinstance(p, Point) else Point(p.across, m(0), p.height)


def between(a: Point, b: Point, fraction: float) -> Point:
    return Point(
        a.across + (b.across - a.across) * fraction,
        a.along + (b.along - a.along) * fraction,
        a.height + (b.height - a.height) * fraction,
    )


def panel(start: Edge, given: Panel, face: Face) -> Iterator[Segment]:
    """Chords, ties and braces in the specified elevation. Crossings imply no joint."""
    a, b, c, d = start.start, start.end, given.edge.start, given.edge.end
    edges = [(a, b), (c, d), (a, c), (b, d)]
    for i in range(given.bays):
        lo, hi = i / given.bays, (i + 1) / given.bays
        p, q, r, s = between(a, c, lo), between(b, d, lo), between(a, c, hi), between(b, d, hi)
        match given.bracing:
            case Bracing.CROSS:
                edges.extend(((p, q), (r, s), (p, s), (q, r)))
            case Bracing.PRATT:
                edges.extend(((p, q), (r, s), (q, r)))
            case Bracing.WARREN:
                edges.append((p, s) if i % 2 == 0 else (q, r))
            case Bracing.DIAMOND:
                left = between(p, q, 0.5)
                corners = (left, between(q, s, 0.5), between(r, s, 0.5), between(p, r, 0.5), left)
                edges.extend(pairwise(corners))
            case Bracing.OPEN:
                pass
    for u, v in edges:
        if face is Face.TRANSVERSE:
            u, v = point(u.transverse), point(v.transverse)
        else:
            u, v = Point(m(0), u.along, u.height), Point(m(0), v.along, v.height)
        if u != v:
            yield Segment(u, v)


def outline(run: PanelRun) -> Iterator[Segment]:
    start = run.start
    seen = set()
    for part in run.panels:
        for segment in panel(start, part, run.face):
            edge = frozenset((segment.start, segment.end))
            if edge not in seen:
                yield segment
                seen.add(edge)
        start = part.edge


def _beams(member: Beam[Any]) -> Iterator[Prism]:
    """Rectangular sections perpendicular to the beam axis, with depth upright.

    Side-by-side beams share one centerline in the catalog. Show their sections
    adjacent, with no allowance for an unspecified gap at the pole.
    """
    a, b = member.start, member.end
    dx, dy, dz = (b.across - a.across).si, (b.along - a.along).si, (b.height - a.height).si
    run, length = math.hypot(dx, dy), a.distance(b)
    x, y = (dx / run, dy / run) if run else (1.0, 0.0)

    def face(p: Point, left: Length) -> tuple[Point, ...]:
        right = left + member.section.width
        half = member.section.depth / 2
        return tuple(
            Point(
                p.across - w * y - h * (x * dz / length),
                p.along + w * x - h * (y * dz / length),
                p.height + h * (run / length),
            )
            for w, h in ((left, -half), (right, -half), (right, half), (left, half))
        )

    for j in range(member.count):
        left = member.section.width * (j - member.count / 2)
        yield Prism(face(a, left), face(b, left))


def _poles(structure: Frame[Any, Any] | Pole[Any, Any], height: Length | None) -> Iterator[Item]:
    tops = (
        structure.poles
        if isinstance(structure, Frame)
        else ((Point(m(0), m(0), m(0)),) if isinstance(structure.datum, PoleTop) else ())
    )
    for i, top in enumerate(tops, 1):
        mark = f"pole/{i}"
        if height is not None and top.height > -height:
            foot = Point(top.across, top.along, -height)
            yield Item(mark=mark, name="pole", group="Poles", shape=Segment(foot, top))
        else:
            yield Item(mark=mark, name="pole top", group="Poles", shape=top)
    for i, member in enumerate((*structure.crossarms, *structure.braces), 1):
        if isinstance(member, Beam):
            for j, solid in enumerate(_beams(member), 1):
                yield Item(
                    mark=f"beam/{i}/{j}",
                    name="beam",
                    group="Framing",
                    shape=solid,
                    axis=Segment(member.start, member.end),
                    material=member.material,
                    owner=Owner.TOWER,
                )
            continue
        if isinstance(member, Davit):
            if not isinstance(structure, Pole) or member not in structure.davit_radii:
                continue
            offset = structure.davit_radii[member] * (1 if member.reach.si > 0 else -1)
            a = Point(offset, m(0), member.height - member.minimum_rise)
            b = Point(offset + member.reach, m(0), member.height)
            name = "davit"
        else:
            a, b = member.start, member.end
            name = "brace"
        yield Item(mark=f"frame/{i}", name=name, group="Framing", shape=Segment(a, b))


def framing(structure: Structure[Any], height: Length | None = None) -> Iterator[Item]:
    """The actual cut faces where known, and schematic axes elsewhere."""
    if isinstance(structure, (Pole, Frame)):
        yield from _poles(structure, height)
    for i, part in enumerate(structure.parts, 1):
        built = part.construction
        if isinstance(built, Schedule):
            for piece in built.pieces:
                yield Item(
                    mark=piece.mark,
                    name=piece.role,
                    group=built.group,
                    shape=piece.solid,
                    axis=Segment(piece.start, piece.end),
                    material=built.material,
                    owner=Owner.TOWER,
                )
            continue
        group = type(part).__name__
        if isinstance(built, Truss):
            for j, bar in enumerate(built.bars, 1):
                yield Item(
                    mark=f"bar/{i}/{j}",
                    name=bar.role.name.lower(),
                    group=group,
                    shape=Segment(bar.start, bar.end),
                    face=built.face,
                    material=built.material,
                    owner=Owner.TOWER,
                )
        else:
            for j, segment in enumerate(outline(built), 1):
                yield Item(
                    mark=f"panel/{i}/{j}", name="panel", group=group, shape=segment, face=built.face
                )
    for k, support in enumerate(structure.supports, 1):
        yield Item(
            mark=f"support/{k}",
            name=str(support.wire),
            group="Supports",
            shape=point(support.point),
            face=Face.TRANSVERSE if isinstance(support.point, TransversePoint) else None,
        )
