"""Structural framing in the coordinate system of its drawing."""

import math
from collections.abc import Iterator
from itertools import pairwise
from typing import Any

from openline.materials import Steel
from openline.structures import Frame, LowestPhase, Pole, PoleTop, Structure, Tower
from openline.structures.components import Owner
from openline.structures.geometry import Face, Point, TransversePoint
from openline.structures.members import Beam, Davit, Truss
from openline.structures.panels import Bracing, Edge, Panel, PanelRun
from openline.structures.schedule import Schedule
from openline.structures.solids import Prism, Tube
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


def sections(member: Beam[Any]) -> Iterator[tuple[Prism | Segment, Segment]]:
    """Position each section with depth upright, when the individual axes are known."""
    if member.count > 1 and member.spacing is None:
        axis = Segment(member.start, member.end)
        yield axis, axis
        return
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

    def center(p: Point, offset: Length) -> Point:
        return Point(p.across - offset * y, p.along + offset * x, p.height)

    for j in range(member.count):
        w = (member.spacing or m(0)) * (j - (member.count - 1) / 2)
        left = w - member.section.width / 2
        yield Prism(face(a, left), face(b, left)), Segment(center(a, w), center(b, w))


type _Framed = Frame[Any, Any] | Pole[Any, Any]


def _lowest(structure: _Framed, top: Point) -> Length:
    """Lowest documented level on this pole. A framing drawing sets no grade."""
    levels = [top.height]
    if isinstance(structure, Pole):
        levels.extend(s.point.height for s in structure.phases)
    for member in (*structure.crossarms, *structure.braces):
        if isinstance(member, Davit):
            levels.append(member.height - member.minimum_rise)
            continue
        a, b = member.start, member.end
        if a.along != top.along or b.along != top.along:
            continue
        if a.across == b.across:
            if a.across == top.across:
                levels.extend((a.height, b.height))
            continue
        t = (top.across - a.across).si / (b.across - a.across).si
        if 0 <= t <= 1:
            levels.append(between(a, b, t).height)
    return min(levels)


def shafts(structure: _Framed, height: Length | None) -> Iterator[Item]:
    """Pole outlines and upright axes, limited to the known portion of each pole."""
    if isinstance(structure, Frame):
        tops = structure.poles
    elif isinstance(structure.datum, PoleTop):
        tops = (Point(m(0), m(0), m(0)),)
    elif isinstance(structure.datum, LowestPhase) and structure.phases:
        # Only the range between post levels is documented in this elevation.
        levels = [s.point.height for s in structure.phases]
        if height is not None:
            levels.append(-height)
        if min(levels) < max(levels):
            yield Item(
                mark="pole/1",
                name="pole axis",
                group="Poles",
                shape=Segment(Point(m(0), m(0), min(levels)), Point(m(0), m(0), max(levels))),
                face=Face.TRANSVERSE,
                owner=Owner.TOWER,
                material=structure.material,
            )
        return
    else:
        return
    profile = structure.profile if isinstance(structure, Pole) else None
    for i, top in enumerate(tops, 1):
        mark = f"pole/{i}"
        if profile and (height is None or height.si > 0):
            depth = profile.depth if height is None else min(height, profile.depth)
            lower = top.raised(-depth)
            yield Item(
                mark=mark,
                name="pole",
                group="Poles",
                shape=Tube((top, lower), (profile.radius(m(0)), profile.radius(depth)), False, ""),
                axis=Segment(top, lower),
                owner=Owner.TOWER,
                material=structure.material,
            )
            # A taller installation still defines an axis below the last measurement.
            if height is None or height <= depth:
                continue
            top = lower
        bottom = -height if height is not None else _lowest(structure, top)
        foot = Point(top.across, top.along, bottom)
        yield Item(
            mark=mark,
            name="pole" if top.height > bottom else "pole top",
            group="Poles",
            shape=Segment(foot, top) if top.height > bottom else top,
            owner=Owner.TOWER,
            material=structure.material,
        )


def davit_axis(pole: Pole[Any, Any], arm: Davit, radius: Length) -> Segment:
    """Schematic minimum-rise axis, with reach measured at suspension level."""
    side = 1 if arm.reach.si > 0 else -1
    root = arm.height - arm.minimum_rise
    root_radius = radius
    if pole.profile and 0 <= -root.si <= pole.profile.depth.si:
        root_radius = pole.profile.radius(-root)
    return Segment(
        Point(root_radius * side, m(0), root),
        Point(radius * side + arm.reach, m(0), arm.height),
    )


def _poles(structure: _Framed, height: Length | None) -> Iterator[Item]:
    yield from shafts(structure, height)
    radii = structure.davit_radii if isinstance(structure, Pole) else {}
    for i, member in enumerate((*structure.crossarms, *structure.braces), 1):
        if isinstance(member, Beam):
            for j, (solid, axis) in enumerate(sections(member), 1):
                yield Item(
                    mark=f"beam/{i}/{j}" if isinstance(solid, Prism) else f"beam/{i}",
                    name="beam",
                    group="Framing",
                    shape=solid,
                    axis=axis,
                    face=member.face,
                    material=member.material,
                    owner=Owner.TOWER,
                )
            continue
        if isinstance(member, Davit):
            if not isinstance(structure, Pole) or member not in radii:
                continue
            axis = davit_axis(structure, member, radii[member])
            name = "davit"
        else:
            axis = Segment(member.start, member.end)
            name = "brace"
        yield Item(
            mark=f"frame/{i}",
            name=name,
            group="Framing",
            shape=axis,
            face=None if isinstance(member, Davit) else member.face,
            owner=Owner.TOWER,
            material=Steel if isinstance(member, Davit) else None,
        )


def _heels(tower: Tower[Any], height: Length | None) -> Iterator[Item]:
    """Locate a dimensioned footprint when the legs are known in elevation only."""
    if any(
        isinstance(leg.construction, Schedule) or leg.construction.face is None
        for leg in tower.legs
    ):
        return
    if height is None and len(tower.bases) == 1:
        base = tower.bases[0]
    else:
        level = height if height is not None else m(0)
        matches = [b for b in tower.bases if b.height == level]
        if len(matches) != 1:
            return
        base = matches[0]
    for i, p in enumerate(base.heels, 1):
        yield Item(mark=f"heel/{i}", name="heel", group="Bases", shape=p)


def framing(structure: Structure[Any], height: Length | None = None) -> Iterator[Item]:
    """The actual cut faces where known, and schematic axes elsewhere."""
    schedules = structure.schedules
    for built in schedules:
        for piece in built.pieces:
            yield Item(
                mark=piece.mark,
                name=piece.role.value,
                group=built.group,
                shape=piece.solid,
                axis=Segment(piece.start, piece.end),
                material=built.material,
                owner=Owner.TOWER,
            )
    if not schedules:
        if isinstance(structure, (Pole, Frame)):
            yield from _poles(structure, height)
        elif isinstance(structure, Tower):
            yield from _heels(structure, height)
    if not schedules or any(isinstance(p.construction, Schedule) for p in structure.parts):
        yield from _outline(structure)
    for k, support in enumerate(structure.supports, 1):
        yield Item(
            mark=f"support/{k}",
            name=str(support.wire),
            group="Supports",
            shape=point(support.point),
            face=Face.TRANSVERSE
            if not schedules and isinstance(support.point, TransversePoint)
            else None,
        )


def _outline(structure: Structure[Any]) -> Iterator[Item]:
    for i, part in enumerate(structure.parts, 1):
        built = part.construction
        if isinstance(built, Schedule):
            continue
        group = type(part).__name__
        if isinstance(built, Truss):
            for j, bar in enumerate(built.bars, 1):
                yield Item(
                    mark=f"bar/{i}/{j}",
                    name=bar.role.name.lower(),
                    group=group,
                    shape=Segment(bar.start, bar.end),
                    face=bar.face or built.face,
                    material=built.material,
                    owner=Owner.TOWER,
                )
        else:
            for j, segment in enumerate(outline(built), 1):
                yield Item(
                    mark=f"panel/{i}/{j}",
                    name="panel",
                    group=group,
                    shape=segment,
                    face=built.face,
                    owner=Owner.TOWER,
                )
