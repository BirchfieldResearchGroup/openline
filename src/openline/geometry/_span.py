"""Analytic wire positions and their drawable curves along a level span."""

import math
from collections.abc import Iterator
from itertools import chain, pairwise

import numpy as np

from openline import mechanical
from openline.hardware import Damper, Spacer
from openline.lines import At, Line, Phase, Shield
from openline.structures._spatial import Array, xyz
from openline.structures.geometry import Point
from openline.structures.schedule import Owner, Tube
from openline.units import Length, Temperature, m

from ._model import Item, SpanWire
from ._placement import Placement
from ._structure import point


def phases(line: Line) -> Iterator[tuple[str, Phase]]:
    yield from zip(line.labels, chain.from_iterable(c.phases for c in line.circuits), strict=True)


def _starts(phase: Phase) -> Iterator[Point]:
    # The transverse coordinates are exactly those used by the electrical model.
    # Preserve a documented offset along the line. Paired strain supports share
    # a midpoint, as in Phase.held. Front-only layouts lie in the span end plane.
    ends = [s.end(phase.insulator) for s in phase.supports]
    if all(isinstance(p, Point) for p in ends):
        along = sum((point(p).along for p in ends), m(0)) / len(ends)
    else:
        along = m(0)
    for held in phase.held:
        yield Point(held.across, along, held.height)


def _wires(
    line: Line,
    selection: Phase | Shield,
    label: str | None,
    key: str,
    temperature: Temperature | None,
) -> tuple[SpanWire, ...]:
    conductor, strung = selection.conductor, selection.strung
    condition = strung.temperature if temperature is None else temperature
    starts = (
        _starts(selection)
        if isinstance(selection, Phase)
        else iter((point(selection.support.point),))
    )
    return tuple(
        SpanWire(
            mark=f"{key}/{i}",
            phase=label,
            start=p.raised(line.height),
            span=line.span,
            strung=strung,
            temperature=condition,
            conductor=conductor,
        )
        for i, p in enumerate(starts, 1)
    )


def _curve(wire: SpanWire, stations: tuple[Length, ...]) -> Item:
    # Keep endpoints, midspan and every accessory exact even on a coarse drawing.
    distances = sorted({wire.span * (i / 64) for i in range(65)}.union(stations))
    path = tuple(wire.at(x) for x in distances)
    shield = wire.phase is None
    return Item(
        mark=wire.mark,
        name="shield wire" if shield else "conductor",
        group="ShieldWires" if shield else "Conductors",
        owner=Owner.CONDUCTOR,
        phase=wire.phase,
        shape=Tube(path, (wire.radius,) * len(path), False, "conductor"),
    )


def _accessories(
    wires: tuple[SpanWire, ...], places: tuple[At[Spacer | Damper], ...], key: str
) -> Iterator[Item]:
    first = wires[0]
    name = "damper" if first.phase is None else "spacer"
    for i, placed in enumerate(places, 1):
        pts = [wire.at(placed.station) for wire in wires]
        center = Point(
            sum((p.across for p in pts), m(0)) / len(pts),
            pts[0].along,
            sum((p.height for p in pts), m(0)) / len(pts),
        )
        fitting = placed.fitting
        shift = Placement(center.across, center.along, center.height)
        shapes = (
            tuple(shift.shape(s) for s in fitting.shapes)
            if fitting and fitting.shapes
            else (center,)
        )
        for shape in shapes:
            yield Item(
                mark=f"{key}/{name}/{i}",
                group="Accessories",
                name=name,
                owner=Owner.DAMPER if first.phase is None else Owner.SPACER,
                phase=first.phase,
                shape=shape,
                anchor=center if fitting and fitting.shapes else None,
                station=placed.station,
                fitting=fitting,
            )


def span(
    line: Line, temperature: Temperature | None
) -> tuple[tuple[SpanWire, ...], tuple[Item, ...]]:
    wires: list[SpanWire] = []
    items: list[Item] = []

    def install(selection: Phase | Shield, label: str | None, key: str) -> None:
        bundle = _wires(line, selection, label, key, temperature)
        places = selection.spacers if isinstance(selection, Phase) else selection.dampers
        stations = tuple(placed.station for placed in places)
        wires.extend(bundle)
        items.extend(_curve(wire, stations) for wire in bundle)
        items.extend(_accessories(bundle, places, key))

    for label, phase in phases(line):
        install(phase, label, label)
    for i, shield in enumerate(line.shields, 1):
        install(shield, None, f"shield/{i}")
    return tuple(wires), tuple(items)


def wire_path(wire: SpanWire, shape: Tube, error: float) -> Array:
    """Limit linear interpolation error to max(abs(y'')) * step**2 / 8.

    Keep all existing knots including exact accessory locations. Evaluate any new
    stations on the same analytic catenary used for mechanical calculations.
    """
    c = wire.tension.si / mechanical.weight(wire.conductor).si
    curvature = math.cosh(wire.span.si / (2 * c)) / c
    step = math.sqrt(8 * error / curvature)
    if step < wire.span.si / 1_000_000:
        raise ValueError("scene tolerance requires more than one million wire intervals")
    result = [xyz(shape.path[0])]
    for a, b in pairwise(shape.path):
        length = (b.along - a.along).si
        count = max(1, math.ceil(length / step))
        start = (a.along - wire.start.along).si
        result.extend(xyz(wire.at(m(start + length * i / count))) for i in range(1, count))
        result.append(xyz(b))
    return np.asarray(result)
