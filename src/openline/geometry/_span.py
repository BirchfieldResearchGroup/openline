"""Analytic wire positions and their drawable curves along a level span."""

from collections.abc import Iterator
from itertools import chain

from openline import mechanical
from openline.lines import Line, Phase, Shield
from openline.structures.geometry import Point
from openline.structures.schedule import Owner, Tube
from openline.units import Length, Temperature, m

from ._model import Item, SpanWire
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
    force = strung.tension
    if temperature is not None and temperature != strung.temperature:
        force = mechanical.tension(conductor, strung, line.span, temperature)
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
            tension=force,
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
    wires: tuple[SpanWire, ...], stations: tuple[Length, ...], key: str
) -> Iterator[Item]:
    first = wires[0]
    name = "damper" if first.phase is None else "spacer"
    for i, distance in enumerate(stations, 1):
        # The line gives the accessory's station but no outline. Put a spacer
        # at its bundle center and a damper at the shield wire center.
        pts = [wire.at(distance) for wire in wires]
        center = Point(
            sum((p.across for p in pts), m(0)) / len(pts),
            pts[0].along,
            sum((p.height for p in pts), m(0)) / len(pts),
        )
        yield Item(
            mark=f"{key}/{name}/{i}",
            group="Accessories",
            name=name,
            phase=first.phase,
            shape=center,
            station=distance,
        )


def span(
    line: Line, temperature: Temperature | None
) -> tuple[tuple[SpanWire, ...], tuple[Item, ...]]:
    wires: list[SpanWire] = []
    items: list[Item] = []

    def install(selection: Phase | Shield, label: str | None, key: str) -> None:
        bundle = _wires(line, selection, label, key, temperature)
        stations = selection.spacers if isinstance(selection, Phase) else selection.dampers
        wires.extend(bundle)
        items.extend(_curve(wire, stations) for wire in bundle)
        items.extend(_accessories(bundle, stations, key))

    for label, phase in phases(line):
        install(phase, label, label)
    for i, shield in enumerate(line.shields, 1):
        install(shield, None, f"shield/{i}")
    return tuple(wires), tuple(items)
