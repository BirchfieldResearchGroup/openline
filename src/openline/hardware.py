"""Hardware that holds a line's conductors at a structure's supports: insulator strings, and the
yokes that hold a bundle's conductors."""

import math
from collections.abc import Iterable, Sequence
from typing import Literal

from openline.materials import Glass, Porcelain
from openline.records import Design, Record
from openline.structures.supports import Hold, Support, VSeat
from openline.units import Angle, Force, Length, Voltage, degrees, m, mm

__all__ = [
    "Armour",
    "Bundle",
    "Clamp",
    "CompositeString",
    "Damper",
    "DiscString",
    "Fitting",
    "Fittings",
    "Hardware",
    "InsulatorString",
    "Mounting",
    "Ring",
    "Spacer",
    "WireFitting",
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


class WireFitting(Record):
    """A fitting selected for one nominal wire diameter."""

    diameter: Length
    """Diameter of the wire it fits."""

    def __post_init__(self) -> None:
        if not isinstance(self.diameter, Length) or not 0 < self.diameter.si < math.inf:
            raise ValueError("wire diameter must be a positive finite length")

    def fits(self, diameter: Length) -> bool:
        """Whether the wire has the specified nominal size."""
        return math.isclose(self.diameter.si, diameter.si, rel_tol=0, abs_tol=1e-9)


class Clamp(WireFitting):
    """A suspension or shield clamp at a support."""


class Armour(WireFitting):
    """One protective rod wrapped around a wire."""

    rod_diameter: Length
    """Outside diameter of the rod."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if not isinstance(self.rod_diameter, Length) or not 0 < self.rod_diameter.si < math.inf:
            raise ValueError("armour rod diameter must be positive and finite")


class Damper(WireFitting):
    """A vibration damper on a single wire."""


class Spacer(WireFitting):
    """A spacer between the subconductors of one bundle."""

    bundle: Bundle
    """The bundle the spacer holds."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.bundle.count < 2:
            raise ValueError("a spacer requires at least two subconductors")


class Ring(Record):
    """A field control ring. The component sweep defines its path and placement."""

    purpose: Literal["grading", "shielding"]
    """Grade the field at a string end or shield the bundle fittings."""
    tube_diameter: Length
    """Outside diameter of the tube forming the ring."""

    def __post_init__(self) -> None:
        if self.purpose not in ("grading", "shielding"):
            raise ValueError("unknown ring purpose")
        if not isinstance(self.tube_diameter, Length) or not 0 < self.tube_diameter.si < math.inf:
            raise ValueError("ring tube diameter must be positive and finite")


type Fitting = Clamp | Armour | Damper | Spacer | Ring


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
        return (
            self.suits(support)
            and support.seat is None
            and (self.design_length is not None or not support.hangs)
        )


class CompositeString(InsulatorString):
    """A composite-insulator assembly, including its end fittings."""

    design_length: Length

    def __post_init__(self) -> None:
        super().__post_init__()


class Fittings(Record, kw_only=False):
    """Lengths along a V-string leg outside the disc stack."""

    tower_end: Length
    """From the tower pin to the first disc."""
    line_end: Length
    """From the last disc to the yoke pin."""

    def __post_init__(self) -> None:
        if not all(0 <= v.si < math.inf for v in (self.tower_end, self.line_end)):
            raise ValueError("invalid fitting length")


class DiscString(InsulatorString):
    """A string of suspension discs with its hardware."""

    discs: int
    """Number of discs."""
    diameter: Length | None = None
    """Disc diameter, when specified."""
    length: Length | None = None
    """Length of the stacked discs, when specified."""
    fittings: Fittings | None = None
    """End fittings when the two pins and the stack define a V-string leg."""
    material: type[Glass | Porcelain] | None = None
    """The insulating material of the discs, where given."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.fittings is not None and (
            self.hold is not Hold.SUSPENSION
            or self.length is None
            or self.design_length is not None
        ):
            raise ValueError("a fitted V-string needs a suspension stack without a design length")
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
    def pitch(self) -> Length | None:
        """Axial length per disc when the stack length is known."""
        return self.length / self.discs if self.length is not None else None

    @property
    def span(self) -> Length:
        """Overall length including known fittings, or just the stack when given alone."""
        if self.design_length is not None:
            return self.design_length
        assert self.length is not None
        if self.fittings is not None:
            return self.fittings.tower_end + self.length + self.fittings.line_end
        return self.length

    def fits(self, support: Support) -> bool:
        """Whether it can hold the wire at ``support``, its discs fitting each string the
        structure fixes there."""
        if self.fittings is not None:
            return (
                self.suits(support)
                and support.seat is not None
                and all(math.isclose(self.span.si, g.si, abs_tol=1e-6) for g in support.legs)
            )
        return super().fits(support) and (
            self.length is None or all(self.length <= g for g in support.legs)
        )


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
    pin_spacing: Length | None = None
    """Spacing of distinct V-string pins above the top row, where specified."""
    strength: Force | None = None
    """Its rated ultimate load, where given."""

    def __post_init__(self) -> None:
        if self.pin_spacing is not None and (
            self.serves is not Hold.V_STRING or not 0 < self.pin_spacing.si < math.inf
        ):
            raise ValueError("invalid yoke pin spacing")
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

    @property
    def seat(self) -> VSeat | None:
        """Lower pin positions relative to the bundle center for a two-pin V."""
        if self.pin_spacing is None:
            return None
        assert self.drop is not None
        return VSeat(self.pin_spacing, self.drop + max(z for _, z in self.bundle.offsets()))

    def fits(self, support: Support) -> bool:
        """Match the support type and both dimensions of its seat, where specified."""
        if not self.suits(support):
            return False
        a, b = self.seat, support.seat
        if a is None or b is None:
            return a is b
        return math.isclose(a.spacing.si, b.spacing.si, abs_tol=1e-9) and math.isclose(
            a.rise.si, b.rise.si, abs_tol=1e-9
        )


class Mounting(Record):
    """The support and equipment a set of detail shapes was drawn for.

    The original attachment points locate the shapes even if a new installation moves
    the support. A line selects its own hardware independently of this drawing.
    """

    at: Support
    """The support in the drawing's coordinates."""
    insulator: InsulatorString | None = None
    """The insulator string shown, where identified."""
    yoke: Yoke | None = None
    """The bundle yoke shown, where identified."""
    diameter: Length | None = None
    """Diameter of the wire the fittings are drawn around."""

    def __post_init__(self) -> None:
        if self.diameter is not None and not 0 < self.diameter.si < math.inf:
            raise ValueError("a mounting needs a positive finite wire diameter")
        for fitting in (self.insulator, self.yoke):
            if fitting is not None and not fitting.fits(self.at):
                raise ValueError(f"{fitting.title} does not fit the drawn support")

    def __str__(self) -> str:
        return ", ".join(
            [str(self.at), *(h.title for h in (self.insulator, self.yoke) if h is not None)]
        )


def bundled(
    supports: Sequence[Support], yokes: Iterable[Yoke]
) -> tuple[tuple[Yoke | None, ...], ...]:
    """Each way to hold the phases at ``supports``, a yoke for each or none: one conductor at
    each when no seat requires a yoke, then each bundle that fits every support, using
    the first compatible yoke at each."""
    yokes = tuple(yokes)
    found: list[tuple[Yoke | None, ...]] = []
    if all(s.seat is None for s in supports):
        found.append(tuple(None for _ in supports))
    for bundle in dict.fromkeys(yoke.bundle for yoke in yokes):
        each = tuple(
            next((y for y in yokes if y.bundle == bundle and y.fits(at)), None) for at in supports
        )
        if supports and all(each):
            found.append(each)
    return tuple(found)
