"""Physical solids in structure coordinates."""

import math
from functools import lru_cache
from itertools import pairwise

from openline.records import Record
from openline.structures.geometry import Point
from openline.structures.members import Member
from openline.structures.sections import Circle, Pipe
from openline.units import Length, m

__all__ = ["Bolt", "Cylinder", "Meridian", "Prism", "Revolution", "Solid", "Tube"]


class Prism(Record, kw_only=False):
    """A polygon extruded from one end face to the other, in structure coordinates."""

    first: tuple[Point, ...]
    """The first face in perimeter order, with each corner once."""
    last: tuple[Point, ...]
    """The corresponding corners of the other face, in the same order."""

    def __post_init__(self) -> None:
        if (
            len(self.first) < 3
            or len(self.first) != len(self.last)
            or len(set(self.first)) != len(self.first)
        ):
            raise ValueError("a prism needs two matching profiles with distinct corners")
        if self.first[0] == self.last[0]:
            raise ValueError("a prism needs a nonzero extrusion")

        def shift(a: Point, b: Point) -> tuple[float, float, float]:
            return b.across.si - a.across.si, b.along.si - a.along.si, b.height.si - a.height.si

        axis = shift(self.first[0], self.last[0])
        if any(
            math.dist(axis, shift(a, b)) > 1e-9 for a, b in zip(self.first, self.last, strict=True)
        ):
            raise ValueError("all corners of a prism must have the same extrusion")


class Cylinder(Member):
    """A round solid or bounding cylinder between its two face centers."""

    radius: Length
    """Outside radius."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if not 0 < self.radius.si < math.inf:
            raise ValueError("invalid radius")


type Meridian = tuple[tuple[Length, Length], ...]
"""Radius and axial station pairs from one pole of a solid to the other."""


@lru_cache(maxsize=128)
def _check_profile(profile: Meridian) -> None:
    if len(profile) < 3 or not all(
        isinstance(v, Length) and math.isfinite(v.si) for pair in profile for v in pair
    ):
        raise ValueError("a meridian needs at least three finite pairs of lengths")
    points = [(r.si, z.si) for r, z in profile]
    # Return along the axis or a straight cylindrical bore.
    inner = points[0][0]
    if (
        inner < 0
        or points[-1][0] != inner
        or points[0][1] >= points[-1][1]
        or any(r <= inner for r, _ in points[1:-1])
        or len(set(points)) != len(points)
    ):
        raise ValueError("a meridian needs distinct points between two ordered axial poles")

    type Pair = tuple[float, float]

    def turn(a: Pair, b: Pair, c: Pair) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    # No other edge meets the axis. Adjacent edges may continue straight
    # through a vertex, but cannot double back along the preceding edge.
    edges = list(pairwise(points))
    for i, (a, b) in enumerate(edges):
        for c, d in edges[i + 1 :]:
            if b == c:
                if turn(a, b, d) == 0 and sum((a[k] - b[k]) * (d[k] - b[k]) for k in (0, 1)) > 0:
                    raise ValueError("a meridian cannot double back")
                continue
            if any(
                max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k])
                for k in (0, 1)
            ):
                continue
            if turn(a, b, c) * turn(a, b, d) <= 0 and turn(c, d, a) * turn(c, d, b) <= 0:
                raise ValueError("a meridian cannot intersect itself")


class Revolution(Member):
    """A solid of revolution about the directed axis from start to end.

    Stations are distances along that axis from start. They may extend past
    either reference point. The meridian returns along the axis or bore.
    """

    profile: Meridian
    """Ordered (radius, station) pairs, starting and ending at the inside radius."""

    @property
    def section(self) -> Circle | Pipe | None:
        """Gross section of a uniform round bar or tube between the end faces."""
        if len(self.profile) != 4:
            return None
        (inner, a), (outer, b), (r, c), (_, d) = self.profile
        if a.si or b.si or outer != r or c != d or abs(d.si - self.start.distance(self.end)) > 1e-9:
            return None
        return Pipe(outer * 2, outer - inner) if inner.si else Circle(outer * 2)

    @property
    def boundary(self) -> Meridian:
        """Meridian including the inside wall where the solid has a bore."""
        return (*self.profile, self.profile[0]) if self.profile[0][0].si else self.profile

    def __post_init__(self) -> None:
        super().__post_init__()
        _check_profile(self.profile)


class Bolt(Member):
    """A bolt along its grip axis, from one bearing surface to the other."""

    diameter: Length
    """Nominal shank diameter."""
    pitch: Length | None = None
    """Installed thread pitch, when specified."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if not 0 < self.diameter.si < math.inf:
            raise ValueError("invalid bolt diameter")
        if self.pitch is not None and (
            not isinstance(self.pitch, Length) or not 0 < self.pitch.si < self.diameter.si
        ):
            raise ValueError("invalid thread pitch")

    @property
    def grip(self) -> Length:
        """Thickness clamped by the bolt."""
        return m(self.start.distance(self.end))


class Tube(Record, kw_only=False):
    """A round sweep with a radius at each station along its path."""

    path: tuple[Point, ...]
    """Centerline stations in order."""
    radii: tuple[Length, ...]
    """Outside radius at each station."""
    closed: bool
    """Whether the last station connects back to the first."""
    finish: str
    """Surface designation from the drawing."""

    def __post_init__(self) -> None:
        if len(self.path) < (3 if self.closed else 2) or len(self.path) != len(self.radii):
            raise ValueError("a tube needs one radius per station")
        if any(a == b for a, b in pairwise(self.path)) or (
            self.closed and self.path[0] == self.path[-1]
        ):
            raise ValueError("consecutive stations must be apart")
        if not all(0 < r.si < math.inf for r in self.radii):
            raise ValueError("invalid tube radius")


type Solid = Prism | Cylinder | Bolt | Tube | Revolution
