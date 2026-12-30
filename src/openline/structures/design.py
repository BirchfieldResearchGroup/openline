"""Towers, frames and poles: what is built, and the supports where it holds wires. What a line
hangs at them, its insulator strings and yokes, is the line's (``openline.hardware``).

Coordinates run across the line, along it, and up from the structure datum.
``at(height)`` places supports with the datum at ``height`` above ground."""

import math
import re
from abc import ABC
from collections.abc import Callable, Mapping
from dataclasses import replace
from functools import cached_property
from types import MappingProxyType
from typing import Self, cast

from openline import hardware
from openline.materials import Concrete, Steel, Wood
from openline.records import Design, Missing, Record
from openline.structures.components import Component
from openline.structures.connections import Connection, Inventory
from openline.structures.geometry import Point
from openline.structures.members import Bar, Beam, Davit, Member, PoleProfile, Truss
from openline.structures.panels import Base, Body, Crossarm, Head, Leg, Part, Peak
from openline.structures.schedule import Piece, Schedule
from openline.structures.supports import Hold, Support, Wire
from openline.units import Angle, Length, Voltage

__all__ = [
    "Datum",
    "Envelope",
    "Frame",
    "Ground",
    "LineAngle",
    "LowestCrossarm",
    "LowestPhase",
    "Pole",
    "PoleTop",
    "Structure",
    "Tower",
]


class Datum(Record, ABC, kw_only=False):
    """Coordinate reference and installation heights; an empty tuple leaves heights to the line."""

    heights: tuple[Length, ...]
    """The heights above the ground it is built at."""

    def __str__(self) -> str:
        what = re.sub(r"(?<!^)(?=[A-Z])", " ", type(self).__name__).lower()
        return f"{what} at {'; '.join(map(str, self.heights))}" if self.heights else what


class Ground(Datum):
    """The nominal ground level, raised by each body extension it is built with: 0 m nominal, 3 m
    for a 3 m extension."""


class LowestCrossarm(Datum):
    """The underside of its lowest crossarm."""


class LowestPhase(Datum):
    """The center of the lowest phase conductor at the structure."""


class PoleTop(Datum):
    """The tops of its poles."""


class LineAngle(Record, kw_only=False):
    """The smallest and largest line angle a structure takes."""

    low: Angle
    """The smallest."""
    high: Angle
    """The largest."""

    def __post_init__(self) -> None:
        if not 0 <= self.low.si <= self.high.si <= math.pi:
            raise ValueError("line angles must be ordered between 0 and 180 degrees")

    def __str__(self) -> str:
        return f"{self.low} to {self.high}"


def _order(support: Support) -> tuple[float, float]:
    """Top down, then left to right."""
    return -support.point.height.si, support.point.across.si


class Structure[D: Datum](Design):
    """A structure that holds wires: its framing, and the supports where it holds them."""

    name: str
    """Its catalog name."""
    datum: D
    """What its heights are measured from, and the heights it is built at."""
    voltages: tuple[Voltage, ...]
    """The voltage classes it is rated for, between phases: 34.5, 46 and 69 kV; none where none
    is given."""
    line_angles: tuple[LineAngle, ...]
    """The line angles it takes; none where none is given."""
    supports: tuple[Support, ...]
    """Where it holds wires, from the top down, then left to right."""
    circuit_voltages: tuple[Voltage, ...] = ()
    """The voltage of each numbered circuit, where its circuits' voltages differ."""
    aliases: tuple[str, ...] = ()
    """Other names for this design, where given."""

    mountings: tuple["hardware.Mounting", ...] = ()
    """Equipment in the detail drawing, in support order where supplied."""
    inventory: Inventory | Callable[[Self, Length | None], Inventory] | None = None
    """A physical drawing or a builder taking this structure and an optional datum height."""

    def __post_init__(self) -> None:
        order = [_order(support) for support in self.supports]
        if order != sorted(order):
            raise ValueError(f"{self.name}: supports run from the top down, then left to right")
        numbers = {support.circuit for support in (*self.phases, *self.jumpers)}
        if None not in numbers and numbers != set(range(1, len(numbers) + 1)):
            raise ValueError(f"{self.name}: circuits are numbered from 1 without gaps")
        if self.circuit_voltages and (
            numbers != set(range(1, len(self.circuit_voltages) + 1))
            or set(self.voltages) != set(self.circuit_voltages)
        ):
            raise ValueError("circuit voltages must cover each numbered circuit and voltage")

        if self.mountings and (
            len(self.mountings) != len(self.supports)
            or any(
                a.at.wire is not b.wire for a, b in zip(self.mountings, self.supports, strict=True)
            )
        ):
            raise ValueError("mountings must match the structure's supports in order")
        self._check(self.inventory if isinstance(self.inventory, Inventory) else None)

    @cached_property
    def _part_schedules(self) -> tuple[Schedule, ...]:
        return tuple(p.construction for p in self.parts if isinstance(p.construction, Schedule))

    def _check(self, inventory: Inventory | None) -> None:
        if inventory is not None and inventory.schedules and self._part_schedules:
            raise ValueError("supply schedules in the inventory or on individual parts")
        schedules = self._part_schedules or (inventory.schedules if inventory else ())
        pieces = {p.mark: p for s in schedules for p in s.pieces}
        if len(pieces) != sum(len(s.pieces) for s in schedules):
            raise ValueError("piece marks must be unique across structure parts")
        if inventory is not None:
            inventory.check(pieces, self.supports)

    @cached_property
    def _pieces(self) -> dict[str, Piece]:
        return {p.mark: p for s in self.schedules for p in s.pieces}

    @property
    def pieces(self) -> Mapping[str, Piece]:
        """Its scheduled members by piece mark."""
        return MappingProxyType(self._pieces)

    @property
    def working_lines(self) -> Mapping[str, Member]:
        """Scheduled axes, or named bars of a spatial truss without a schedule."""
        if self.pieces:
            return self.pieces
        bars: dict[str, Member] = {}
        for i, part in enumerate(self.parts, 1):
            truss = part.construction
            if not isinstance(truss, Truss) or truss.face is not None:
                return MappingProxyType({})
            for j, bar in enumerate(truss.bars, 1):
                if bar.face is not None:
                    return MappingProxyType({})
                bars[f"bar/{i}/{j}"] = bar
        return MappingProxyType(bars)

    @cached_property
    def _inventory(self) -> Inventory:
        if callable(self.inventory):
            local = cast(Self, self.reference_installation)
            if local is not self:
                return local._inventory
            inventory = self.inventory(local, None)
            self._check(inventory)
            return inventory
        return self.inventory or Inventory()

    @property
    def components(self) -> Mapping[str, Component]:
        """Its other parts by mark."""
        return self._inventory.by_mark

    @cached_property
    def connections(self) -> tuple[Connection, ...]:
        """Its connections in drawing order."""
        if self.inventory is None and not self.schedules and (bars := self.working_lines):
            return Inventory.at_ends(bars).connections
        return self._inventory.connections

    @property
    def schedules(self) -> tuple[Schedule, ...]:
        """Marked members grouped by their schedule on the drawing."""
        return self._part_schedules or self._inventory.schedules

    def installed(self, height: Length) -> Self:
        """Resolve a height-dependent drawing in local coordinates for a line."""
        if callable(self.inventory):
            return replace(self, inventory=self.inventory(self, height))
        return self

    @property
    def names(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)

    @property
    def title(self) -> str:
        return ", ".join(self.names)

    @property
    def order(self) -> str:
        """Structure name, used for catalog sorting."""
        return self.name

    @property
    def reference_installation(self) -> Self:
        """The catalog reference installation in the structure coordinate system."""
        return self

    @property
    def parts(self) -> tuple[Part, ...]:
        """Tower parts in order from the legs up."""
        return ()

    @property
    def phases(self) -> tuple[Support, ...]:
        """Where it holds phase conductors."""
        return tuple(s for s in self.supports if s.wire is Wire.PHASE)

    @property
    def shields(self) -> tuple[Support, ...]:
        """Where it holds shield wires."""
        return tuple(s for s in self.supports if s.wire is Wire.SHIELD)

    @property
    def jumpers(self) -> tuple[Support, ...]:
        """Where it holds the jumpers of phases it takes the pull of."""
        return tuple(s for s in self.supports if s.wire is Wire.JUMPER)

    @property
    def circuits(self) -> tuple[tuple[Support, ...], ...]:
        """The phase supports of each circuit, in circuit order."""
        numbers = {support.circuit for support in self.phases}
        if None in numbers:
            raise Missing(f"the drawing of {self.name} does not settle its circuits")
        ordered = sorted(n for n in numbers if n is not None)
        return tuple(tuple(s for s in self.phases if s.circuit == n) for n in ordered)

    @property
    def tension(self) -> bool:
        """Whether it takes the pull of any phase."""
        return any(support.hold is Hold.STRAIN for support in self.phases)

    def rated(self, circuit: int | None = None) -> tuple[Voltage, ...]:
        """Voltage classes of the structure, or of one of its numbered circuits."""
        if circuit is None:
            return self.voltages
        if type(circuit) is not int or not any(
            s.circuit == circuit and s.wire is not Wire.SHIELD for s in self.supports
        ):
            raise ValueError(f"{self.name} has no circuit {circuit}")
        return (self.circuit_voltages[circuit - 1],) if self.circuit_voltages else self.voltages

    def at(self, height: Length) -> tuple[Support, ...]:
        """Its supports with its datum at ``height`` above ground."""
        return tuple(support.raised(height) for support in self.supports)


class Envelope(Record, kw_only=False):
    """Physical limits of a tower's front elevation, including the outer steel."""

    left: Length
    """Leftmost offset from the centerline."""
    right: Length
    """Rightmost offset from the centerline."""
    top: Length
    """Height of the top above the datum."""

    def __post_init__(self) -> None:
        if not self.left < self.right or not all(
            math.isfinite(v.si) for v in (self.left, self.right, self.top)
        ):
            raise ValueError("invalid tower envelope")

    @property
    def width(self) -> Length:
        """Overall width across the line."""
        return self.right - self.left


class Tower[D: Datum](Structure[D]):
    """A lattice tower, by its parts."""

    envelope: Envelope | None = None
    """Overall extent where the drawing specifies it separately from working points."""
    bases: tuple[Base, ...]
    """How wide it stands on the ground, at each height it gives."""
    body: tuple[Body, ...]
    """Its body."""
    legs: tuple[Leg, ...]
    """Its legs."""
    head: tuple[Head, ...]
    """Its head, joining its body, crossarms and peaks."""
    crossarms: tuple[Crossarm, ...]
    """Its crossarms."""
    peaks: tuple[Peak, ...]
    """Its peaks, holding its shield wires."""

    @property
    def parts(self) -> tuple[Part, ...]:
        return (*self.legs, *self.body, *self.head, *self.crossarms, *self.peaks)


class Pole[M: Wood | Steel | Concrete, D: Datum](Structure[D]):
    """One pole, upright on the centerline, its crossarms holding the wires."""

    material: type[M]
    """What the pole is made of."""
    crossarms: tuple[Beam[Wood | Steel] | Davit, ...]
    """Its crossarms, including any davits measured from the pole face."""
    braces: tuple[Beam[Wood | Steel] | Bar, ...] = ()
    """Brace axes between framing connections, with beam sections where specified."""
    profile: PoleProfile | None = None
    """The taper of this pole over its measured length, when specified."""
    reference_pole: PoleProfile | None = None
    """A pole its figures are drawn on, where its drawing leaves the pole to the line."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if (self.profile or self.reference_pole) and not isinstance(self.datum, PoleTop):
            raise ValueError("a tapered pole needs a pole-top datum")

    @cached_property
    def reference_installation(self) -> Self:
        profile = self.profile or self.reference_pole
        if profile and self.unlocated:
            return self.fitted(profile)
        return self

    @property
    def davit_radii(self) -> dict[Davit, Length]:
        """The local pole radius at each davit a support locates."""
        mounts = [
            point
            for support in self.phases
            if support.hold is Hold.SUSPENSION
            for point in (support.mounts or (support.point,))
            if isinstance(point, Point)
        ]
        radii = {}
        for arm in self.crossarms:
            if not isinstance(arm, Davit):
                continue
            for index, point in enumerate(mounts):
                if (
                    point.height == arm.height
                    and point.along.si == 0
                    and point.across.si * arm.reach.si > 0
                    and abs(point.across) > abs(arm.reach)
                ):
                    radii[arm] = abs(point.across) - abs(arm.reach)
                    mounts.pop(index)
                    break
        return radii

    @property
    def unlocated(self) -> tuple[Davit, ...]:
        """Its davits no support locates: where they hold their wires depends on the pole."""
        located = self.davit_radii
        return tuple(a for a in self.crossarms if isinstance(a, Davit) and a not in located)

    def fitted(self, radius: Length | PoleProfile) -> Self:
        """Locate the remaining davits. A profile also supplies the shaft over its measured
        length. A local radius locates mounts alone."""
        mounts = (
            arm.mount(
                face_radius=radius.radius(-arm.height)
                if isinstance(radius, PoleProfile)
                else radius
            )
            for arm in self.unlocated
        )
        return replace(
            self,
            supports=tuple(sorted((*self.supports, *mounts), key=_order)),
            profile=radius if isinstance(radius, PoleProfile) else self.profile,
            reference_pole=None,
        )


class Frame[M: Wood | Steel | Concrete, D: Datum](Structure[D]):
    """Upright poles joined by crossarms: two make an H-frame."""

    material: type[M]
    """What its poles are made of."""
    poles: tuple[Point, ...]
    """The top of each pole."""
    crossarms: tuple[Beam[Wood | Steel], ...]
    """Its crossarms."""
    braces: tuple[Beam[Wood | Steel] | Bar, ...] = ()
    """Brace axes between framing connections, with beam sections where specified."""
