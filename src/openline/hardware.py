"""Hardware that holds a line's conductors at a structure's supports: insulator strings, and the
yokes that hold a bundle's conductors."""

import math
from collections.abc import Iterable, Sequence

from openline.records import Design, Record
from openline.structures.supports import Hold, Support
from openline.units import Angle, Force, Length, Voltage, degrees, m, mm

__all__ = [
    "Bundle",
    "CompositeString",
    "DiscString",
    "Hardware",
    "InsulatorString",
    "Yoke",
    "bundled",
]


class Bundle(Record, kw_only=False):
    """How a phase's conductors lie where they are held: ``count`` of them equally spaced on a
    circle, ``spacing`` apart, a level side uppermost unless turned. ``Bundle(1)`` is one
    conductor; ``Bundle(2, inch(18))`` two side by side; ``Bundle(3, inch(18))`` three, the
    third below the two."""

    count: int
    """How many conductors."""
    spacing: Length | None = None
    """The distance between neighbors; none for one conductor."""
    rotation: Angle = degrees(0)
    """How far it is turned, counterclockwise, from lying with a level side uppermost."""

    def __post_init__(self) -> None:
        if self.count < 1:
            raise ValueError("a bundle needs one conductor or more")
        if (self.count > 1) != (self.spacing is not None) or (
            self.spacing is not None and not self.spacing.si > 0
        ):
            raise ValueError("a bundle's conductors need a positive spacing, and one none")

    def offsets(self) -> tuple[tuple[Length, Length], ...]:
        """Each conductor's place about the bundle's center: across, and up."""
        if self.spacing is None:
            return ((m(0), m(0)),)
        radius = self.spacing.si / (2 * math.sin(math.pi / self.count))
        start = self.rotation.si + math.pi / 2 - math.pi / self.count
        turns = (start + 2 * math.pi * k / self.count for k in range(self.count))
        return tuple((m(radius * math.cos(t)), m(radius * math.sin(t))) for t in turns)

    def __str__(self) -> str:
        """``1 conductor``; ``2 conductors, 457.2 mm apart``."""
        if self.spacing is None:
            return "1 conductor"
        return f"{self.count} conductors, {self.spacing.to(mm):.4g} mm apart"


class Hardware(Design):
    """A catalog design for line hardware."""


class InsulatorString(Hardware):
    """An insulator string with its hardware, from a support's fitting to its conductor; one
    known by its length alone: ``InsulatorString(hold=Hold.SUSPENSION, design_length=m(2.15))``."""

    name: str | None = None
    """Its name, where its document gives one."""
    voltage: Voltage | None = None
    """The voltage class it is made for, between phases."""
    hold: Hold
    """How it holds a wire: hanging, at a suspension or V-string support, or in line with it, at
    a strain support."""
    design_length: Length | None = None
    """From its support's fitting to one conductor in its clamp, hardware included. A string
    drawn on a structure may omit it."""

    def __post_init__(self) -> None:
        if self.hold not in (Hold.SUSPENSION, Hold.STRAIN):
            raise ValueError("an insulator string hangs a wire or takes its pull")
        length = self.design_length
        if length is not None and not (math.isfinite(length.si) and length.si > 0):
            raise ValueError("an insulator string's design length is positive and finite")

    @property
    def names(self) -> tuple[str, ...]:
        return (self.name,) if self.name else ()

    @property
    def title(self) -> str:
        """Display name: ``DA, 110 kV, strain``."""
        voltage = str(self.voltage) if self.voltage else ""
        return ", ".join(filter(None, (self.name, voltage, str(self.hold))))

    @property
    def span(self) -> Length:
        """Overall dimension of the assembly."""
        if self.design_length is None:
            raise ValueError("the assembly needs a design length")
        return self.design_length

    @property
    def order(self) -> float:
        return self.span.si

    def suits(self, support: Support) -> bool:
        """Whether it holds a wire as ``support`` does: hanging, at a suspension or V-string
        support; in line with it, at a strain support."""
        if self.hold is Hold.SUSPENSION:
            return support.hold in (Hold.SUSPENSION, Hold.V_STRING)
        return support.hold is Hold.STRAIN

    def fits(self, support: Support) -> bool:
        """Whether it can hold the wire at ``support``: it suits it, and gives its design length
        where the wire hangs from it."""
        return self.suits(support) and (self.design_length is not None or not support.hangs)


class CompositeString(InsulatorString):
    """A composite-insulator assembly, including its end fittings."""

    design_length: Length

    def __post_init__(self) -> None:
        super().__post_init__()


class DiscString(InsulatorString):
    """A string of suspension discs with its hardware."""

    discs: int
    """Number of discs."""
    diameter: Length | None = None
    """Disc diameter, when specified."""
    length: Length | None = None
    """Length of the stacked discs, when specified."""

    def __post_init__(self) -> None:
        super().__post_init__()
        sizes = (v.si for v in (self.diameter, self.length) if v is not None)
        if self.discs < 1 or any(not math.isfinite(v) or v <= 0 for v in sizes):
            raise ValueError("a disc string needs discs and positive finite dimensions")
        if self.design_length is None and self.length is None:
            raise ValueError("a disc string needs a design length or a stacked length")
        if (
            self.design_length is not None
            and self.length is not None
            and self.design_length < self.length
        ):
            raise ValueError("a disc string's design length includes its discs")

    @property
    def title(self) -> str:
        """Display name: ``TM-1A, 12 discs, 230 kV``."""
        voltage = str(self.voltage) if self.voltage is not None else ""
        return ", ".join(filter(None, (self.name, f"{self.discs} discs", voltage)))

    @property
    def span(self) -> Length:
        """Overall length, or the disc stack length where only the stack is drawn."""
        if self.design_length is not None:
            return self.design_length
        assert self.length is not None
        return self.length

    def fits(self, support: Support) -> bool:
        """Whether it can hold the wire at ``support``, its discs fitting each string the
        structure fixes there."""
        stack = self.length
        return super().fits(support) and (stack is None or all(stack <= g for g in support.legs))


class Yoke(Hardware):
    """A plate at the line end of one insulator string or more that holds each conductor of a
    bundle in its own clamp:
    ``Yoke(bundle=Bundle(2, inch(18)), hold=Hold.SUSPENSION, drop=inch(6.38))``."""

    name: str | None = None
    """Its catalog number, where it has one."""
    bundle: Bundle
    """The conductors it holds, and how they lie."""
    hold: Hold
    """How it holds them: hung below its strings, or in line with them, at a strain support."""
    strings: int = 1
    """How many insulator strings it takes: two at a V."""
    drop: Length | None = None
    """How much lower it hangs its bundle's top row than one conductor held at the same
    support; none at a strain support, where the bundle lies about the string's end."""
    strength: Force | None = None
    """Its rated ultimate load, where given."""

    def __post_init__(self) -> None:
        if self.bundle.count < 2:
            raise ValueError("a yoke holds two conductors or more")
        if self.hold not in (Hold.SUSPENSION, Hold.STRAIN) or self.strings < 1:
            raise ValueError("a yoke takes one insulator string or more, hanging or in line")
        hangs = self.hold is Hold.SUSPENSION
        if hangs and self.strings > 2:
            raise ValueError("a suspension yoke takes one string, or two at a V")
        if hangs != (self.drop is not None) or (
            self.drop is not None and not (math.isfinite(self.drop.si) and self.drop.si >= 0)
        ):
            raise ValueError(
                "a suspension yoke hangs its bundle a drop of zero or more; a strain one none"
            )

    @property
    def names(self) -> tuple[str, ...]:
        return (self.name,) if self.name else ()

    @property
    def title(self) -> str:
        """Display name: ``Y2TT050S1800, 2 conductors, 457.2 mm apart, suspension``."""
        return ", ".join(filter(None, (self.name, str(self.bundle), str(self.serves))))

    @property
    def order(self) -> float:
        """Its conductors, then their spacing in meters."""
        assert self.bundle.spacing is not None
        return self.bundle.count + self.bundle.spacing.si

    @property
    def serves(self) -> Hold:
        """The supports it holds a bundle at: a suspension yoke of one string, suspension
        supports; of two, V-string supports; a strain yoke, strain supports."""
        if self.hold is Hold.SUSPENSION and self.strings == 2:
            return Hold.V_STRING
        return self.hold

    def suits(self, support: Support) -> bool:
        """Whether it holds a bundle as ``support`` does (``serves``)."""
        return support.hold is self.serves

    def fits(self, support: Support) -> bool:
        """Whether it can hold its bundle at ``support``: it suits it."""
        return self.suits(support)


def bundled(
    supports: Sequence[Support], yokes: Iterable[Yoke]
) -> tuple[tuple[Yoke | None, ...], ...]:
    """Each way to hold the phases at ``supports``, a yoke for each or none: one conductor at
    each, then each bundle that one of ``yokes`` fitting each support holds, the first that
    does at each."""
    yokes = tuple(yokes)
    found: list[tuple[Yoke | None, ...]] = [tuple(None for _ in supports)]
    for bundle in dict.fromkeys(yoke.bundle for yoke in yokes):
        each = tuple(
            next((y for y in yokes if y.bundle == bundle and y.fits(at)), None) for at in supports
        )
        if supports and all(each):
            found.append(each)
    return tuple(found)
