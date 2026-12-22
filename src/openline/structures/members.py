"""Structural members: truss bars, beams and pole-mounted davits."""

import math
from abc import ABC
from enum import Enum, auto
from functools import cached_property
from itertools import pairwise

from openline.materials import Material, Steel, Wood
from openline.records import Record
from openline.structures.geometry import Face, Point
from openline.structures.supports import Hold, Support, Wire
from openline.units import Length, m

__all__ = ["Bar", "Beam", "Chord", "Davit", "Member", "PoleProfile", "Rectangle", "Role", "Truss"]


class Member(Record, ABC, kw_only=False):
    """A straight member, from ``start`` to ``end``."""

    start: Point
    """One end."""
    end: Point
    """The other end."""

    def __post_init__(self) -> None:
        if self.start.distance(self.end) == 0:
            raise ValueError(f"a member needs two ends apart: {self.start}")


class Role(Enum):
    """What a bar of a truss does."""

    CHORD = auto()
    """A main member, along an edge of the part."""
    DIAGONAL_BRACE = auto()
    """A brace across a panel, between the chords."""
    TRANSVERSE_BRACE = auto()
    """A brace straight across the part, from chord to chord."""


class Bar(Member):
    """A bar of a truss, by its role: ``Bar(Point(...), Point(...), role=Role.CHORD)``."""

    role: Role
    """What it does."""
    face: Face | None = None
    """The one elevation in which this bar is located, if applicable."""


class Chord(Record, kw_only=False):
    """A main member along an edge of a truss, joined to the bracing at its joints."""

    joints: tuple[Point, ...]
    """Its joints in order from one end to the other."""

    def __post_init__(self) -> None:
        if len(self.joints) < 2:
            raise ValueError("a chord needs at least two joints")
        if any(a == b for a, b in pairwise(self.joints)):
            raise ValueError("consecutive chord joints must be apart")

    @property
    def bars(self) -> tuple[Bar, ...]:
        """One chord bar between each successive pair of joints."""
        return tuple(Bar(a, b, role=Role.CHORD) for a, b in pairwise(self.joints))


class Rectangle(Record, kw_only=False):
    """A rectangular section: ``Rectangle(inch(5.625), inch(7.375))``."""

    width: Length
    """Its width, across the member."""
    depth: Length
    """Its depth, upright."""

    def __post_init__(self) -> None:
        if min(self.width.si, self.depth.si) <= 0:
            raise ValueError("a section's sides must be positive")


class Beam[M: Wood | Steel](Member):
    """One or more rectangular members side by side, as used for crossarms and braces."""

    material: type[M]
    """What they are made of."""
    section: Rectangle
    """Each one's section."""
    count: int
    """How many side by side: 2 for a double crossarm."""
    spacing: Length | None = None
    """Center spacing of adjacent beams. Without it a pair has a shared working axis."""
    face: Face | None = None
    """The one elevation in which the working axis is located, if applicable."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.count < 1:
            raise ValueError("a crossarm needs a beam")
        if self.spacing is not None and (
            self.count == 1 or not self.section.width.si <= self.spacing.si < math.inf
        ):
            raise ValueError("beam spacing needs multiple beams and room for each section")


class PoleProfile(Record):
    """A round pole of uniform taper between two tabulated circumferences."""

    name: str
    top_circumference: Length
    lower_circumference: Length
    depth: Length
    """Distance down from the pole top to the lower measurement."""

    def __post_init__(self) -> None:
        if not (
            0 < self.top_circumference.si <= self.lower_circumference.si
            and math.isfinite(self.lower_circumference.si)
            and 0 < self.depth.si < math.inf
        ):
            raise ValueError("a pole profile needs positive circumferences and depth")

    def radius(self, below_top: Length) -> Length:
        """Radius at the given distance below the pole top."""
        if not 0 <= below_top.si <= self.depth.si:
            raise ValueError("pole radius requested outside the tabulated depths")
        change = (self.lower_circumference - self.top_circumference) * (
            below_top.si / self.depth.si
        )
        return (self.top_circumference + change) / math.tau


class Davit(Record):
    """An upswept steel suspension arm mounted on one face of a pole."""

    reach: Length
    """From the local pole face to the suspension axis, positive to the right."""
    height: Length
    """Suspension level above the structure datum."""
    minimum_rise: Length
    """Minimum arm rise specified for this reach."""

    def __post_init__(self) -> None:
        if not all(math.isfinite(v.si) for v in (self.reach, self.height, self.minimum_rise)):
            raise ValueError("davit dimensions must be finite")
        if self.reach.si == 0 or self.minimum_rise.si <= 0:
            raise ValueError("a davit needs a nonzero reach and a positive minimum rise")

    def mount(self, *, face_radius: Length) -> Support:
        """Its support on a pole of the given local radius."""
        if not math.isfinite(face_radius.si) or face_radius.si <= 0:
            raise ValueError("the local pole radius must be finite and positive")
        offset = face_radius if self.reach.si > 0 else -face_radius
        return Support(Wire.PHASE, Point(self.reach + offset, m(0), self.height), Hold.SUSPENSION)


class Truss[M: Material](Record):
    """Chords and individual bars of one material, joined where their bars' ends meet."""

    material: type[M]
    """What its bars are made of."""
    members: tuple[Bar | Chord, ...]
    """Its members in declaration order."""
    face: Face | None = None
    """The documented elevation, when the members are known in one face only."""

    def __post_init__(self) -> None:
        if not self.members:
            raise ValueError("a truss needs members")
        if self.face is not None and any(
            isinstance(bar, Bar) and bar.face not in (None, self.face) for bar in self.members
        ):
            raise ValueError("a bar's face must match its truss")

    @cached_property
    def bars(self) -> tuple[Bar, ...]:
        """Its bars in declaration order, including each chord's bars from end to end."""
        return tuple(
            bar
            for member in self.members
            for bar in (member.bars if isinstance(member, Chord) else (member,))
        )

    @property
    def joints(self) -> tuple[Point, ...]:
        """Where its bars' ends are, each once."""
        return tuple(dict.fromkeys(end for bar in self.bars for end in (bar.start, bar.end)))
