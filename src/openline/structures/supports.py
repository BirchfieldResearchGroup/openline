"""Where a structure holds its wires, and how."""

import math
from dataclasses import replace
from enum import Enum, auto
from typing import TYPE_CHECKING, Self

from openline.records import Record
from openline.structures.geometry import Point, TransversePoint, apart
from openline.units import Length, m

if TYPE_CHECKING:
    from openline.hardware import InsulatorString, Yoke

__all__ = ["Hold", "Support", "VSeat", "Wire"]


class Wire(Enum):
    """What a wire held at a support is for."""

    PHASE = auto()
    """A phase conductor."""
    SHIELD = auto()
    """A grounded shielding wire above or below the phases."""
    JUMPER = auto()
    """A phase's jumper, looped past a strain structure from one span to the next."""

    def __str__(self) -> str:
        return self.name.lower()


class Hold(Enum):
    """How a structure holds a wire at a support."""

    CLAMP = auto()
    """In a clamp at the point."""
    SUSPENSION = auto()
    """Hanging from an insulator string below the point."""
    V_STRING = auto()
    """Hanging from a pair of inclined insulator strings."""
    STRAIN = auto()
    """In line with the wire: an insulator string takes its pull."""
    POST = auto()
    """On a post insulator."""
    PIN = auto()
    """On a pin insulator."""

    def __str__(self) -> str:
        return self.name.lower().replace("_", "-")


class VSeat(Record, kw_only=False):
    """The two lower pins of a V, centered over the bundle."""

    spacing: Length
    """Transverse distance between the pins."""
    rise: Length
    """Height of the pin centers above the bundle center."""

    def __post_init__(self) -> None:
        if not all(0 < v.si < math.inf for v in (self.spacing, self.rise)):
            raise ValueError("invalid V pin spacing or rise")


class Support(Record, kw_only=False):
    """Where a structure holds a wire, and how:
    ``Support(Wire.PHASE, Point(ft_in(3, 6), ft(0), -ft_in(3, 6)), Hold.SUSPENSION)``."""

    wire: Wire
    """What the wire is for."""
    point: Point | TransversePoint
    """Where it holds the wire's hardware: the mount a string hangs from or pulls on, or the
    clamp, post or pin; with ``mounts``, the wire itself. Across and up alone where its drawing
    gives no offset along the line. With a seat this point is the bundle center."""
    hold: Hold
    """How it holds the wire."""
    circuit: int | None = 1
    """The circuit of a phase or its jumper, numbered from 1; none where the drawing does not
    settle it."""
    mounts: tuple[Point | TransversePoint, ...] = ()
    """Where the structure fixes the strings that hold the wire at ``point``: a V's two, or a
    jumper's one; none where the line's string sets where the wire hangs."""
    seat: VSeat | None = None
    """Where a V's lower pins lie when the drawing locates them separately."""
    joints: tuple[str, ...] = ()
    """Steel connection marks in mount order, one for a single attachment."""

    def __post_init__(self) -> None:
        if self.joints and (
            len(self.joints) != max(1, len(self.mounts)) or any(not j.strip() for j in self.joints)
        ):
            raise ValueError("give a joint for every support mount")
        if self.seat is not None and (
            self.hold is not Hold.V_STRING
            or len(self.mounts) != 2
            or self.mounts[0].across >= self.mounts[1].across
            or any(a.height <= b.height for a, b in zip(self.mounts, self.pins, strict=True))
        ):
            raise ValueError("invalid V seat")
        if self.circuit is not None and self.circuit < 1:
            raise ValueError("circuits are numbered from 1")
        if self.hold is Hold.V_STRING and len(self.mounts) != 2:
            raise ValueError("a V-string support needs the mounts of its two strings")
        if self.mounts and self.hold not in (Hold.SUSPENSION, Hold.V_STRING):
            raise ValueError(f"a {self.hold} support fixes no strings")
        if self.hold is Hold.SUSPENSION and len(self.mounts) > 1:
            raise ValueError("a suspension support hangs from one string")
        if len(set(self.mounts)) != len(self.mounts) or self.point in self.mounts:
            raise ValueError("a support's strings run from mounts apart to the wire")

    def __str__(self) -> str:
        return f"{self.wire}, {self.hold}, {self.point}"

    @property
    def hangs(self) -> bool:
        """Whether the wire hangs below it on a string the line chooses."""
        return self.hold is Hold.SUSPENSION and not self.mounts

    @property
    def pins(self) -> tuple[Point | TransversePoint, ...]:
        """Lower ends of the fixed strings in mount order, coincident for a common pin."""
        if self.seat is None:
            return (self.point,) * len(self.mounts)
        half = self.seat.spacing / 2
        return tuple(self.point.moved(x, self.seat.rise) for x in (-half, half))

    @property
    def legs(self) -> tuple[Length, ...]:
        """Pin-to-pin lengths in space or, for a front view alone, in projection."""
        return tuple(m(apart(a, b)) for a, b in zip(self.mounts, self.pins, strict=True))

    def raised(self, by: Length) -> Self:
        """The support, ``by`` higher."""
        return replace(
            self,
            point=self.point.raised(by),
            mounts=tuple(mount.raised(by) for mount in self.mounts),
        )

    def spread(self, by: float) -> Self:
        """The support, ``by`` times as far across from the centerline."""
        point, *mounts = (replace(p, across=p.across * by) for p in (self.point, *self.mounts))
        if self.seat is not None and by < 0:
            mounts.reverse()
        return replace(
            self,
            point=point,
            mounts=tuple(mounts),
            joints=self.joints[::-1] if self.seat and by < 0 else self.joints,
        )

    def end(self, insulator: "InsulatorString | None" = None) -> Point | TransversePoint:
        """The bundle center for a seated V. Otherwise where a single conductor sits
        with ``insulator``, at ``point`` where the structure
        fixes the wire or holds it in a clamp, on a post or pin; a suspension string's design
        length below its mount; a strain string's design length ahead of its pin, along the
        line, where the pin's place along the line is known."""
        if self.mounts or self.hold not in (Hold.SUSPENSION, Hold.STRAIN):
            return self.point
        length = None if insulator is None else insulator.design_length
        if self.hold is Hold.STRAIN:
            if length is None or not isinstance(self.point, Point):
                return self.point
            return replace(self.point, along=self.point.along + length)
        if length is None:
            raise ValueError("a wire hung from a suspension support needs its string's length")
        return self.point.raised(-length)

    def held(
        self, insulator: "InsulatorString | None" = None, yoke: "Yoke | None" = None
    ) -> tuple[Point | TransversePoint, ...]:
        """Where it holds each conductor, with ``insulator`` and ``yoke``: one at its ``end``;
        a bundle centered at its seat or hanging below its string end by the yoke's drop.
        A strain support, clamp, post or pin holds the bundle about its end."""
        end = self.end(insulator)
        if yoke is None:
            if self.seat is not None:
                raise ValueError("a fixed seat needs its yoke")
            return (end,)
        if not yoke.fits(self):
            raise ValueError("the yoke does not fit this support")
        if self.seat is not None and insulator is not None and not insulator.fits(self):
            raise ValueError("the string does not reach the seat pins")
        offsets = yoke.bundle.offsets()
        lift = m(0)
        if self.seat is None and self.hold in (Hold.SUSPENSION, Hold.V_STRING):
            assert yoke.drop is not None
            lift = -max(up for _, up in offsets) - yoke.drop
        return tuple(end.moved(out, up + lift) for out, up in offsets)
