"""Hardware shared by the drawing, gravity, weather and support equilibrium."""

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

from openline.hardware import Mounting, WireFitting
from openline.lines import Line, Phase
from openline.structures import Structure, Tower
from openline.structures.schedule import Component, Owner, Stay


def phases(line: Line) -> Iterator[tuple[str, Phase]]:
    yield from zip(line.labels, (p for c in line.circuits for p in c.phases), strict=True)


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
                    conductor=phase.conductor,
                ),
                label,
            )
    for shield in design.shields:
        add(Mounting(at=shield.support, conductor=shield.conductor), None)
    return found


def compatible(a: Mounting, b: Mounting) -> bool:
    """Names identify catalog listings, not physical differences."""
    return (
        a.conductor == b.conductor
        and (replace(a.insulator, name=None) if a.insulator else None)
        == (replace(b.insulator, name=None) if b.insulator else None)
        and (replace(a.yoke, name=None) if a.yoke else None)
        == (replace(b.yoke, name=None) if b.yoke else None)
    )


def matches(part: Component, drawn: Mounting, selected: Mounting) -> bool:
    """Retain the permanent fittings on an occupied support, including stay links."""
    if isinstance(part.attachment, Stay):
        return True
    if part.owner in (Owner.CONDUCTOR, Owner.DAMPER):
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
