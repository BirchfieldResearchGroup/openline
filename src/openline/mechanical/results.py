"""Structural results in drawing marks and physical units."""

import math
from collections import Counter
from collections.abc import Callable, Iterable
from functools import cached_property
from typing import Any, Literal

from openline import units as u
from openline.records import Missing, Record
from openline.structures import Tower
from openline.structures.foundations import Bearing
from openline.structures.geometry import Point
from openline.structures.supports import Support

from .loads import Combination, Distributed, Load, LoadCase, Movement, WirePull

__all__ = [
    "Actions",
    "BearingResult",
    "Buckling",
    "CaseResult",
    "ConnectionResult",
    "Curve",
    "Envelope",
    "Extreme",
    "Forces",
    "Issue",
    "MemberResult",
    "Mode",
    "Movements",
    "PointForce",
    "Range",
    "Reactions",
    "Readiness",
    "Response",
    "Segment",
    "StayResult",
    "Step",
    "Study",
    "SupportResult",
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

    def extrema(
        self, *, axial: float = 0.0, moment_y: float = 0.0, moment_z: float = 0.0
    ) -> tuple[u.Length, ...]:
        """Ends and stationary cuts of a linear combination of N, My and Mz in SI."""
        if not all(math.isfinite(x) for x in (axial, moment_y, moment_z)):
            raise ValueError("use finite section weights")
        length = (self.end - self.start).si
        qx, qy, qz = (q.si for q in self.distributed)
        f = self.first
        # Derivative in normalized distance. The bending terms have opposite signs.
        a = 0.0
        b = length**2 * (moment_z * qy - moment_y * qz)
        c = length * (moment_y * f.shear_z.si - moment_z * f.shear_y.si - axial * qx)
        if self._second_order:
            normal = (f.axial.si + self.last.axial.si) / 2
            dy, dz = self._second_order
            for coefficient, (linear, square, cube) in ((moment_y, dz), (-moment_z, dy)):
                a -= 3 * coefficient * normal * cube
                b -= 2 * coefficient * normal * square
                c -= coefficient * normal * linear
        roots: tuple[float, ...] = ()
        if a == 0:
            if b:
                roots = (-c / b,)
        elif (discriminant := b * b - 4 * a * c) >= 0:
            q = -0.5 * (b + math.copysign(math.sqrt(discriminant), b))
            if q:
                roots = (q / a, c / q)
        return tuple(
            sorted(
                {self.start, self.end, *(self.start + u.m(length * t) for t in roots if 0 < t < 1)}
            )
        )

    @cached_property
    def stations(self) -> tuple[u.Length, ...]:
        """Both ends and the interior bending extrema. Distances from member start."""
        return tuple(sorted({*self.extrema(moment_y=1), *self.extrema(moment_z=1)}))

    def peak(self, axis: Literal["y", "z"]) -> u.Moment:
        """Largest signed bending moment by magnitude, including interior extrema."""
        if axis not in ("y", "z"):
            raise ValueError("choose the local y or z axis")
        cuts = (self.at(x) for x in self.stations)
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


class StayResult(Record):
    """Axial action and transfer at one stay anchor. Tension is positive."""

    mark: str
    extension: u.Length
    axial: u.Force
    reaction: Load
    anchor: Point


class SupportResult(Record):
    """Equilibrium at a wire support, with reactions applied to its mounting joints."""

    support: Support
    position: Point
    swing: u.Angle
    tensions: tuple[u.Force, ...]
    """Tensions at the lower pins in string order."""
    reactions: tuple[Load, ...]
    """Total load at each upper mount, including its share of the string load."""
    mounts: tuple[Point, ...]
    installed: Point
    pins: tuple[Point, ...]
    pulls: tuple[WirePull, ...]
    stays: tuple[StayResult, ...] = ()


class PointForce(Record):
    """Resultant force applied by equipment at a station, in structure axes."""

    member: str
    station: u.Length
    across: u.Force
    along: u.Force
    up: u.Force


class Step(Record):
    """One accepted load fraction, including the final equilibrium error."""

    factor: float
    iterations: int
    force_error: u.Force
    moment_error: u.Moment
    residual: float


class BearingResult(Record):
    """Signed motion and action on the soil along one bearing axis."""

    joint: str
    bearing: Bearing
    displacement: u.Length
    force: u.Force
    tangent: u.ForcePerLength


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
    history: tuple[Step, ...]
    bearings: tuple[BearingResult, ...]
    loads: tuple[Load, ...]
    """Applied joint loads including displaced wire reactions."""
    distributed: tuple[Distributed, ...]
    """Uniform member loads in structure axes, before panel load distribution."""
    concentrated: tuple[PointForce, ...]
    supports: tuple[SupportResult, ...] = ()

    @property
    def iterations(self) -> tuple[int, ...]:
        """Equilibrium corrections in each completed load step."""
        return tuple(s.iterations for s in self.history)

    @property
    def residual(self) -> float:
        """Larger of the separately scaled force and moment errors."""
        return self.history[-1].residual

    @property
    def force_error(self) -> u.Force:
        """Largest final unbalanced force component on a free coordinate."""
        return self.history[-1].force_error

    @property
    def moment_error(self) -> u.Moment:
        """Largest final unbalanced moment component on a free coordinate."""
        return self.history[-1].moment_error

    def foundation(self, mark: str, *, point: Point | None = None) -> Load:
        """Action on the footing, about the joint or a point in structure coordinates."""
        r = self.reaction(mark)
        x = y = z = 0.0
        if point is not None:
            p = next(j.point for j in self.structure.connections if j.mark == mark)
            x, y, z = (
                (p.across - point.across).si,
                (p.along - point.along).si,
                (p.height - point.height).si,
            )
        fx, fy, fz = -r.across.si, -r.along.si, -r.up.si
        return Load(
            joint=mark,
            across=u.n(fx),
            along=u.n(fy),
            up=u.n(fz),
            moment_across=u.n_m(y * fz - z * fy - r.moment_across.si),
            moment_along=u.n_m(z * fx - x * fz - r.moment_along.si),
            moment_up=u.n_m(x * fy - y * fx - r.moment_up.si),
        )

    def support(self, support: Support) -> SupportResult:
        """Installed hardware state for a support included in the loading."""
        return {s.support: s for s in self.supports}[support]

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


class Extreme[Q](Record):
    """A signed value with the case and, for a section, the exact cut that produced it."""

    value: Q
    case: str
    station: u.Length | None = None
    side: Literal["before", "after"] | None = None
    forces: Forces | None = None


class Range[Q](Record):
    """Signed limits. A tie retains the first occurrence in input order."""

    minimum: Extreme[Q]
    maximum: Extreme[Q]


class Actions(Record):
    """Independent section extrema. Use the governing cut for coincident actions."""

    axial: Range[u.Force]
    shear_y: Range[u.Force]
    shear_z: Range[u.Force]
    torsion: Range[u.Moment]
    moment_y: Range[u.Moment]
    moment_z: Range[u.Moment]


class Reactions(Record):
    """Support forces and couples acting on the structure."""

    across: Range[u.Force]
    along: Range[u.Force]
    up: Range[u.Force]
    moment_across: Range[u.Moment]
    moment_along: Range[u.Moment]
    moment_up: Range[u.Moment]


class Movements(Record):
    """Joint translations and rotations."""

    across: Range[u.Length]
    along: Range[u.Length]
    up: Range[u.Length]
    rotation_across: Range[u.Angle]
    rotation_along: Range[u.Angle]
    rotation_up: Range[u.Angle]


def _range[Q: (u.Force, u.Moment, u.Length, u.Angle)](values: Iterable[Extreme[Q]]) -> Range[Q]:
    items = tuple(values)
    return Range(
        minimum=min(items, key=lambda x: x.value.si), maximum=max(items, key=lambda x: x.value.si)
    )


class Envelope(Record):
    """Independent signed limits across cases on a single structure and analysis order."""

    responses: tuple[Response, ...]

    def __post_init__(self) -> None:
        if not self.responses or any(
            r.structure != self.responses[0].structure for r in self.responses
        ):
            raise ValueError("an envelope needs results on one structure")
        if len({r.case.name for r in self.responses}) != len(self.responses):
            raise ValueError("use distinct case names in an envelope")
        if len({r.order for r in self.responses}) != 1:
            raise ValueError("use one analysis order per envelope")

    def response(self, case: str) -> Response:
        """Recover all other components from the same case."""
        return {r.case.name: r for r in self.responses}[case]

    def member(self, mark: str) -> Actions:
        """Exact section extremes of this formulation, including both sides of jumps."""
        cuts = [
            (r.case.name, s, x, s.at(x))
            for r in self.responses
            for s in r.member(mark).segments
            for x in s.stations
        ]

        def component[Q: (u.Force, u.Moment)](select: Callable[[Forces], Q]) -> Range[Q]:
            return _range(
                Extreme(
                    value=select(f),
                    case=case,
                    station=x,
                    side="before" if x == s.end else "after",
                    forces=f,
                )
                for case, s, x, f in cuts
            )

        return Actions(
            axial=component(lambda f: f.axial),
            shear_y=component(lambda f: f.shear_y),
            shear_z=component(lambda f: f.shear_z),
            torsion=component(lambda f: f.torsion),
            moment_y=component(lambda f: f.moment_y),
            moment_z=component(lambda f: f.moment_z),
        )

    def reaction(self, mark: str) -> Reactions:
        """Support extrema, one signed range per component."""
        loads = [(r.case.name, r.reaction(mark)) for r in self.responses]

        def component[Q: (u.Force, u.Moment)](select: Callable[[Load], Q]) -> Range[Q]:
            return _range(Extreme(value=select(v), case=k) for k, v in loads)

        return Reactions(
            across=component(lambda v: v.across),
            along=component(lambda v: v.along),
            up=component(lambda v: v.up),
            moment_across=component(lambda v: v.moment_across),
            moment_along=component(lambda v: v.moment_along),
            moment_up=component(lambda v: v.moment_up),
        )

    def displacement(self, mark: str) -> Movements:
        """Joint extrema, one signed range per component."""
        motions = [(r.case.name, r.displacement(mark)) for r in self.responses]

        def component[Q: (u.Length, u.Angle)](select: Callable[[Movement], Q]) -> Range[Q]:
            return _range(Extreme(value=select(v), case=k) for k, v in motions)

        return Movements(
            across=component(lambda v: v.across),
            along=component(lambda v: v.along),
            up=component(lambda v: v.up),
            rotation_across=component(lambda v: v.rotation_across),
            rotation_along=component(lambda v: v.rotation_along),
            rotation_up=component(lambda v: v.rotation_up),
        )


class Mode(Record):
    """Shape normalized to unit maximum motion. Its scale and sign are arbitrary."""

    structure: Tower[Any]
    displacements: tuple[Movement, ...]
    curves: tuple[Curve, ...]
    frequency: u.Frequency | None = None
    residual: float | None = None
    """Relative imbalance in free eigenvector coordinates."""
    effective_mass: tuple[u.Mass, u.Mass, u.Mass] | None = None
    """Participating mass for uniform base translations across, along and up."""
    preload: Response | None = None


class Buckling(Record):
    """Positive elastic critical load factors and corresponding shapes."""

    response: Response
    factors: tuple[float, ...]
    modes: tuple[Mode, ...]
    preload: Response | None = None


class Issue(Record):
    """One unresolved input. A mark identifies a physical member or component."""

    reason: str
    mark: str | None = None
    joint: str | None = None
    at: Literal["start", "through", "end"] | None = None
    offset: u.Length | None = None
    support: Support | None = None

    def __str__(self) -> str:
        if self.support:
            return f"{self.support} ({self.reason})"
        target = " ".join(t for t in (self.mark, self.at, self.joint) if t)
        return f"{target} needs {self.reason}" if target else self.reason


class Readiness(Record):
    """Blockers for the requested equilibrium problem, with mechanisms if assembled."""

    issues: tuple[Issue, ...]
    mechanisms: tuple[Mode, ...] = ()

    def __str__(self) -> str:
        """Group repeated findings without losing individual marks in issues."""
        counts = Counter(i.reason for i in self.issues)
        first: dict[str, Issue] = {}
        for issue in self.issues:
            first.setdefault(issue.reason, issue)
        return (
            ", ".join(
                str(item) if counts[reason] == 1 else f"{item} ({counts[reason]} affected)"
                for reason, item in first.items()
            )
            or "ready"
        )

    @property
    def ready(self) -> bool:
        """Whether the requested model passed preflight."""
        return not self.issues


class CaseResult(Record):
    """Outcome of one requested load case. The original input is always retained."""

    case: LoadCase | Combination
    status: Literal["solved", "failed", "incomplete"]
    response: Response | None = None
    reason: str | None = None
    issues: tuple[Issue, ...] = ()

    def __post_init__(self) -> None:
        if self.status == "solved":
            if (
                self.response is None
                or self.reason is not None
                or self.response.case != self.case
                or self.issues
            ):
                raise ValueError("a solved case needs its own response")
        elif (
            self.status not in ("failed", "incomplete")
            or self.response is not None
            or not self.reason
        ):
            raise ValueError("an unsuccessful case needs a reason")

    @property
    def name(self) -> str:
        return self.case.name

    @property
    def iterations(self) -> tuple[int, ...]:
        """Completed equilibrium corrections by load step."""
        return self.response.iterations if self.response else ()


class Study(Record):
    """A named outcome for every requested case, in input order."""

    structure: Tower[Any]
    cases: tuple[CaseResult, ...]
    order: int
    divisions: int
    steps: int

    def __post_init__(self) -> None:
        if not self.cases or len({c.name for c in self.cases}) != len(self.cases):
            raise ValueError("a study needs distinct case names")
        if any(
            r.structure != self.structure or r.order != self.order or r.divisions != self.divisions
            for r in self.responses
        ):
            raise ValueError("study responses must use the same structure, order and mesh")

    @property
    def failed(self) -> tuple[CaseResult, ...]:
        """Unstable or nonconverged cases."""
        return tuple(c for c in self.cases if c.status == "failed")

    @property
    def incomplete(self) -> tuple[CaseResult, ...]:
        """Cases with missing or inconsistent input data."""
        return tuple(c for c in self.cases if c.status == "incomplete")

    @property
    def converged(self) -> bool:
        return all(c.status == "solved" for c in self.cases)

    @property
    def responses(self) -> tuple[Response, ...]:
        """Solved cases only. Inspect failed and incomplete separately."""
        return tuple(c.response for c in self.cases if c.response is not None)

    def response(self, name: str) -> Response:
        """Look up one solution or explain why it was unavailable."""
        outcome = {c.name: c for c in self.cases}[name]
        if outcome.response is None:
            raise Missing(f"{name} {outcome.status} ({outcome.reason})")
        return outcome.response

    @cached_property
    def envelope(self) -> Envelope:
        """Require the complete case list before reporting design extremes."""
        if not self.converged:
            missing = ", ".join(c.name for c in self.cases if c.response is None)
            raise Missing(f"no complete envelope without {missing}")
        return Envelope(responses=self.responses)
