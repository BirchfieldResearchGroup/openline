"""Resolve support details against the equipment selected for each installation."""

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

from openline.hardware import DiscString, Mounting, WireFitting
from openline.lines import Line
from openline.structures import Structure, Tower
from openline.structures.geometry import Face, TransversePoint, apart
from openline.structures.schedule import Cylinder, Detail, Owner
from openline.structures.supports import Support

from ._model import Item, Segment
from ._placement import Placement
from ._span import phases
from ._structure import between, point


def mountings(
    design: Structure[Any] | Line,
) -> dict[int, tuple[Mounting, str | None]]:
    """Bind equipment by support, independently of circuit order or phase names."""
    if isinstance(design, Structure):
        drawn = design.mountings if isinstance(design, Tower) else ()
        return {
            i: (replace(drawn[i], at=s) if drawn else Mounting(at=s), None)
            for i, s in enumerate(design.supports)
        }

    found: dict[int, tuple[Mounting, str | None]] = {}
    supports = design.structure.supports

    def add(unit: Mounting, phase: str | None) -> None:
        index = supports.index(unit.at)
        if index in found:
            raise ValueError("a support cannot carry two wire assemblies")
        found[index] = unit, phase

    for label, phase in phases(design):
        for support in phase.supports:
            add(
                Mounting(
                    at=support,
                    insulator=phase.insulator,
                    yoke=phase.yoke,
                    diameter=phase.conductor.diameter,
                ),
                label,
            )
    for shield in design.shields:
        add(Mounting(at=shield.support, diameter=shield.conductor.diameter), None)
    return found


def _aligned(at: Support, to: Support, shift: Placement) -> bool:
    """A rigid translation may move the pins but must not change the string axes."""
    return (
        at.hold == to.hold
        and at.seat == to.seat
        and len(at.mounts) == len(to.mounts)
        and all(
            shift.point(point(a)).distance(point(b)) < 1e-9
            for a, b in zip(at.mounts, to.mounts, strict=True)
        )
    )


def _matches(owner: Owner, drawn: Mounting, selected: Mounting) -> bool:
    if owner is Owner.STRING:
        return drawn.insulator is not None and drawn.insulator == selected.insulator
    if owner is Owner.YOKE:
        return drawn.yoke is not None and drawn.yoke == selected.yoke
    if owner is Owner.SHIELD:
        return drawn.diameter == selected.diameter
    # A complete span supplies its own wires and accessory locations. Stub
    # curves, armour and damper shapes in a drawing follow the original wire.
    return False


def _item(detail: Detail) -> Item:
    return Item(
        mark=detail.mark,
        group=detail.group,
        name=detail.name,
        shape=detail.shape,
        phase=detail.phase,
        material=detail.component.material,
        owner=detail.owner,
        fitting=detail.component.fitting,
    )


def _strings(index: int, unit: Mounting, phase: str | None) -> Iterator[Item]:
    support, string = unit.at, unit.insulator
    if not support.mounts and string is None:
        return
    starts = support.mounts or (support.point,)
    ends = support.pins or (support.end(string),)
    for leg, (a, b) in enumerate(zip(starts, ends, strict=True), 1):
        if a == b or not apart(a, b):
            continue
        start, end = point(a), point(b)
        face = (
            Face.TRANSVERSE
            if isinstance(a, TransversePoint) or isinstance(b, TransversePoint)
            else None
        )
        mark = f"string/{index + 1}/{leg}"
        yield Item(
            mark=mark,
            group="Insulators",
            name="string",
            owner=Owner.STRING,
            phase=phase,
            shape=Segment(start, end),
            face=face,
        )
        if not isinstance(string, DiscString) or string.diameter is None or string.pitch is None:
            continue
        offset = string.fittings.line_end.si if string.fittings else 0.0
        length = apart(a, b)
        # The pitch and diameter give a bounding envelope, not a shed profile.
        for i in range(string.discs):
            lo = (offset + i * string.pitch.si) / length
            hi = (offset + (i + 1) * string.pitch.si) / length
            yield Item(
                mark=f"{mark}/{i + 1}",
                group="Insulators",
                name="disc envelope",
                owner=Owner.STRING,
                material=string.material,
                phase=phase,
                face=face,
                shape=Cylinder(
                    between(end, start, lo), between(end, start, hi), radius=string.diameter / 2
                ),
            )


def _yoke(index: int, unit: Mounting, phase: str | None) -> Iterator[Item]:
    if unit.yoke is None:
        return
    support = unit.at
    held = support.held(unit.insulator, unit.yoke)
    center = support.end(unit.insulator)
    for p in (*support.pins, *held):
        if p != center:
            yield Item(
                mark=f"yoke/{index + 1}",
                group="Hardware",
                name="yoke",
                owner=Owner.YOKE,
                phase=phase,
                face=Face.TRANSVERSE if isinstance(p, TransversePoint) else None,
                shape=Segment(point(center), point(p)),
            )


def fittings(structure: Structure[Any], line: Line | None = None) -> Iterator[Item]:
    """Keep permanent parts and use only those hardware shapes matching the selection."""
    drawn = structure.mountings if isinstance(structure, Tower) else ()
    selected = mountings(line if line is not None else structure)
    covered: set[tuple[int, Owner]] = set()
    if isinstance(structure, Tower):
        for detail in structure.details:
            index = detail.support
            if detail.owner in (Owner.TOWER, Owner.FOUNDATION) or index is None:
                yield _item(detail)
                continue
            support = structure.supports[index]
            original = drawn[index] if drawn else Mounting(at=support)
            shift = Placement.between(point(original.at.point), point(support.point))
            if not _aligned(original.at, support, shift):
                continue
            label = detail.phase
            if line is not None:
                if index not in selected:
                    continue
                choice, label = selected[index]
                if not _matches(detail.owner, original, choice):
                    continue
                fitting = detail.component.fitting
                if isinstance(fitting, WireFitting) and (
                    choice.diameter is None or not fitting.fits(choice.diameter)
                ):
                    continue
            yield replace(_item(detail), shape=shift.shape(detail.shape), phase=label)
            covered.add((index, detail.owner))

    for index, (unit, label) in selected.items():
        if (index, Owner.STRING) not in covered:
            yield from _strings(index, unit, label)
        if (index, Owner.YOKE) not in covered:
            yield from _yoke(index, unit, label)
