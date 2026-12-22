"""A structure's elevations, drawn orthographically from its catalog parts at one scale: across
the line, and along it where its points lie apart along it; where it holds its wires, each a
point its specification's rows select; its overall width and height; and its nominal ground,
where its datum or its legs give one. ``hung`` draws a string alone, ``yoked`` a yoke."""

import math
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, replace
from html import escape
from itertools import pairwise
from typing import Any, NamedTuple

from openline.hardware import DiscString, InsulatorString, Yoke
from openline.structures import Frame, Ground, Pole, PoleTop, Structure, Tower
from openline.structures.geometry import Face, Point, TransversePoint, apart
from openline.structures.members import Beam, Davit, Truss
from openline.structures.panels import Bracing, Edge, Panel, PanelRun
from openline.structures.schedule import Schedule
from openline.structures.supports import Hold, Support, Wire
from openline.units import ft, m, mm

from ..presentation import Choice
from . import svg
from .svg import XY, number

type Segment = tuple[XY, XY]
type Strings = tuple[InsulatorString | None, ...]
"""A string at each of a structure's phase supports, or none."""
type Yokes = tuple[Yoke | None, ...]
"""A yoke at each of a structure's phase supports, or none for one conductor."""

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


class Option(NamedTuple):
    """What a figure draws for one choice of one of its options, shown while it is chosen;
    ``within`` are options drawn inside it, such as each bundle at the wires a string holds."""

    choice: Choice
    face: Face
    lines: tuple[Segment, ...] = ()
    discs: tuple[Disc, ...] = ()
    anchors: tuple[Anchor, ...] = ()
    conductors: tuple[XY, ...] = ()
    """Where each conductor of a bundle lies, in meters."""
    within: tuple["Option", ...] = ()
    every: str = ""
    """The label of the choice that shows every option of its axis at once, where one does."""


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


def panel(start: Edge, given: Panel, face: Face) -> tuple[Segment, ...]:
    """A panel's chords, its boundary ties and its repeated web members."""
    a, b, c, d = (
        point(p, face) for p in (start.start, start.end, given.edge.start, given.edge.end)
    )
    lines = [(a, b), (c, d), (a, c), (b, d)]
    for i in range(given.bays):
        lo, hi = i / given.bays, (i + 1) / given.bays
        p, q, r, s = between(a, c, lo), between(b, d, lo), between(a, c, hi), between(b, d, hi)
        match given.bracing:
            case Bracing.CROSS:
                lines.extend(((p, q), (r, s), (p, s), (q, r)))
            case Bracing.PRATT:
                lines.extend(((p, q), (r, s), (q, r)))
            case Bracing.WARREN:
                lines.append((p, s) if i % 2 == 0 else (q, r))
            case Bracing.DIAMOND:
                corners = (
                    between(p, q, 0.5),
                    between(q, s, 0.5),
                    between(r, s, 0.5),
                    between(p, r, 0.5),
                )
                lines.extend(zip(corners, (*corners[1:], corners[0]), strict=True))
            case Bracing.OPEN:
                pass
    return tuple(lines)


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
        x = face + t * arm.reach.si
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
        lines: list[Segment] = []
        edge = given.start
        for bay in given.panels:
            lines.extend(panel(edge, bay, face))
            edge = bay.edge
        return tuple(lines)
    members = given.pieces if isinstance(given, Schedule) else given.bars
    return tuple((point(bar.start, face), point(bar.end, face)) for bar in members)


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


def hung(string: InsulatorString) -> Elevations:
    """A string from fitting to conductor, with its specified dimensions and disc geometry."""
    span = string.span.si
    radius = (
        string.diameter.si / 2
        if isinstance(string, DiscString) and string.diameter is not None
        else 0.0
    )
    start, end = XY(0.0, 0.0), XY(0.0, span)
    dimensions = [
        Dimension(XY(radius, 0.0), XY(radius, span), f"{span:.4g}\u202f{m.symbol}", 35),
    ]
    if isinstance(string, DiscString) and string.diameter is not None:
        dimensions.insert(
            0,
            Dimension(
                XY(-radius, 0.0),
                XY(radius, 0.0),
                f"{string.diameter.to(mm):.4g}\u202f{mm.symbol}",
                35,
            ),
        )
    if isinstance(string, DiscString) and string.length is not None and string.length.si < span:
        bottom = span - (string.fittings.line_end.si if string.fittings else 0.0)
        dimensions.append(
            Dimension(
                XY(-radius, bottom - string.length.si),
                XY(-radius, bottom),
                f"{string.length.si:.4g}\u202f{m.symbol}",
                -35,
            )
        )
    view = Elevation(
        Face.TRANSVERSE,
        Bounds(-radius, 0.0, radius, span),
        paths([(start, end)]),
        (),
        tuple(dimensions),
        discs=tuple(discs(string, span, start, end)) if isinstance(string, DiscString) else (),
    )
    return Elevations(string.title, "Insulator string elevation.", (view,))


def yoked(yoke: Yoke) -> Elevations:
    """A yoke where one conductor would be held at the drawing's origin: the strings it takes,
    drawn a spacing long, its plate, and its conductors, with their spacing and its drop."""
    spacing = yoke.bundle.spacing
    assert spacing is not None
    origin, reach = TransversePoint(m(0), m(0)), spacing.si
    if yoke.serves is Hold.STRAIN:
        support = Support(Wire.PHASE, origin, Hold.STRAIN)
    elif yoke.serves is Hold.V_STRING:
        legs = (TransversePoint(m(-reach), m(reach)), TransversePoint(m(reach), m(reach)))
        at = origin.raised(-yoke.seat.rise) if yoke.seat else origin
        support = Support(Wire.PHASE, at, Hold.V_STRING, mounts=legs, seat=yoke.seat)
    else:
        support = Support(Wire.PHASE, origin, Hold.SUSPENSION, mounts=(origin.raised(m(reach)),))
    held = [point(p, Face.TRANSVERSE) for p in support.held(None, yoke)]
    lines = [*hanging(support, None, Face.TRANSVERSE).lines]
    lines += plate(XY(0.0, 0.0), held, yoke.hold is Hold.SUSPENSION)
    top = min(p.y for p in held)
    row = sorted(p for p in held if p.y - top < 1e-9)
    dimensions = []
    if len(row) > 1:
        label = f"{spacing.to(mm):.4g}\u202f{mm.symbol}"
        dimensions.append(Dimension(row[0], row[1], label, -35))
    if yoke.drop is not None and yoke.drop.si > 0:
        label = f"{yoke.drop.to(mm):.4g}\u202f{mm.symbol}"
        dimensions.append(Dimension(XY(0.0, 0.0), XY(0.0, top), label, 35, vertical=True))
    xs = [p.x for line in lines for p in line] + [p.x for p in held]
    ys = [p.y for line in lines for p in line] + [p.y for p in held]
    view = Elevation(
        Face.TRANSVERSE,
        Bounds(min(xs), min(ys), max(xs), max(ys)),
        paths(lines),
        (),
        tuple(dimensions),
        conductors=tuple(held),
    )
    return Elevations(yoke.title, "Yoke elevation.", (view,))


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
            found.extend(part.construction.joints)
    for arm in crossarms(structure):
        if isinstance(arm, Beam):
            found.extend((arm.start, arm.end))
    if isinstance(structure, Frame | Pole):
        found.extend(p for brace in structure.braces for p in (brace.start, brace.end))
    if isinstance(structure, Frame):
        found.extend(structure.poles)
    return found


def orientations(structure: Structure[Any]) -> tuple[Face, ...]:
    """Documented faces and the views established by spatial members and fittings."""
    selected = {part.construction.face or Face.TRANSVERSE for part in structure.parts}
    if structure.supports or not isinstance(structure, Tower):
        selected.add(Face.TRANSVERSE)
    points = located(structure)
    if points and max(p.along.si for p in points) - min(p.along.si for p in points) > 1e-9:
        selected.add(Face.LONGITUDINAL)
    return tuple(face for face in Face if face in selected)


def poles(structure: Structure[Any], lowest: float) -> list[Segment]:
    """A frame's or pole's poles across the line, from their tops down past the lowest thing
    drawn: the line sets how long they are. A pole's top is its datum where its datum is the
    pole top, or else its highest support."""
    if isinstance(structure, Frame):
        tops = [point(top, Face.TRANSVERSE) for top in structure.poles]
    elif isinstance(structure, Pole):
        highest = (point(s.point, Face.TRANSVERSE).y for s in structure.supports)
        tops = [XY(0, 0 if isinstance(structure.datum, PoleTop) else min(highest, default=0))]
    else:
        return []
    return [(top, XY(top.x, lowest)) for top in tops]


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


def options(
    structure: Structure[Any],
    strings: Sequence[tuple[Choice, Strings]],
    bundles: Sequence[tuple[Choice, Yokes]],
) -> tuple[Option, ...]:
    """What a structure's figure offers to choose: each string choice, with each bundle at the
    wires it holds; with no strings to choose, each bundle at the wires the structure holds."""
    if not strings:
        return bundle_options(structure, tuple(None for _ in structure.phases), bundles)
    return string_options(structure, strings, bundles)


def string_options(
    structure: Structure[Any],
    strings: Sequence[tuple[Choice, Strings]],
    bundles: Sequence[tuple[Choice, Yokes]] = (),
) -> tuple[Option, ...]:
    """Each choice of strings at the phase supports, with each bundle at the wires they hold.
    A support a phase hangs from without a string holds none."""
    faces = orientations(structure)
    found: list[Option] = []
    for choice, given in strings:
        drawn = {face: Linework([], []) for face in faces}
        anchors = []
        for index, (support, string) in enumerate(zip(structure.phases, given, strict=True)):
            if support.hangs and string is None:
                continue
            for face, linework in drawn.items():
                each = hanging(support, string, face)
                linework.lines.extend(each.lines)
                linework.discs.extend(each.discs)
            end = support.end(string)
            named = () if string is None else (string.title,)
            label = described(support.wire, support.hold, str(end), *named)
            tip = point(end, Face.TRANSVERSE)
            anchors.append(Anchor(choice.row_key(index), tip, "phase", label))
        front, side = drawn[Face.TRANSVERSE], drawn.get(Face.LONGITUDINAL, Linework([], []))
        found.append(
            Option(
                choice,
                Face.TRANSVERSE,
                tuple(front.lines),
                tuple(front.discs),
                tuple(anchors),
                within=bundle_options(structure, given, bundles),
                every="All strings",
            )
        )
        if side.lines:
            found.append(
                Option(
                    choice,
                    Face.LONGITUDINAL,
                    tuple(side.lines),
                    tuple(side.discs),
                    every="All strings",
                )
            )
    return tuple(found)


def bundle_options(
    structure: Structure[Any], strings: Strings, bundles: Iterable[tuple[Choice, Yokes]]
) -> tuple[Option, ...]:
    """Each bundle's conductors at each phase the structure holds, where the line's
    calculations place them (``Support.held``), and the yoke holding them; one conductor is
    its phase's own marker."""
    found = []
    for choice, yokes in bundles:
        lines: list[Segment] = []
        conductors: list[XY] = []
        for support, string, yoke in zip(structure.phases, strings, yokes, strict=True):
            if yoke is None or (support.hangs and string is None):
                continue
            held = [point(p, Face.TRANSVERSE) for p in support.held(string, yoke)]
            at = support.end(string)
            end = point(at.raised(support.seat.rise) if support.seat else at, Face.TRANSVERSE)
            conductors.extend(held)
            lines.extend(plate(end, held, support.hold in (Hold.SUSPENSION, Hold.V_STRING)))
        found.append(
            Option(choice, Face.TRANSVERSE, lines=tuple(lines), conductors=tuple(conductors))
        )
    return tuple(found)


def extent(given: Iterable[Option]) -> Iterator[XY]:
    """Every point the options draw, those within them included."""
    for option in given:
        yield from (p for line in option.lines for p in line)
        yield from (corner for disc in option.discs for corner in disc.corners)
        yield from option.conductors
        yield from extent(option.within)


def conductor(at: XY) -> str:
    """A conductor, in drawing units."""
    return f'<circle class="ol-conductor" cx="{number(at.x)}" cy="{number(at.y)}" r="2.5"/>'


def groups(
    given: Iterable[Option], at: Callable[[XY], XY], transform: str, *, interactive: bool
) -> Iterator[str]:
    """Each option as a group the figure's controls show or hide, the first of each axis shown;
    ``transform`` takes meters to drawing units, as ``at`` does a point."""
    shown: set[str] = set()
    for option in given:
        axis, key, label = option.choice
        hidden = ' display="none"' if axis in shown else ""
        shown.add(axis)
        every = f' data-ol-all="{escape(option.every, quote=True)}"' if option.every else ""
        yield (
            f'<g data-ol-option="{escape(axis, quote=True)}"'
            f' data-ol-value="{escape(key, quote=True)}"'
            f' data-ol-label="{escape(label, quote=True)}"{every}{hidden}>'
        )
        if option.lines:
            yield f'<path class="ol-ink" d="{paths(option.lines)}" transform="{transform}"/>'
        if option.discs:
            yield f'<g transform="{transform}">{ellipses(option.discs)}</g>'
        for anchor in option.anchors:
            yield marker(anchor, at(anchor.point), interactive=interactive)
        yield from (conductor(at(each)) for each in option.conductors)
        yield from groups(option.within, at, transform, interactive=interactive)
        yield "</g>"


def davits(
    arms: tuple[Davit, ...], structure: Pole[Any, Any], shaft: Segment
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
        lines.extend(davit(arm, face, tip))
        dimensions.append(
            Dimension(XY(face, level), tip, f"{abs(arm.reach).to(ft):g}\u202f{ft.symbol}", 32)
        )

    sections = sorted(stations.items())
    top = min(shaft[0].y, min(t.y for t in tips))
    foot = max(shaft[1].y, sections[-1][0]) + sum(sections[-1][1])
    top_left, top_right = sections[0][1]
    sections = [(top, (top_left, top_right)), *sections, (foot, sections[-1][1])]
    for edge in (0, 1):
        lines.extend(pairwise(XY(faces[edge], y) for y, faces in sections))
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


def plan(structure: Structure[Any]) -> Elevations:
    """Its elevations, in meters and at a common scale."""
    views = []
    ground_level = ground(structure)
    arms = crossarms(structure)
    upswept = tuple(arm for arm in arms if isinstance(arm, Davit))
    for face in orientations(structure):
        lines = [line for part in structure.parts for line in construction(part.construction, face)]
        lines.extend(line for arm in arms if isinstance(arm, Beam) for line in beam(arm, face))
        if isinstance(structure, Frame | Pole):
            for brace in structure.braces:
                if isinstance(brace, Beam):
                    lines.extend(beam(brace, face))
                else:
                    lines.append((point(brace.start, face), point(brace.end, face)))
        lines.extend(strings(structure, face).lines)
        dimensions: list[Dimension] = []
        if face is Face.TRANSVERSE:
            held = (point(s.point, face).y for s in structure.supports)
            lowest = max(max(held, default=0), *(p.y for line in lines for p in line), 0)
            shafts = poles(structure, lowest)
            if upswept and isinstance(structure, Pole):
                members, dimensions = davits(upswept, structure, shafts[0])
                lines.extend(members)
            else:
                lines.extend(shafts)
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
    interactive: bool,
    occurrence: str,
    options: tuple[Option, ...] = (),
) -> str:
    """Its views side by side, at their common vertical scale."""
    views = drawing.views
    if not views:
        raise ValueError("A drawing needs at least one view")
    by_face = {v.face: [option for option in options if option.face is v.face] for v in views}
    framed = []
    for view in views:
        points = [*extent(by_face[view.face]), *view.conductors]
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
            body.append(f'<path class="ol-ink" d="{view.path}" transform="{transform}"/>')
        if view.discs:
            body.append(f'<g transform="{transform}">{ellipses(view.discs)}</g>')
        body.extend(conductor(at(each)) for each in view.conductors)
        body.extend(
            svg.dimension(at(d.start), at(d.end), d.label, d.offset, vertical=d.vertical)
            for d in view.dimensions
        )
        for anchor in view.anchors:
            body.append(marker(anchor, at(anchor.point), interactive=interactive))
        body.extend(groups(by_face[view.face], at, transform, interactive=interactive))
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
    return svg.svg(
        "elevation",
        (0.0, 0.0, WIDTH, HEIGHT),
        drawing.title,
        drawing.description,
        "".join(body),
        interactive=interactive,
    )
