"""Resolve support details against the equipment selected for each installation."""

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

from openline.hardware import DiscString, Mounting, WireFitting
from openline.lines import Line
from openline.structures import Structure
from openline.structures.attachments import Stay
from openline.structures.components import Component, Owner
from openline.structures.geometry import Face, Point, TransversePoint, apart
from openline.structures.solids import Cylinder
from openline.structures.supports import Support, Wire
from openline.units import m

from ._model import Item, Segment
from ._placement import Placement
from .framing import between, point
from .installation import mountings


def _shapes(part: Component, phase: str | None, shift: Placement | None = None) -> Iterator[Item]:
    for shape in part.shapes:
        yield Item(
            mark=part.mark,
            group=part.group,
            name=part.name,
            shape=shift.shape(shape) if shift else shape,
            phase=phase,
            material=part.material,
            owner=part.owner,
            fitting=part.fitting,
            wire=part.wire,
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
        for i in range(string.discs):
            lo = between(end, start, (offset + i * string.pitch.si) / length)
            hi = between(end, start, (offset + (i + 1) * string.pitch.si) / length)
            profile = string.profile
            shapes = (
                profile.shapes(lo, hi)
                if profile
                else (Cylinder(lo, hi, radius=string.diameter / 2),)
            )
            for shape in shapes:
                yield Item(
                    mark=f"{mark}/{i + 1}",
                    group="Insulators",
                    name="disc" if profile else "disc envelope",
                    owner=Owner.STRING,
                    material=None if profile else string.material,
                    phase=phase,
                    face=face,
                    shape=shape,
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


def _matches(part: Component, drawn: Mounting, selected: Mounting) -> bool:
    """Retain the permanent fittings on an occupied support, including stay links."""
    if isinstance(part.attachment, Stay):
        return True
    if part.owner in (Owner.CONDUCTOR, Owner.DAMPER, Owner.SPACER):
        return False
    same_wire = drawn.conductor is not None and drawn.conductor == selected.conductor
    if part.owner in (Owner.SHIELD, Owner.ARMOUR):
        return same_wire
    if isinstance(part.fitting, WireFitting) and not same_wire:
        return False
    if part.owner is Owner.STRING:
        return (
            drawn.insulator is not None
            and selected.insulator is not None
            and replace(drawn.insulator, name=selected.insulator.name) == selected.insulator
        )
    if part.owner is Owner.YOKE:
        return (
            drawn.yoke is not None
            and selected.yoke is not None
            and replace(drawn.yoke, name=selected.yoke.name) == selected.yoke
        )
    return True


def _aligned(original: Support, current: Support) -> bool:
    """Only a rigid translation preserves the detail drawing's pin layout."""

    def relative(at: Support, p: Point | TransversePoint) -> Point:
        along = p.along if isinstance(p, Point) else m(0)
        base = at.point.along if isinstance(at.point, Point) else m(0)
        return Point(p.across - at.point.across, along - base, p.height - at.point.height)

    return (
        original.hold == current.hold
        and original.seat == current.seat
        and len(original.mounts) == len(current.mounts)
        and all(
            relative(original, a).distance(relative(current, b)) < 1e-9
            for a, b in zip(original.mounts, current.mounts, strict=True)
        )
    )


def fittings(design: Structure[Any] | Line, structure: Structure[Any]) -> Iterator[Item]:
    """Place the selected equipment, filling in schematic strings and yokes."""
    selected = mountings(design)
    drawn = structure.mountings
    originals = {
        i: drawn[i] if drawn else Mounting(at=unit.at) for i, (unit, _) in selected.items()
    }
    aligned = {i for i, (unit, _) in selected.items() if _aligned(originals[i].at, unit.at)}
    covered: set[tuple[int, Owner]] = set()
    for part in structure.components.values():
        index = part.support
        if part.owner in (Owner.TOWER, Owner.FOUNDATION) or index is None:
            if index is not None and structure.supports[index].wire is Wire.JUMPER:
                covered.add((index, Owner.STRING))
            yield from _shapes(part, part.phase)
            continue
        if index not in aligned:
            continue
        unit, label = selected[index]
        original = originals[index]
        if isinstance(design, Line) and not _matches(part, original, unit):
            continue
        shift = Placement.between(point(original.at.point), point(unit.at.point))
        yield from _shapes(part, label if isinstance(design, Line) else part.phase, shift)
        if not isinstance(part.attachment, Stay):
            covered.add((index, part.owner))

    for index, (unit, label) in selected.items():
        if (index, Owner.STRING) not in covered:
            yield from _strings(index, unit, label)
        if (index, Owner.YOKE) not in covered:
            yield from _yoke(index, unit, label)
