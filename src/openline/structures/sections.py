"""Gross properties of prismatic sections in local y, z coordinates."""

import math
from abc import ABC, abstractmethod
from functools import cached_property
from itertools import pairwise

from openline import units as u
from openline.records import Missing, Record

__all__ = [
    "Circle",
    "EqualAngle",
    "Inertia",
    "Pipe",
    "Polygon",
    "Principal",
    "Rectangle",
    "Section",
    "UnequalAngle",
]

type _Point = tuple[u.Length, u.Length]


def _positive(*lengths: u.Length) -> None:
    if not all(isinstance(x, u.Length) and 0 < x.si < math.inf for x in lengths):
        raise ValueError("section dimensions must be positive finite lengths")


class Inertia(Record):
    """Centroidal second moments about y and z and the integral of y times z."""

    y: u.SecondMoment
    z: u.SecondMoment
    yz: u.SecondMoment


class Principal(Record):
    """Principal moments and rotation of y towards z for the major axis."""

    major: u.SecondMoment
    minor: u.SecondMoment
    angle: u.Angle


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

    @property
    @abstractmethod
    def inertia(self) -> Inertia:
        """Centroidal moments."""

    @property
    @abstractmethod
    def torsion(self) -> u.SecondMoment:
        """Saint-Venant torsion constant."""

    @property
    @abstractmethod
    def moduli(self) -> tuple[u.SectionModulus, u.SectionModulus]:
        """Elastic section moduli to the extreme fibers about the principal axes."""

    @cached_property
    def principal(self) -> Principal:
        """Principal moments in descending order."""
        i = self.inertia
        mean = (i.y.si + i.z.si) / 2
        half = (i.y.si - i.z.si) / 2
        radius = math.hypot(half, i.yz.si)
        angle = math.atan2(-i.yz.si, half) / 2 if radius > 1e-14 * mean else 0.0
        return Principal(major=u.m4(mean + radius), minor=u.m4(mean - radius), angle=u.Angle(angle))

    @property
    def radii(self) -> _Point:
        """Radii of gyration about the major and minor axes."""
        i = self.principal
        return (
            u.m(math.sqrt(i.major.si / self.area.si)),
            u.m(math.sqrt(i.minor.si / self.area.si)),
        )


class _Profile(Section):
    """Square-cut outline in perimeter order."""

    @property
    @abstractmethod
    def corners(self) -> tuple[_Point, ...]:
        """Vertices about the section origin."""

    @cached_property
    def _moments(self) -> tuple[u.Area, _Point, Inertia]:
        # Integrate over signed triangles twice, shifting to the centroid before
        # calculating second moments to avoid subtracting large parallel-axis terms.
        points = [(y.si, z.si) for y, z in self.corners]
        points.append(points[0])

        def edges(cy: float, cz: float) -> list[tuple[float, float, float, float, float]]:
            return [
                (a, b, c, d, a * d - b * c)
                for (a, b), (c, d) in pairwise((y - cy, z - cz) for y, z in points)
            ]

        y0, z0 = points[0]
        first = edges(y0, z0)
        area = math.fsum(w for *_, w in first) / 2
        if area <= 0:
            raise ValueError("section corners must run counterclockwise")
        y = y0 + math.fsum((a + c) * w for a, _, c, _, w in first) / (6 * area)
        z = z0 + math.fsum((b + d) * w for _, b, _, d, w in first) / (6 * area)
        second = edges(y, z)
        iy = math.fsum((b * b + b * d + d * d) * w for _, b, _, d, w in second) / 12
        iz = math.fsum((a * a + a * c + c * c) * w for a, _, c, _, w in second) / 12
        yz = math.fsum((2 * a * b + a * d + b * c + 2 * c * d) * w for a, b, c, d, w in second) / 24
        if min(iy, iz) <= 0 or iy * iz <= yz**2:
            raise ValueError("degenerate section")
        return u.m2(area), (u.m(y), u.m(z)), Inertia(y=u.m4(iy), z=u.m4(iz), yz=u.m4(yz))

    @property
    def area(self) -> u.Area:
        return self._moments[0]

    @property
    def centroid(self) -> _Point:
        return self._moments[1]

    @property
    def inertia(self) -> Inertia:
        return self._moments[2]

    @property
    def moduli(self) -> tuple[u.SectionModulus, u.SectionModulus]:
        """Elastic section moduli to the furthest fibers about principal axes."""
        y, z = self.centroid
        angle = self.principal.angle.si
        c, s = math.cos(angle), math.sin(angle)
        offsets = [((a - y).si, (b - z).si) for a, b in self.corners]
        return (
            u.SectionModulus(
                self.principal.major.si / max(abs(-s * a + c * b) for a, b in offsets)
            ),
            u.SectionModulus(self.principal.minor.si / max(abs(c * a + s * b) for a, b in offsets)),
        )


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

    @cached_property
    def torsion(self) -> u.SecondMoment:
        """Saint-Venant series for a solid rectangle."""
        a, b = sorted((self.width.si, self.depth.si))
        series = math.fsum(math.tanh(i * math.pi * b / (2 * a)) / i**5 for i in range(1, 1000, 2))
        return u.m4(b * a**3 / 3 * (1 - 192 * a * series / (math.pi**5 * b)))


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

    @property
    def torsion(self) -> u.SecondMoment:
        """Open thin-wall theory, integrating t³/3 along the leg midlines."""
        return u.m4(self.area.si * self._legs[2].si ** 2 / 3)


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
    """Simple counterclockwise polygon with an optional supplied torsion constant."""

    vertices: tuple[_Point, ...]
    constant: u.SecondMoment | None = None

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
        if self.constant is not None and not (
            isinstance(self.constant, u.SecondMoment) and 0 < self.constant.si < math.inf
        ):
            raise ValueError("invalid torsion constant")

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
        _ = self._moments

    @property
    def corners(self) -> tuple[_Point, ...]:
        return self.vertices

    @property
    def torsion(self) -> u.SecondMoment:
        if self.constant is None:
            raise Missing("polygon has no torsion constant")
        return self.constant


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

    @property
    def torsion(self) -> u.SecondMoment:
        return u.m4(math.pi * (self.diameter.si**4 - self._inside**4) / 32)

    @property
    def inertia(self) -> Inertia:
        i = self.torsion / 2
        return Inertia(y=i, z=i, yz=u.m4(0))

    @property
    def moduli(self) -> tuple[u.SectionModulus, u.SectionModulus]:
        """Elastic section moduli about any perpendicular pair of diameters."""
        modulus = u.SectionModulus(self.torsion.si / self.diameter.si)
        return modulus, modulus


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
