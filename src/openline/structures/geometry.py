"""Structure coordinates: across the line, along it, and up."""

import math
from dataclasses import replace
from enum import Enum, auto
from typing import Self

from openline.records import Record
from openline.units import Length

__all__ = ["Face", "Point", "TransversePoint", "apart"]


class Face(Enum):
    """The plane of a structure's elevation."""

    TRANSVERSE = auto()
    """Across the line, seen from behind the structure."""
    LONGITUDINAL = auto()
    """Along the line, seen from the side of the structure."""


class TransversePoint(Record, kw_only=False):
    """A point known across and up alone, where a drawing gives no offset along the line:
    ``TransversePoint(m(-9.5), m(28.7))``."""

    across: Length
    """Right of the centerline."""
    height: Length
    """Above the structure's datum."""

    def __post_init__(self) -> None:
        if not all(math.isfinite(value.si) for value in (self.across, self.height)):
            raise ValueError("transverse coordinates must be finite")

    @property
    def transverse(self) -> "TransversePoint":
        """Its position in the front elevation: itself."""
        return self

    def raised(self, by: Length) -> Self:
        """The point, ``by`` higher."""
        return replace(self, height=self.height + by)

    def moved(self, across: Length, up: Length) -> Self:
        """The point, ``across`` to the right and ``up`` higher."""
        return replace(self, across=self.across + across, height=self.height + up)

    def __str__(self) -> str:
        return f"{self.across} across, {self.height} up"


class Point(Record, kw_only=False):
    """A point: ``Point(m(-12.7), m(0), m(10))``, across, along and up."""

    across: Length
    """Right of the centerline."""
    along: Length
    """Ahead along the line."""
    height: Length
    """Above the structure's datum."""

    def __post_init__(self) -> None:
        if not all(math.isfinite(value.si) for value in (self.across, self.along, self.height)):
            raise ValueError(f"a point's coordinates must be finite: {self!r}")

    def distance(self, other: "Point") -> float:
        """How far it is from ``other``, in meters."""
        return math.dist(
            (self.across.si, self.along.si, self.height.si),
            (other.across.si, other.along.si, other.height.si),
        )

    @property
    def transverse(self) -> TransversePoint:
        """Its position in the front elevation."""
        return TransversePoint(self.across, self.height)

    def raised(self, by: Length) -> Self:
        """The point, ``by`` higher."""
        return replace(self, height=self.height + by)

    def moved(self, across: Length, up: Length) -> Self:
        """The point, ``across`` to the right and ``up`` higher."""
        return replace(self, across=self.across + across, height=self.height + up)

    def __str__(self) -> str:
        along = f", {self.along} along" if self.along.si else ""
        return f"{self.across} across{along}, {self.height} up"


def apart(a: Point | TransversePoint, b: Point | TransversePoint) -> float:
    """How far apart two points are, in meters: in space, or in the front elevation where
    either is known there alone."""
    if isinstance(a, Point) and isinstance(b, Point):
        return a.distance(b)
    return math.hypot((a.across - b.across).si, (a.height - b.height).si)
