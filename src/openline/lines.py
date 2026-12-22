"""Line geometry, stringing conditions, and circuits. Lines are user-defined."""

from collections.abc import Iterable
from itertools import pairwise
from typing import Any

from openline.conductors import Conductor, WireSpec
from openline.environment import Earth
from openline.hardware import Bundle, InsulatorString, Yoke
from openline.records import Record
from openline.structures import Structure
from openline.structures.geometry import Point, TransversePoint
from openline.structures.supports import Support, Wire
from openline.units import Force, Length, Temperature, Voltage

_ONE = Bundle(1)  # a phase of one conductor

__all__ = [
    "Circuit",
    "Hanging",
    "Line",
    "Phase",
    "Placed",
    "Shield",
    "Strung",
]


class Strung(Record, kw_only=False):
    """Horizontal tension and temperature after creep: ``Strung(kn(28), celsius(15))``.

    All materials are assumed to have equal strain at this condition."""

    tension: Force
    """Its horizontal tension."""
    temperature: Temperature
    """The temperature it has that tension at."""


class Placed(Record, kw_only=False):
    """A wire of a radius at a point of a line's cross-section, the point's height above the
    earth: ``Placed(DRAKE.diameter / 2, Point(m(-5), m(0), m(20)))``."""

    radius: Length
    """Its outside radius."""
    point: Point
    """Where it is: across the line, and its height above the earth."""


class Hanging(Record):
    """A wire of a line at its mean height along the span, from
    :func:`~openline.electrical.wires`: the geometry of :func:`~openline.electrical.impedance`
    and :func:`~openline.electrical.admittance`."""

    conductor: Conductor | WireSpec
    """What it is strung with: a phase's subconductor, or a shield wire."""
    phase: str | None
    """Its phase's label, such as ``main.A``; none for a shield wire."""
    placed: Placed
    """Its radius, and its point at its mean height."""


class Phase(Record):
    """A phase's conductors, the supports that hold them and the hardware they are held with,
    and how each conductor is strung."""

    conductor: Conductor | WireSpec
    """Each of its conductors."""
    supports: tuple[Support, ...]
    """Its supports: one, or a strain structure's two, the wire midway between them."""
    strung: Strung
    """How each of its conductors is strung, which with its weight and the temperature sets the
    catenary it hangs in."""
    insulator: InsulatorString | None = None
    """Its string at each support; none where a string does not set where the wire is held: in
    a clamp, on a post or pin, or at a common pin. A seated V requires both legs."""
    yoke: Yoke | None = None
    """What holds its conductors as a bundle at each support, if bundled."""
    spacers: tuple[Length, ...] = ()
    """Bundle spacer distances along the span from the first structure."""

    def __post_init__(self) -> None:
        if not self.supports:
            raise ValueError("a phase needs a support")
        if self.spacers and self.yoke is None:
            raise ValueError("spacers require a bundle")
        for support in self.supports:
            if support.wire is not Wire.PHASE:
                raise ValueError(f"a phase is held at a phase support, not a {support.wire}'s")
            if support.seat is not None and (self.yoke is None or self.insulator is None):
                raise ValueError("a fixed seat needs the strings and yoke")
            if self.insulator is None and support.hangs:
                raise ValueError("a phase hung from a suspension support needs its string")
            for hardware in (self.insulator, self.yoke):
                if hardware is not None and not hardware.fits(support):
                    raise ValueError(f"{hardware.title} does not fit a {support.hold} support")

    @property
    def bundle(self) -> Bundle:
        """How its conductors lie: its yoke's bundle, or one conductor."""
        return self.yoke.bundle if self.yoke is not None else _ONE

    @property
    def held(self) -> tuple[TransversePoint, ...]:
        """Where each of its conductors is held, across and up from the structure's datum:
        midway between its supports (``Support.held``)."""
        each = [support.held(self.insulator, self.yoke) for support in self.supports]
        return tuple(
            TransversePoint(
                sum((p.across for p in points[1:]), points[0].across) / len(points),
                sum((p.height for p in points[1:]), points[0].height) / len(points),
            )
            for points in zip(*each, strict=True)
        )


class Circuit(Record):
    """The phases of a circuit, in their order."""

    phases: tuple[Phase, ...]
    """Its phases."""
    labels: tuple[str, ...] = ()
    """Phase names in the same order; ABC by default for a three-phase circuit."""
    name: str | None = None
    """Optional circuit name, used in result labels such as west.A."""
    voltage: Voltage | None = None
    """Its operating voltage between phases, where given."""

    voltage_class: Voltage | None = None
    """Selected equipment class. When omitted, the operating voltage sets the class."""

    def __post_init__(self) -> None:
        if self.name is not None and (not self.name or "." in self.name):
            raise ValueError("a circuit name must be nonempty and contain no dots")
        labels = self.labels or (
            tuple("ABC")
            if len(self.phases) == 3
            else tuple(str(i + 1) for i in range(len(self.phases)))
        )
        if len(labels) != len(self.phases) or len(set(labels)) != len(labels):
            raise ValueError("each phase needs one distinct label")
        if any(not label or "." in label for label in labels):
            raise ValueError("phase labels must be nonempty and contain no dots")
        object.__setattr__(self, "labels", labels)

    @classmethod
    def uniform(
        cls,
        conductor: Conductor | WireSpec,
        at: Iterable[Support | tuple[Support, ...]],
        strung: Strung,
        *,
        insulator: InsulatorString | None = None,
        yoke: Yoke | None = None,
        spacers: tuple[Length, ...] = (),
        voltage: Voltage | None = None,
        voltage_class: Voltage | None = None,
        labels: tuple[str, ...] = (),
        name: str | None = None,
    ) -> "Circuit":
        """The same conductors, on the same hardware, at each phase support, in order.

        A tuple groups the strain supports of one phase. Tension is per conductor.
        """
        phases = tuple(
            Phase(
                conductor=conductor,
                supports=given if isinstance(given, tuple) else (given,),
                strung=strung,
                insulator=insulator,
                yoke=yoke,
                spacers=spacers,
            )
            for given in at
        )
        return cls(
            phases=phases, labels=labels, name=name, voltage=voltage, voltage_class=voltage_class
        )


class Shield(Record):
    """A shield wire, grounded at the structure."""

    conductor: Conductor | WireSpec
    """What it is strung with."""
    support: Support
    """Its support."""
    strung: Strung
    """How it is strung, which with its weight and the temperature sets the catenary it hangs
    in."""
    dampers: tuple[Length, ...] = ()
    """Damper distances along the span from the first structure."""

    @classmethod
    def each(
        cls,
        conductor: Conductor | WireSpec,
        at: Iterable[Support],
        strung: Strung,
        *,
        dampers: tuple[Length, ...] = (),
    ) -> tuple["Shield", ...]:
        """Place the same grounded shield wire at each supplied support."""
        return tuple(
            cls(conductor=conductor, support=s, strung=strung, dampers=dampers) for s in at
        )


class Line(Record):
    """Conductors on a structure across a level span, with the structure datum at ``height``.
    Each phase is held at the structure's supports on its own hardware (``Phase``)."""

    structure: Structure[Any]
    """The structure."""
    height: Length
    """How high above the earth the structure's datum stands: one of its datum's heights, where
    it gives any."""
    span: Length
    """The length of the span, between structures alike."""
    circuits: tuple[Circuit, ...]
    """Its circuits."""
    shields: tuple[Shield, ...]
    """Its shield wires; none where it has none."""
    earth: Earth
    """The earth under it."""

    @property
    def circuit_names(self) -> tuple[str, ...]:
        """Circuit names: explicit names, or main for one circuit and 1, 2, ... otherwise."""
        return tuple(
            circuit.name or ("main" if len(self.circuits) == 1 else str(i + 1))
            for i, circuit in enumerate(self.circuits)
        )

    @property
    def labels(self) -> tuple[str, ...]:
        """Electrical matrix labels, in circuit and phase order."""
        return tuple(
            f"{name}.{phase}"
            for name, circuit in zip(self.circuit_names, self.circuits, strict=True)
            for phase in circuit.labels
        )

    def __post_init__(self) -> None:
        if len(set(self.circuit_names)) != len(self.circuits):
            raise ValueError("circuit names must be distinct; name each circuit explicitly")
        name, datum = self.structure.name, self.structure.datum
        if datum.heights and self.height not in datum.heights:
            raise ValueError(f"{name} is not built at {self.height}; its {datum}")

        def check_stations(stations: tuple[Length, ...]) -> None:
            if any(not 0 < x.si < self.span.si for x in stations) or any(
                a >= b for a, b in pairwise(stations)
            ):
                raise ValueError("accessory positions must increase within the span")

        held = self.structure.supports  # searched in order: a structure's own supports match first
        for circuit in self.circuits:
            for phase in circuit.phases:
                check_stations(phase.spacers)
                if any(support not in held for support in phase.supports):
                    raise ValueError(f"{name} holds no phase there")
        for shield in self.shields:
            check_stations(shield.dampers)
            if shield.support not in held or shield.support.wire is not Wire.SHIELD:
                raise ValueError(f"{name} holds no shield wire there")
