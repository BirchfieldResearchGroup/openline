"""Schematic front and side elevations, drawn at a common scale.

These are working lines. They can show an outline documented in a single face
without assuming the depth needed to project it into a spatial drawing.
"""

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from html import escape
from itertools import pairwise
from typing import Any, NamedTuple

from openline.geometry import Segment as Axis
from openline.geometry.framing import davit_axis, outline, sections, shafts
from openline.geometry.installation import mountings
from openline.hardware import DiscString, InsulatorString, Yoke
from openline.lines import Line
from openline.structures import Frame, Ground, Pole, Structure, Tower
from openline.structures.geometry import Face, Point, TransversePoint, apart
from openline.structures.members import Bar, Beam, Davit, Truss
from openline.structures.panels import PanelRun
from openline.structures.schedule import Schedule
from openline.structures.solids import Prism, Tube
from openline.structures.supports import Hold, Support, Wire
from openline.units import Length, ft, m

from ._svg import XY, dimension, number

type Segment = tuple[XY, XY]

WIDTH, HEIGHT = 1200.0, 864.0  # drawing units; its container sets its size
MARGIN, GAP, FOOTER = 80.0, 90.0, 140.0


@dataclass(frozen=True, slots=True)
class Bounds:
    """An elevation's extent, in meters, its y downwards."""

    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top


@dataclass(frozen=True, slots=True)
class Anchor:
    """Where it holds a wire: a point its specification's row of that key selects."""

    key: str
    point: XY
    wire: str
    """What it marks: a ``phase`` or ``shield`` wire, or the ``mount`` a phase hangs from."""
    label: str


# A disc's drawn depth, as a share of its pitch: a symbol, as no document gives a disc's profile.
DISC_DEPTH = 0.22


class Disc(NamedTuple):
    """A disc as drawn: an ellipse about its place on its string, in meters."""

    center: XY
    radius: float
    """Half its diameter, across its string."""
    depth: float
    """Half its drawn depth, along its string."""
    turn: float
    """How far its ellipse is turned from level, in degrees."""

    @property
    def corners(self) -> tuple[XY, XY]:
        """The corners of the box it fills."""
        turn = math.radians(self.turn)
        wide = math.hypot(self.radius * math.cos(turn), self.depth * math.sin(turn))
        tall = math.hypot(self.radius * math.sin(turn), self.depth * math.cos(turn))
        x, y = self.center
        return XY(x - wide, y - tall), XY(x + wide, y + tall)


class Linework(NamedTuple):
    """Strings drawn in meters: their lines and their discs."""

    lines: list[Segment]
    discs: list[Disc]


@dataclass(frozen=True, slots=True)
class Dimension:
    """A length of an elevation, drawn ``offset`` beyond its ends."""

    start: XY
    end: XY
    label: str
    offset: float
    vertical: bool = False
    """Force a vertical dimension between features at different reaches."""


@dataclass(frozen=True, slots=True)
class Elevation:
    """One face of a structure: its linework, its anchors, its dimensions and its ground."""

    face: Face
    bounds: Bounds
    path: str
    anchors: tuple[Anchor, ...]
    dimensions: tuple[Dimension, ...]
    ground: float | None = None
    """Nominal ground, its y, where its datum or its legs give one."""
    discs: tuple[Disc, ...] = ()
    """The discs of the strings it draws."""
    conductors: tuple[XY, ...] = ()
    """The conductors it draws, where it draws hardware alone."""

    @property
    def name(self) -> str:
        return "Front" if self.face is Face.TRANSVERSE else "Side"


@dataclass(frozen=True, slots=True)
class Elevations:
    """A structure's or a piece of hardware's elevations, sharing a scale."""

    title: str
    description: str
    views: tuple[Elevation, ...]

    @property
    def dimensioned(self) -> bool:
        return any(view.dimensions for view in self.views)


def seen(given: Point | TransversePoint, face: Face) -> bool:
    """Whether a point lies in an elevation: in the front one always, in the side one where its
    place along the line is known."""
    return face is Face.TRANSVERSE or isinstance(given, Point)


def point(given: Point | TransversePoint, face: Face) -> XY:
    """A point projected across or along the line, its height upwards."""
    if face is Face.TRANSVERSE:
        return XY(given.across.si, -given.height.si)
    assert isinstance(given, Point)
    return XY(given.along.si, -given.height.si)


def between(a: XY, b: XY, fraction: float) -> XY:
    return XY(a.x + (b.x - a.x) * fraction, a.y + (b.y - a.y) * fraction)


def closed(points: tuple[XY, ...]) -> tuple[Segment, ...]:
    return tuple(zip(points, (*points[1:], points[0]), strict=True)) if len(points) > 1 else ()


def paths(lines: Iterable[Segment]) -> str:
    """One stroke for members shared by neighbouring panels."""
    seen_lines = set()
    result = []
    for a, b in lines:
        key = tuple(sorted((tuple(round(v, 6) for v in a), tuple(round(v, 6) for v in b))))
        if key in seen_lines or math.dist(a, b) < 1e-6:
            continue
        seen_lines.add(key)
        result.append(f"M{a.x:z.6g},{a.y:z.6g}L{b.x:z.6g},{b.y:z.6g}")
    return "".join(result)


def beam(member: Beam[Any], face: Face) -> tuple[Segment, ...]:
    """A crossarm's outline, its depth upright; seen end on, its line."""
    if member.face not in (None, face):
        return ()
    if member.spacing is not None:
        edges: list[Segment] = []
        for shape, _ in sections(member):
            assert isinstance(shape, Prism)
            first = tuple(point(p, face) for p in shape.first)
            last = tuple(point(p, face) for p in shape.last)
            edges.extend((*closed(first), *closed(last), *zip(first, last, strict=True)))
        return tuple(edges)
    a, b = point(member.start, face), point(member.end, face)
    length = math.dist(a, b)
    if face is Face.LONGITUDINAL or not length:
        return ((a, b),)
    dx, dy = (b.x - a.x) / length, (b.y - a.y) / length
    half = member.section.depth.si / 2
    return closed(
        tuple(
            XY(p.x - dy * half * sign, p.y + dx * half * sign)
            for p, sign in ((a, 1), (b, 1), (b, -1), (a, -1))
        )
    )


def davit(arm: Davit, face: float, tip: XY) -> tuple[Segment, ...]:
    """Schematic tapered profile from a pole face up to the suspension plate."""
    upper, lower = [], []
    for i in range(9):
        t = i / 8
        x = face + t * (tip.x - face)
        y = tip.y + arm.minimum_rise.si * ((1 - t) ** 2 - 0.09)
        depth = arm.minimum_rise.si * (0.22 - 0.16 * t)
        upper.append(XY(x, y - depth / 2))
        lower.append(XY(x, y + depth / 2))
    return (*closed((*upper, *reversed(lower))), (upper[-1], tip))


def construction(given: PanelRun | Truss[Any] | Schedule, face: Face) -> tuple[Segment, ...]:
    """A part's lines: its outline's panels in their plane, or its bars."""
    if given.face is not None and given.face is not face:
        return ()
    if isinstance(given, PanelRun):
        return tuple((point(edge.start, face), point(edge.end, face)) for edge in outline(given))
    members = given.pieces if isinstance(given, Schedule) else given.bars
    return tuple(
        (point(bar.start, face), point(bar.end, face))
        for bar in members
        if not isinstance(bar, Bar) or bar.face in (None, face)
    )


def hanging(support: Support, string: InsulatorString | None, face: Face) -> Linework:
    """A support's strings in an elevation, each from its mount, or the support's own point,
    to the wire, with its discs where ``string`` gives them: the strings the structure fixes,
    and the line's string, where ``string`` sets where the wire is held."""
    end = support.end(string)
    starts = support.mounts or ((support.point,) if end != support.point else ())
    drawn = Linework([], [])
    ends = support.pins if support.mounts else (end,) * len(starts)
    if support.seat is not None and all(seen(e, face) for e in ends):
        drawn.lines.append((point(ends[0], face), point(ends[1], face)))
    for start, end in zip(starts, ends, strict=True):
        if not (seen(start, face) and seen(end, face)):
            continue
        a, b = point(start, face), point(end, face)
        drawn.lines.append((a, b))
        if isinstance(string, DiscString):
            drawn.discs.extend(discs(string, apart(start, end), a, b))
    return drawn


def strings(structure: Structure[Any], face: Face) -> Linework:
    """The strings the structure fixes, from their mounts to the wire; its drawing gives no
    discs."""
    drawn = Linework([], [])
    for support in structure.supports:
        if support.mounts:
            drawn.lines.extend(hanging(support, None, face).lines)
    return drawn


def discs(string: DiscString, span: float, start: XY, end: XY) -> list[Disc]:
    """A disc string's discs, from the wire up, each an ellipse about its place: its diameter
    across the string, foreshortened as the string leans out of the drawing's plane, and
    ``DISC_DEPTH`` of its pitch deep. ``span`` is the distance from its mount to the wire, in
    meters."""
    spacing = string.pitch
    if string.diameter is None or spacing is None or not span:
        return []
    distance = math.dist(start, end)
    ratio = min(1, distance / span)
    dx, dy = ((end.x - start.x) / distance, (end.y - start.y) / distance) if distance else (1, 0)
    offset = string.fittings.line_end.si if string.fittings else 0.0
    pitch = spacing.si
    radius = string.diameter.si / 2
    depth = math.hypot(radius * math.sqrt(max(0, 1 - ratio**2)), pitch * DISC_DEPTH * ratio)
    turn = math.degrees(math.atan2(dx, -dy))
    return [
        Disc(between(end, start, (offset + (i + 0.5) * pitch) / span), radius, depth, turn)
        for i in range(string.discs)
    ]


def ellipses(given: Iterable[Disc]) -> str:
    """Discs as SVG ellipses, in meters, each hiding the line of its string behind it."""
    return "".join(
        f'<ellipse class="ol-disc" cx="{d.center.x:.6g}" cy="{d.center.y:.6g}"'
        f' rx="{d.radius:.6g}" ry="{d.depth:.6g}"'
        f' transform="rotate({d.turn:.6g} {d.center.x:.6g} {d.center.y:.6g})"/>'
        for d in given
    )


def plate(end: XY, held: Sequence[XY], hangs: bool) -> list[Segment]:
    """A yoke, from a string's end to its conductors: below a hanging string, a plate from the
    end to its top row, a lower conductor hung from the plate's middle where it lies between
    the row's ends, or else from the nearest of the row; at a strain support, a frame through
    its conductors, in their plane."""
    if not hangs:
        x, y = sum(p.x for p in held) / len(held), sum(p.y for p in held) / len(held)
        return list(closed(tuple(sorted(held, key=lambda p: math.atan2(p.y - y, p.x - x)))))
    top = min(p.y for p in held)
    row = [p for p in held if p.y - top < 1e-9]
    left, right = min(row), max(row)
    middle = XY((left.x + right.x) / 2, top)

    def hung_from(p: XY) -> XY:
        nearest = min(row, key=lambda r: abs(r.x - p.x))
        inside = left.x + 1e-9 < p.x < right.x - 1e-9 and abs(nearest.x - p.x) > 1e-9
        return middle if inside else nearest

    lines = [(end, left), (end, right), (left, right)]
    return lines + [(hung_from(p), p) for p in held if p not in row]


def crossarms(structure: Structure[Any]) -> tuple[Beam[Any] | Davit, ...]:
    """A frame's or pole's crossarms; a tower's are parts."""
    return structure.crossarms if isinstance(structure, Frame | Pole) else ()


def located(structure: Structure[Any]) -> list[Point]:
    """Points that can be projected into either elevation."""
    found = [
        p
        for support in structure.supports
        for p in (support.point, *support.mounts)
        if isinstance(p, Point)
    ]
    for part in structure.parts:
        if isinstance(part.construction, Schedule):
            found.extend(q for p in part.construction.pieces for q in (p.start, p.end))
        if isinstance(part.construction, Truss) and part.construction.face is None:
            found.extend(
                p
                for bar in part.construction.bars
                if bar.face is None
                for p in (bar.start, bar.end)
            )
    if isinstance(structure, Frame | Pole):
        for member in (*structure.crossarms, *structure.braces):
            if isinstance(member, Davit) or member.face is not None:
                continue
            if isinstance(member, Beam) and member.spacing:
                found.extend(p for _, axis in sections(member) for p in (axis.start, axis.end))
            else:
                found.extend((member.start, member.end))
    if isinstance(structure, Frame):
        found.extend(structure.poles)
    return found


def orientations(structure: Structure[Any]) -> tuple[Face, ...]:
    """Documented faces and the views established by spatial members and fittings."""
    selected = {part.construction.face or Face.TRANSVERSE for part in structure.parts}
    for part in structure.parts:
        if isinstance(part.construction, Truss):
            selected.update(b.face for b in part.construction.bars if b.face is not None)
    if isinstance(structure, Frame | Pole):
        selected.update(
            member.face
            for member in (*structure.crossarms, *structure.braces)
            if not isinstance(member, Davit) and member.face is not None
        )
    if structure.supports or not isinstance(structure, Tower):
        selected.add(Face.TRANSVERSE)
    points = located(structure)
    if points and max(p.along.si for p in points) - min(p.along.si for p in points) > 1e-9:
        selected.add(Face.LONGITUDINAL)
    return tuple(face for face in Face if face in selected)


def poles(
    structure: Frame[Any, Any] | Pole[Any, Any], face: Face, height: Length | None
) -> list[Segment]:
    """The known taper and upright axes in the same limits as the spatial drawing."""
    result = []
    for item in shafts(structure, height):
        if item.face not in (None, face):
            continue
        shape = item.shape
        if isinstance(shape, Axis):
            result.append((point(shape.start, face), point(shape.end, face)))
        elif isinstance(shape, Tube):
            top, bottom = (point(p, face) for p in shape.path)
            a, b = (r.si for r in shape.radii)
            result.extend(
                closed(
                    (
                        XY(top.x - a, top.y),
                        XY(top.x + a, top.y),
                        XY(bottom.x + b, bottom.y),
                        XY(bottom.x - b, bottom.y),
                    )
                )
            )
    return result


def ground(structure: Structure[Any]) -> float | None:
    """The nominal grade, not an inferred installation height for an upper-only drawing: a
    ground datum's, or a complete tower's lowest leg ends', its nominal base plane; neither
    describes foundations or site grading."""
    if isinstance(structure.datum, Ground):
        return 0.0
    if isinstance(structure, Tower):
        feet = [
            p.y
            for leg in structure.legs
            for face in Face
            for line in construction(leg.construction, face)
            for p in line
        ]
        if feet:
            return max(feet)
    return None


def drawing_radii(pole: Pole[Any, Any]) -> dict[Davit, float]:
    """Davit face offsets for projection, in meters. A known radius applies at the same pole
    level; an arm no support locates is drawn at a schematic radius."""
    arms = [arm for arm in pole.crossarms if isinstance(arm, Davit)]
    if not arms:
        return {}
    fitted = {arm: radius.si for arm, radius in pole.davit_radii.items()}
    levels = {arm.height: radius for arm, radius in fitted.items()}
    schematic = min(abs(arm.reach.si) for arm in arms) / 12
    return {arm: fitted.get(arm, levels.get(arm.height, schematic)) for arm in arms}


def described(wire: Wire, hold: Hold, where: str, *more: str) -> str:
    """An anchor's label: ``Phase, suspension, 1.067 m across, -1.829 m up, TM-1A, 4 discs``."""
    return ", ".join((str(wire).capitalize(), str(hold), where, *more))


def role(support: Support) -> str:
    """What an anchor marks: a shield wire, the mount or pin a phase's string hangs from or
    pulls on, or a phase where the structure holds it."""
    if support.wire is Wire.SHIELD:
        return "shield"
    return "mount" if support.hangs or support.hold is Hold.STRAIN else "phase"


def conductor(at: XY) -> str:
    """A conductor, in drawing units."""
    return f'<circle class="ol-conductor" cx="{number(at.x)}" cy="{number(at.y)}" r="2.5"/>'


def davits(
    arms: tuple[Davit, ...], structure: Pole[Any, Any], height: Length | None
) -> tuple[list[Segment], list[Dimension]]:
    """The upswept arms and pole faces in front elevation. The profile is schematic; only
    the reaches and suspension levels are dimensioned. A fitted mount locates its pole face."""
    radii = {(arm.height, arm.reach.si > 0): r for arm, r in drawing_radii(structure).items()}
    lines: list[Segment] = []
    dimensions: list[Dimension] = []
    stations: dict[float, tuple[float, float]] = {}
    tips: list[XY] = []
    for arm in arms:
        reach, level, rise = arm.reach.si, -arm.height.si, arm.minimum_rise.si
        radius = radii[arm.height, reach > 0]
        left_radius = radii.get((arm.height, False), radius)
        right_radius = radii.get((arm.height, True), radius)
        face = right_radius if reach > 0 else -left_radius
        tip = XY(face + reach, level)
        tips.append(tip)
        stations[level + rise] = (-left_radius, right_radius)
        axis = davit_axis(structure, arm, m(radius))
        lines.extend(davit(arm, axis.start.across.si, tip))
        dimensions.append(
            Dimension(XY(face, level), tip, f"{abs(arm.reach).to(ft):g}\u202f{ft.symbol}", 32)
        )

    top = min(0, min(t.y for t in tips))
    if structure.profile:
        top_right = structure.profile.radius(m(0)).si
        top_left = -top_right
        lines.extend(poles(structure, Face.TRANSVERSE, height))
    else:
        # A local radius supplies a face at a mount, never a shaft length.
        levels = sorted(stations.items())
        top_left, top_right = levels[0][1]
        levels.insert(0, (top, (top_left, top_right)))
        if height is not None:
            levels.append((height.si, levels[-1][1]))
        for edge in (0, 1):
            lines.extend(pairwise(XY(faces[edge], y) for y, faces in levels))
        lines.append((XY(top_left, top), XY(top_right, top)))

    # Chain each face's levels. Opposing arms at one level share a vertical dimension.
    right = {p.y: p for p in tips if p.x > 0}
    left = {p.y: p for p in tips if p.x < 0 and p.y not in right}
    for levels_by_side, start, offset in ((right, top_right, 55), (left, top_left, -55)):
        previous = XY(start, top)
        for level, tip in sorted(levels_by_side.items()):
            if level != previous.y:
                label = f"{m(level - previous.y).to(ft):g}\u202f{ft.symbol}"
                dimensions.append(Dimension(previous, tip, label, offset, vertical=True))
            previous = tip
    return lines, dimensions


def plan(
    structure: Structure[Any], *, height: Length | None = None, fixed: bool = True
) -> Elevations:
    """Its elevations, in meters and at a common scale."""
    views = []
    ground_level = height.si if height is not None else ground(structure)
    arms = crossarms(structure)
    upswept = tuple(arm for arm in arms if isinstance(arm, Davit))
    for face in orientations(structure):
        lines = [line for part in structure.parts for line in construction(part.construction, face)]
        lines.extend(line for arm in arms if isinstance(arm, Beam) for line in beam(arm, face))
        if isinstance(structure, Frame | Pole):
            for brace in structure.braces:
                if isinstance(brace, Beam):
                    lines.extend(beam(brace, face))
                elif brace.face in (None, face):
                    lines.append((point(brace.start, face), point(brace.end, face)))
        if fixed:
            lines.extend(strings(structure, face).lines)
        dimensions: list[Dimension] = []
        if isinstance(structure, Frame | Pole):
            if face is Face.TRANSVERSE and upswept and isinstance(structure, Pole):
                members, dimensions = davits(upswept, structure, height)
                lines.extend(members)
            else:
                lines.extend(poles(structure, face, height))
        path = paths(lines)
        anchors = (
            tuple(
                Anchor(
                    str(i),
                    point(s.point, face),
                    role(s),
                    described(s.wire, s.hold, str(s.point)),
                )
                for i, s in enumerate(structure.supports)
            )
            if face is Face.TRANSVERSE
            else ()
        )
        if not path and not anchors:
            continue
        ys = [p.y for line in lines for p in line] + [a.point.y for a in anchors]
        xs = [p.x for line in lines for p in line] + [a.point.x for a in anchors]
        if ground_level is not None:
            ys.append(ground_level)
        if isinstance(structure, Tower) and structure.envelope is not None:
            env = structure.envelope
            ys.append(-env.top.si)
            if face is Face.TRANSVERSE:
                xs.extend((env.left.si, env.right.si))
        bounds = Bounds(min(xs), min(ys), max(xs), max(ys))
        schematic = bool(upswept) and face is Face.TRANSVERSE
        if not schematic and bounds.width > 1e-9:
            dimensions.append(
                Dimension(
                    XY(bounds.left, bounds.top),
                    XY(bounds.right, bounds.top),
                    f"{bounds.width:.4g}\u202f{m.symbol}",
                    35,
                )
            )
        if not schematic and bounds.height > 1e-9:
            dimensions.append(
                Dimension(
                    XY(bounds.right, bounds.top),
                    XY(bounds.right, bounds.bottom),
                    f"{bounds.height:.4g}\u202f{m.symbol}",
                    35,
                )
            )
        views.append(Elevation(face, bounds, path, anchors, tuple(dimensions), ground_level))
    description = "Structure elevations."
    if upswept:
        description = "Schematic steel davits and pole faces. Reach is measured from each face."
    if ground_level is not None:
        description += (
            " Nominal ground follows the ground datum or modeled tower base."
            " Foundations and site grading are not shown."
        )
    return Elevations(structure.title, description, tuple(views))


def marker(anchor: Anchor, p: XY, *, interactive: bool) -> str:
    """A selectable wire point in drawing coordinates."""
    glyph = (
        '<path class="ol-dot" d="M0,-6.5L6.5,0L0,6.5L-6.5,0Z"/>'
        if anchor.wire == "shield"
        else '<circle class="ol-dot" r="5"/>'
    )
    control = ' role="button" tabindex="0" aria-pressed="false"' if interactive else ""
    return (
        f'<g class="ol-anchor" data-ol-key="{escape(anchor.key, quote=True)}"'
        f' data-ol-wire="{anchor.wire}"'
        f' transform="translate({number(p.x)},{number(p.y)})"{control}'
        f' aria-label="{escape(anchor.label, quote=True)}">'
        f"<title>{escape(anchor.label)}</title>"
        f'<circle class="ol-hit" r="20"/><circle class="ol-ring" r="11"/>{glyph}</g>'
    )


def draw(
    drawing: Elevations,
    *,
    interactive: bool = False,
    extent: Callable[[Face], Iterable[XY]] | None = None,
    overlay: Callable[[Face, Callable[[XY], XY], str], Iterable[str]] | None = None,
) -> str:
    """Its views side by side, at their common vertical scale."""
    views = drawing.views
    if not views:
        raise ValueError("A drawing needs at least one view")
    framed = []
    for view in views:
        points = list(view.conductors)
        if extent is not None:
            points.extend(extent(view.face))
        points += [corner for disc in view.discs for corner in disc.corners]
        if points:
            bounds = Bounds(
                min(view.bounds.left, *(p.x for p in points)),
                min(view.bounds.top, *(p.y for p in points)),
                max(view.bounds.right, *(p.x for p in points)),
                max(view.bounds.bottom, *(p.y for p in points)),
            )
            view = replace(view, bounds=bounds)
        framed.append(view)
    views = tuple(framed)
    top = min(view.bounds.top for view in views)
    bottom = max(view.bounds.bottom for view in views)
    footer = FOOTER if any(view.ground is not None for view in views) else MARGIN
    span = sum(view.bounds.width for view in views)
    scale = min(
        (WIDTH - 2 * MARGIN - GAP * (len(views) - 1)) / max(span, 1e-9),
        (HEIGHT - MARGIN - footer) / max(bottom - top, 1e-9),
    )
    left = (WIDTH - span * scale - GAP * (len(views) - 1)) / 2
    body: list[str] = []
    grounds: dict[float, tuple[float, float]] = {}
    for view in views:
        tx = left - view.bounds.left * scale
        ty = MARGIN + (HEIGHT - MARGIN - footer - (bottom - top) * scale) / 2 - top * scale

        def at(given: XY, tx: float = tx, ty: float = ty) -> XY:
            return XY(tx + given.x * scale, ty + given.y * scale)

        if view.ground is not None:
            y = at(XY(0, view.ground)).y
            start, end = left - 24, left + view.bounds.width * scale + 24
            grounds[y] = (grounds[y][0] if y in grounds else start, end)
        transform = f"translate({tx:g},{ty:g}) scale({scale:g})"
        if view.path:
            body.append(
                f'<path class="ol-ink" d="{view.path}" stroke-width="{1.1 / scale:g}"'
                f' transform="{transform}"/>'
            )
        if view.discs:
            body.append(
                f'<g transform="{transform}" stroke-width="{0.72 / scale:g}">'
                f"{ellipses(view.discs)}</g>"
            )
        body.extend(conductor(at(each)) for each in view.conductors)
        body.extend(
            dimension(at(d.start), at(d.end), d.label, d.offset, vertical=d.vertical)
            for d in view.dimensions
        )
        for anchor in view.anchors:
            body.append(marker(anchor, at(anchor.point), interactive=interactive))
        if overlay is not None:
            body.extend(overlay(view.face, at, transform))
        if len(views) > 1:
            x = left + view.bounds.width * scale / 2
            body.append(
                f'<text class="ol-label ol-view" x="{number(x)}" y="{number(HEIGHT - 12)}">'
                f"{escape(view.name)}</text>"
            )
        left += view.bounds.width * scale + GAP
    for y, (start, end) in grounds.items():
        hatches = "".join(f"M{x:g},{y:g}l-8,10" for x in range(round(start) + 12, round(end), 24))
        body.insert(
            0,
            '<g class="ol-ground">'
            f'<path class="ol-hatch" d="{hatches}"/>'
            f'<path class="ol-rule" d="M{number(start)},{number(y)}H{number(end)}"/>'
            f'<text class="ol-label" x="{number((start + end) / 2)}" y="{number(y + 12)}"'
            ' dy="1.2em">Nominal ground</text></g>',
        )
    return "".join(body)


def bundled(
    support: Support, string: InsulatorString | None, yoke: Yoke
) -> tuple[list[Segment], list[XY]]:
    """A bundle in front elevation, each conductor at the point its support holds it."""
    held = [point(p, Face.TRANSVERSE) for p in support.held(string, yoke)]
    at = support.end(string)
    end = point(at.raised(support.seat.rise) if support.seat else at, Face.TRANSVERSE)
    return plate(end, held, support.hold in (Hold.SUSPENSION, Hold.V_STRING)), held


def installed(design: Structure[Any] | Line) -> Elevations:
    """Use the same support assignments as an assembled span or tower."""
    drawing = (
        plan(design.structure, height=design.height, fixed=False)
        if isinstance(design, Line)
        else plan(design.reference_installation, fixed=False)
    )
    hardware = mountings(design if isinstance(design, Line) else design.reference_installation)
    views = []
    for view in drawing.views:
        lines: list[Segment] = []
        units: list[Disc] = []
        conductors: list[XY] = []
        centers: set[str] = set()
        for index, (unit, _) in hardware.items():
            support, string, yoke = unit.at, unit.insulator, unit.yoke
            if support.hangs and string is None:
                continue
            drawn = hanging(support, string, view.face)
            lines.extend(drawn.lines)
            units.extend(drawn.discs)
            if support.wire is Wire.PHASE and yoke is None:
                end = support.end(string)
                if end != support.point and seen(end, view.face):
                    conductors.append(point(end, view.face))
            if view.face is Face.TRANSVERSE and yoke is not None:
                frame, held = bundled(support, string, yoke)
                lines.extend(frame)
                conductors.extend(held)
                if support.seat is not None:
                    centers.add(str(index))  # The seat center is not another conductor.
        views.append(
            replace(
                view,
                path=view.path + paths(lines),
                anchors=tuple(a for a in view.anchors if a.key not in centers),
                discs=tuple(units),
                conductors=tuple(conductors),
            )
        )
    return replace(drawing, views=tuple(views))
