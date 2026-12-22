"""Structural results in drawing marks and physical units."""

import math
from functools import cached_property
from typing import Any, Literal

from openline import units as u
from openline.records import Record
from openline.structures import Tower
from openline.structures.geometry import Point

from .loads import Combination, Load, LoadCase, Movement

__all__ = [
    "Buckling",
    "ConnectionResult",
    "Curve",
    "Envelope",
    "Forces",
    "MemberResult",
    "Mode",
    "Range",
    "Reactions",
    "Readiness",
    "Response",
    "Segment",
    "Transfer",
]


class Forces(Record):
    """Section actions on the start side of a cut, positive axial force in tension."""

    axial: u.Force
    shear_y: u.Force
    shear_z: u.Force
    torsion: u.Moment
    moment_y: u.Moment
    moment_z: u.Moment


class Curve(Record):
    """Displaced member centerline at equal intervals between stations."""

    member: str
    start: u.Length
    end: u.Length
    points: tuple[Point, ...]


class Segment(Curve):
    """One interval of a continuous member, in its installed section axes."""

    first: Forces
    last: Forces
    distributed: tuple[u.ForcePerLength, u.ForcePerLength, u.ForcePerLength]
    _second_order: tuple[tuple[float, float, float], ...] = ()

    def peak(self, axis: Literal["y", "z"]) -> u.Moment:
        """Largest signed bending moment by magnitude, including interior extrema."""
        if axis not in ("y", "z"):
            raise ValueError("choose the local y or z axis")
        length = (self.end - self.start).si
        # In the normalized coordinate, the derivative of the bending
        # moment is quadratic when the axial force acts through a cubic.
        shear = self.first.shear_z if axis == "y" else self.first.shear_y
        load = self.distributed[2 if axis == "y" else 1]
        a, b, c = 0.0, -load.si * length**2, shear.si * length
        if self._second_order:
            linear, square, cube = self._second_order[1 if axis == "y" else 0]
            normal = (self.first.axial.si + self.last.axial.si) / 2
            a -= 3 * normal * cube
            b -= 2 * normal * square
            c -= normal * linear
        roots: tuple[float, ...] = ()
        if a == 0:
            if b:
                roots = (-c / b,)
        elif (discriminant := b * b - 4 * a * c) >= 0:
            q = -0.5 * (b + math.copysign(math.sqrt(discriminant), b))
            if q:
                roots = (q / a, c / q)
        cuts = [self.first, self.last]
        cuts.extend(self.at(self.start + u.m(length * t)) for t in roots if 0 < t < 1)
        return max((f.moment_y if axis == "y" else f.moment_z for f in cuts), key=abs)

    def at(self, station: u.Length) -> Forces:
        """Section resultants at a station from the member start."""
        if not self.start <= station <= self.end:
            raise ValueError("station outside the segment")
        if station == self.end:
            return self.last
        x = (station - self.start).si
        qx, qy, qz = (q.si for q in self.distributed)
        f = self.first
        my = f.moment_y.si + x * (f.shear_z.si - qz * x / 2)
        mz = f.moment_z.si - x * (f.shear_y.si - qy * x / 2)
        if self._second_order:
            # Axial force acting through the transverse change of position
            # from the first station to the cut, using the element shape.
            t = x / (self.end - self.start).si
            dy, dz = (t * (a + t * (b + t * c)) for a, b, c in self._second_order)
            normal = (f.axial.si + self.last.axial.si) / 2
            my -= normal * dz
            mz += normal * dy
        return Forces(
            axial=u.n(f.axial.si - qx * x),
            shear_y=u.n(f.shear_y.si - qy * x),
            shear_z=u.n(f.shear_z.si - qz * x),
            torsion=f.torsion,
            moment_y=u.n_m(my),
            moment_z=u.n_m(mz),
        )


class MemberResult(Record):
    """Response of one marked member, including its through stations."""

    mark: str
    segments: tuple[Segment, ...]

    @property
    def axial(self) -> u.Force:
        """Signed axial force with greatest magnitude over this member."""
        return max((f.axial for s in self.segments for f in (s.first, s.last)), key=abs)

    def at(self, station: u.Length, *, side: Literal["before", "after"] = "after") -> Forces:
        """Select a cut, choosing a side at a concentrated force or couple."""
        if side not in ("before", "after"):
            raise ValueError("use before or after")
        for s in self.segments if side == "before" else reversed(self.segments):
            if s.start <= station <= s.end:
                return s.at(station)
        raise ValueError(f"station outside {self.mark}")


class Transfer(Record):
    """Resultant applied by one joint to its member, summed across a through station."""

    member: str
    load: Load
    """Forces and moments in structure axes about the connection datum."""
    axial: u.Force
    """Tension positive at either end. At a through station positive points toward the end."""


class ConnectionResult(Record):
    """Actions transmitted by a connection to its members."""

    mark: str
    transfers: tuple[Transfer, ...]


class Response(Record):
    """Equilibrated response to one load case or combination."""

    structure: Tower[Any]
    case: LoadCase | Combination
    order: int
    divisions: int
    """Flexural subdivisions between consecutive attachments."""
    displacements: tuple[Movement, ...]
    reactions: tuple[Load, ...]
    members: tuple[MemberResult, ...]
    connections: tuple[ConnectionResult, ...]
    residual: float
    """Largest scaled residual on free coordinates."""

    @property
    def curves(self) -> tuple[Curve, ...]:
        """The displaced member axes."""
        return tuple(s for member in self.members for s in member.segments)

    @cached_property
    def _members(self) -> dict[str, MemberResult]:
        return {m.mark: m for m in self.members}

    def member(self, mark: str) -> MemberResult:
        """Member response by piece mark."""
        return self._members[mark]

    def connection(self, mark: str) -> ConnectionResult:
        """Forces transmitted through one joint."""
        return {j.mark: j for j in self.connections}[mark]

    def displacement(self, mark: str) -> Movement:
        """Joint translation and rotation."""
        return {d.joint: d for d in self.displacements}[mark]

    def reaction(self, mark: str) -> Load:
        """Action of the ground on the structure at a restrained or sprung joint."""
        return {r.joint: r for r in self.reactions}[mark]


class Range(Record):
    """Extremes of a signed force, with their governing cases."""

    minimum: u.Force
    maximum: u.Force
    minimum_case: str
    maximum_case: str


class Reactions(Record):
    """Independent force extremes in structure coordinates."""

    across: Range
    along: Range
    up: Range


def _range(values: list[tuple[u.Force, str]]) -> Range:
    lo, a = min(values, key=lambda v: v[0])
    hi, b = max(values, key=lambda v: v[0])
    return Range(minimum=lo, maximum=hi, minimum_case=a, maximum_case=b)


class Envelope(Record):
    """Force extrema across responses on one structure."""

    responses: tuple[Response, ...]

    def __post_init__(self) -> None:
        if not self.responses or any(
            r.structure != self.responses[0].structure for r in self.responses
        ):
            raise ValueError("an envelope needs results on one structure")
        if len({r.case.name for r in self.responses}) != len(self.responses):
            raise ValueError("use distinct case names in an envelope")

    def member(self, mark: str) -> Range:
        """Least and greatest axial forces over all stations and cases."""
        return _range(
            [
                (f.axial, r.case.name)
                for r in self.responses
                for s in r.member(mark).segments
                for f in (s.first, s.last)
            ]
        )

    def reaction(self, mark: str) -> Reactions:
        """Support force extrema."""

        def component(name: str) -> Range:
            return _range([(getattr(r.reaction(mark), name), r.case.name) for r in self.responses])

        return Reactions(across=component("across"), along=component("along"), up=component("up"))


class Mode(Record):
    """Shape normalized to unit maximum motion. Its scale and sign are arbitrary."""

    structure: Tower[Any]
    displacements: tuple[Movement, ...]
    curves: tuple[Curve, ...]
    frequency: u.Frequency | None = None


class Buckling(Record):
    """Positive elastic critical load factors and corresponding shapes."""

    factors: tuple[float, ...]
    modes: tuple[Mode, ...]


class Readiness(Record):
    """Blockers for the requested equilibrium problem, with mechanisms if assembled."""

    issues: tuple[str, ...]
    mechanisms: tuple[Mode, ...] = ()

    @property
    def ready(self) -> bool:
        """Whether the requested model passed preflight."""
        return not self.issues
