"""Elastic support of a joint in the structure's axes."""

import math
from itertools import pairwise

from openline.records import Record
from openline.structures.geometry import Point
from openline.units import Force, ForcePerLength, Length, RotationalStiffness

__all__ = ["Bearing", "SoilCurve", "Springs"]


class SoilCurve(Record, kw_only=False):
    """Signed force carried by soil versus displacement along a bearing axis.

    Supply increasing displacements including the unloaded origin. A zero-force
    branch models separation. No strength is assumed outside the supplied range.
    """

    points: tuple[tuple[Length, Force], ...]

    def __post_init__(self) -> None:
        if len(self.points) < 2 or any(
            not isinstance(x, Length)
            or not isinstance(f, Force)
            or not math.isfinite(x.si)
            or not math.isfinite(f.si)
            for x, f in self.points
        ):
            raise ValueError("a soil curve needs finite displacement and force pairs")
        if not any(x.si == 0 and f.si == 0 for x, f in self.points):
            raise ValueError("include the unloaded origin")
        if any(a >= b or f > g for (a, f), (b, g) in pairwise(self.points)):
            raise ValueError("displacements must increase and resistance cannot decrease")
        if self.points[0][1] == self.points[-1][1]:
            raise ValueError("a bearing must have a resisting branch")


class Bearing(Record):
    """One directional spring at a point on a rigid footing.

    The axis gives the positive direction in across, along and up coordinates.
    Multiple bearings on one joint can model translation and rocking together.
    """

    point: Point
    axis: tuple[float, float, float]
    stiffness: ForcePerLength | SoilCurve

    def __post_init__(self) -> None:
        if (
            not isinstance(self.point, Point)
            or len(self.axis) != 3
            or not math.isclose(math.hypot(*self.axis), 1.0, abs_tol=1e-10)
        ):
            raise ValueError("a bearing needs a point and a unit direction")
        if not isinstance(self.stiffness, SoilCurve) and (
            not isinstance(self.stiffness, ForcePerLength) or not 0 < self.stiffness.si < math.inf
        ):
            raise ValueError("give a soil curve or positive stiffness")


class Springs(Record):
    """Independent springs to ground. Omitted directions carry no spring force."""

    across: ForcePerLength | None = None
    along: ForcePerLength | None = None
    up: ForcePerLength | None = None
    rotation_across: RotationalStiffness | None = None
    rotation_along: RotationalStiffness | None = None
    rotation_up: RotationalStiffness | None = None
    bearings: tuple[Bearing, ...] = ()

    @property
    def directions(self) -> tuple[ForcePerLength | RotationalStiffness | None, ...]:
        """Translations followed by rotations."""
        return (
            self.across,
            self.along,
            self.up,
            self.rotation_across,
            self.rotation_along,
            self.rotation_up,
        )

    def __post_init__(self) -> None:
        if not all(isinstance(b, Bearing) for b in self.bearings):
            raise ValueError("invalid foundation bearing")
        if not any(self.directions) and not self.bearings:
            raise ValueError("specify at least one spring")
        for i, k in enumerate(self.directions):
            if k is not None and (
                not isinstance(k, ForcePerLength if i < 3 else RotationalStiffness)
                or not 0 < k.si < math.inf
            ):
                raise ValueError("spring stiffness must be positive with compatible units")
