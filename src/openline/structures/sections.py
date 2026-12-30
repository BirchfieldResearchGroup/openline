"""Gross properties of prismatic sections in local y, z coordinates."""

import math
from abc import ABC, abstractmethod
from functools import cached_property
from itertools import pairwise

from openline import units as u
from openline.records import Record

__all__ = [
    "Circle",
    "EqualAngle",
    "Pipe",
    "Polygon",
    "Rectangle",
    "Section",
    "UnequalAngle",
]

type _Point = tuple[u.Length, u.Length]


def _positive(*lengths: u.Length) -> None:
    if not all(isinstance(x, u.Length) and 0 < x.si < math.inf for x in lengths):
        raise ValueError("section dimensions must be positive finite lengths")


class Section(Record, ABC):
    """An unperforated section in the plane normal to a member."""

    @property
    @abstractmethod
    def area(self) -> u.Area:
        """Gross area."""

    @property
    @abstractmethod
    def centroid(self) -> _Point:
        """Location in section coordinates."""


class _Profile(Section):
    """Square-cut outline in perimeter order."""

    @property
    @abstractmethod
    def corners(self) -> tuple[_Point, ...]:
        """Vertices about the section origin."""

    @cached_property
    def _geometry(self) -> tuple[u.Area, _Point]:
        # Translate to the first corner to keep the signed triangle areas small.
        y0, z0 = self.corners[0]
        points = [((y - y0).si, (z - z0).si) for y, z in self.corners]
        edges = [(a, b, c, d, a * d - b * c) for (a, b), (c, d) in pairwise(points)]
        area = math.fsum(w for *_, w in edges) / 2
        if area <= 0:
            raise ValueError("section corners must run counterclockwise")
        y = math.fsum((a + c) * w for a, _, c, _, w in edges) / (6 * area)
        z = math.fsum((b + d) * w for _, b, _, d, w in edges) / (6 * area)
        return u.m2(area), (y0 + u.m(y), z0 + u.m(z))

    @property
    def area(self) -> u.Area:
        return self._geometry[0]

    @property
    def centroid(self) -> _Point:
        return self._geometry[1]


class Rectangle(_Profile, kw_only=False):
    """Width along y and depth along z."""

    width: u.Length
    depth: u.Length

    def __post_init__(self) -> None:
        _positive(self.width, self.depth)

    @property
    def corners(self) -> tuple[_Point, ...]:
        zero = u.m(0)
        return ((zero, zero), (self.width, zero), (self.width, self.depth), (zero, self.depth))


class _Angle(_Profile):
    @property
    @abstractmethod
    def _legs(self) -> tuple[u.Length, u.Length, u.Length]: ...

    def __post_init__(self) -> None:
        y, z, t = self._legs
        _positive(y, z, t)
        if t >= min(y, z):
            raise ValueError("angle thickness must be smaller than either leg")

    @property
    def corners(self) -> tuple[_Point, ...]:
        y, z, t = self._legs
        zero = u.m(0)
        return ((zero, zero), (y, zero), (y, t), (t, t), (t, z), (zero, z))


class EqualAngle(_Angle, kw_only=False):
    """Equal-leg angle with square corners, measured from the heel."""

    leg: u.Length
    thickness: u.Length

    @property
    def _legs(self) -> tuple[u.Length, u.Length, u.Length]:
        return self.leg, self.leg, self.thickness


class UnequalAngle(_Angle, kw_only=False):
    """Angle with square corners and legs along y and z."""

    width: u.Length
    depth: u.Length
    thickness: u.Length

    @property
    def _legs(self) -> tuple[u.Length, u.Length, u.Length]:
        return self.width, self.depth, self.thickness


class Polygon(_Profile, kw_only=False):
    """Simple counterclockwise polygon."""

    vertices: tuple[_Point, ...]

    def __post_init__(self) -> None:
        p = self.vertices
        if (
            len(set(p)) != len(p)
            or len(p) < 3
            or not all(
                isinstance(x, u.Length) and math.isfinite(x.si) for point in p for x in point
            )
        ):
            raise ValueError("a polygon needs at least three distinct finite corners")

        def side(a: _Point, b: _Point, c: _Point) -> float:
            return (b[0] - a[0]).si * (c[1] - a[1]).si - (b[1] - a[1]).si * (c[0] - a[0]).si

        edges = list(pairwise((*p, p[0])))
        for i, (a, b) in enumerate(edges):
            for c, d in edges[i + 1 :]:
                if b == c or a == d:
                    continue
                if any(
                    max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k])
                    for k in range(2)
                ):
                    continue
                if side(a, b, c) * side(a, b, d) <= 0 and side(c, d, a) * side(c, d, b) <= 0:
                    raise ValueError("section edges cannot intersect")
        _ = self._geometry

    @property
    def corners(self) -> tuple[_Point, ...]:
        return self.vertices


class Circle(Section, kw_only=False):
    """A solid round section centered on the origin."""

    diameter: u.Length

    def __post_init__(self) -> None:
        _positive(self.diameter)

    @property
    def _inside(self) -> float:
        return 0.0

    @property
    def centroid(self) -> _Point:
        return u.m(0), u.m(0)

    @property
    def area(self) -> u.Area:
        return u.m2(math.pi * (self.diameter.si**2 - self._inside**2) / 4)


class Pipe(Circle, kw_only=False):
    """A circular hollow section given by outside diameter and wall thickness."""

    thickness: u.Length

    def __post_init__(self) -> None:
        super().__post_init__()
        _positive(self.thickness)
        if self._inside <= 0:
            raise ValueError("a pipe needs an open bore")

    @property
    def _inside(self) -> float:
        return self.diameter.si - 2 * self.thickness.si
