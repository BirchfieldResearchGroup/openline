"""Map line hardware to supports in a structure drawing."""

from collections.abc import Iterator
from dataclasses import replace
from typing import Any

from openline.hardware import Mounting
from openline.lines import Line, Phase
from openline.structures import Structure


def phases(line: Line) -> Iterator[tuple[str, Phase]]:
    yield from zip(line.labels, (p for c in line.circuits for p in c.phases), strict=True)


def mountings(
    design: Structure[Any] | Line,
) -> dict[int, tuple[Mounting, str | None]]:
    """Bind equipment by support, independently of circuit order or phase names."""
    if isinstance(design, Structure):
        drawn = design.mountings
        return {
            i: (replace(drawn[i], at=s) if drawn else Mounting(at=s), None)
            for i, s in enumerate(design.supports)
        }

    found: dict[int, tuple[Mounting, str | None]] = {}
    supports = design.structure.supports

    def add(unit: Mounting, phase: str | None) -> None:
        index = supports.index(unit.at)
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
