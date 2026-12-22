"""Catalog hardware figures and the selectable overlays of a structure elevation."""

from collections.abc import Callable, Iterable, Iterator, Sequence
from html import escape
from typing import Any, NamedTuple

from openline.drawing import _elevation
from openline.drawing._elevation import (
    HEIGHT,
    WIDTH,
    Anchor,
    Bounds,
    Dimension,
    Disc,
    Elevation,
    Elevations,
    Linework,
    Segment,
    conductor,
    described,
    discs,
    ellipses,
    hanging,
    marker,
    orientations,
    paths,
    plate,
    point,
)
from openline.drawing._svg import XY
from openline.hardware import DiscString, InsulatorString, Yoke
from openline.structures import Structure
from openline.structures.geometry import Face, TransversePoint
from openline.structures.supports import Hold, Support, Wire
from openline.units import m, mm

from ..presentation import Choice
from . import svg

type Strings = tuple[InsulatorString | None, ...]
"""A string at each of a structure's phase supports, or none."""
type Yokes = tuple[Yoke | None, ...]
"""A yoke at each of a structure's phase supports, or none for one conductor."""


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
            frame, held = _elevation.bundled(support, string, yoke)
            conductors.extend(held)
            lines.extend(frame)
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


def draw(
    drawing: Elevations,
    *,
    interactive: bool,
    occurrence: str,
    options: tuple[Option, ...] = (),
) -> str:
    """Its views side by side, at their common vertical scale."""
    by_face = {face: [opt for opt in options if opt.face is face] for face in Face}
    body = _elevation.draw(
        drawing,
        interactive=interactive,
        extent=lambda face: extent(by_face[face]),
        overlay=lambda face, at, transform: groups(
            by_face[face], at, transform, interactive=interactive
        ),
    )
    return svg.svg(
        "elevation",
        (0.0, 0.0, WIDTH, HEIGHT),
        drawing.title,
        drawing.description,
        body,
        interactive=interactive,
    )
