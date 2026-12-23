"""Actions on structures in across, along and up coordinates."""

import math
from typing import Literal

from openline import units as u
from openline.lines import Line, Phase
from openline.records import Record
from openline.structures.supports import Support

__all__ = [
    "Combination",
    "Distributed",
    "Equipment",
    "Exposure",
    "Ice",
    "Load",
    "LoadCase",
    "Movement",
    "Pretension",
    "SelfWeight",
    "SpanLoad",
    "TemperatureChange",
    "Wind",
    "WirePull",
]


def _check(
    kind: type[u.Force] | type[u.Moment] | type[u.ForcePerLength] | type[u.Length] | type[u.Angle],
    *values: u.Force | u.Moment | u.ForcePerLength | u.Length | u.Angle,
) -> None:
    if not all(isinstance(v, kind) and math.isfinite(v.si) for v in values):
        raise ValueError(f"expected finite {kind.__name__} components")


class Load(Record):
    """Applied force and right-handed couple at a joint."""

    joint: str
    across: u.Force = u.n(0)
    along: u.Force = u.n(0)
    up: u.Force = u.n(0)
    moment_across: u.Moment = u.n_m(0)
    moment_along: u.Moment = u.n_m(0)
    moment_up: u.Moment = u.n_m(0)

    def __post_init__(self) -> None:
        if not self.joint.strip():
            raise ValueError("a load needs a joint mark")
        _check(u.Force, self.across, self.along, self.up)
        _check(u.Moment, self.moment_across, self.moment_along, self.moment_up)


class Movement(Record):
    """Prescribed movement of restrained directions, including settlement."""

    joint: str
    across: u.Length = u.m(0)
    along: u.Length = u.m(0)
    up: u.Length = u.m(0)
    rotation_across: u.Angle = u.Angle(0)
    rotation_along: u.Angle = u.Angle(0)
    rotation_up: u.Angle = u.Angle(0)

    def __post_init__(self) -> None:
        if not self.joint.strip():
            raise ValueError("a movement needs a joint mark")
        _check(u.Length, self.across, self.along, self.up)
        _check(u.Angle, self.rotation_across, self.rotation_along, self.rotation_up)


class Distributed(Record):
    """Uniform force per unit working length in structure coordinates."""

    member: str
    across: u.ForcePerLength = u.n_per_m(0)
    along: u.ForcePerLength = u.n_per_m(0)
    up: u.ForcePerLength = u.n_per_m(0)

    def __post_init__(self) -> None:
        if not self.member.strip():
            raise ValueError("a distributed load needs a member mark")
        _check(u.ForcePerLength, self.across, self.along, self.up)


class Pretension(Record):
    """Initial pull if held at the original working length, before equilibration."""

    member: str
    force: u.Force

    def __post_init__(self) -> None:
        _check(u.Force, self.force)
        if not self.member.strip() or self.force.si <= 0:
            raise ValueError("pretension needs a member and positive tensile force")


class TemperatureChange(Record):
    """Uniform change in member temperature from its stress-free condition."""

    member: str
    initial: u.Temperature
    final: u.Temperature

    def __post_init__(self) -> None:
        if not self.member.strip() or not all(
            isinstance(t, u.Temperature) and 0 <= t.si < math.inf
            for t in (self.initial, self.final)
        ):
            raise ValueError("give a member and two finite absolute temperatures")


class SelfWeight(Record):
    """Gravity on each marked member and component once, using the takeoff."""


class Exposure(Record, kw_only=False):
    """Scale a tower load on selected marks or a band of elevations.

    Scale wind pressure, member ice thickness or component ice volume.
    Use the member midpoint or component attachment height above the datum.
    Include the lower bound and exclude the upper bound. Overlapping factors
    multiply. Leave the marks empty to include all of them.
    """

    factor: float
    above: u.Length | None = None
    below: u.Length | None = None
    marks: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for z in (self.above, self.below):
            if z is not None:
                _check(u.Length, z)
        if self.above is not None and self.below is not None and self.above >= self.below:
            raise ValueError("exposure elevations must increase")
        if not 0 <= self.factor < math.inf:
            raise ValueError("exposure needs a finite nonnegative factor")
        if len(set(self.marks)) != len(self.marks) or any(not m.strip() for m in self.marks):
            raise ValueError("exposure marks must be distinct and nonempty")

    def _applies(self, mark: str, z: float) -> bool:
        return (
            (not self.marks or mark in self.marks)
            and (self.above is None or z >= self.above.si)
            and (self.below is None or z < self.below.si)
        )


def _exposure(
    exposure: tuple[Exposure, ...],
    items: tuple[tuple[str, u.Area | u.Volume], ...],
    kind: type[u.Area] | type[u.Volume],
) -> None:
    if not all(isinstance(e, Exposure) for e in exposure):
        raise TypeError("expected tower exposure factors")
    if len(dict(items)) != len(items) or any(
        not mark.strip() or not isinstance(v, kind) or not 0 <= v.si < math.inf for mark, v in items
    ):
        raise ValueError(f"expected one nonnegative {kind.__name__} per component mark")


class Wind(Record):
    """Uniform cross-flow drag on exposed members or on a span's wires.

    Direction of travel is measured from along toward across. Supply air
    density and the coefficient for the loaded objects. No shielding or
    height factors are implicit.
    """

    speed: u.Speed
    direction: u.Angle
    density: u.Density
    drag: float
    exposure: tuple[Exposure, ...] = ()
    areas: tuple[tuple[str, u.Area], ...] = ()
    """Projected area per additional tower component, including any ice."""

    def __post_init__(self) -> None:
        _exposure(self.exposure, self.areas, u.Area)
        if not (
            isinstance(self.speed, u.Speed)
            and 0 <= self.speed.si < math.inf
            and isinstance(self.direction, u.Angle)
            and math.isfinite(self.direction.si)
            and isinstance(self.density, u.Density)
            and 0 < self.density.si < math.inf
            and 0 < self.drag < math.inf
        ):
            raise ValueError("invalid wind speed, direction, air density or drag coefficient")

    @property
    def pressure(self) -> u.Stress:
        """Dynamic pressure before drag and incidence factors."""
        return u.Stress(0.5 * self.density.si * self.speed.si**2)


class Ice(Record):
    """Radial ice on span wires or, as a standalone load, on the tower.

    Coating increases the diameter seen by wind. A tower's ice coating
    applies to all active wind cases in the same combination.
    """

    thickness: u.Length
    density: u.Density
    exposure: tuple[Exposure, ...] = ()
    area_factor: float = 1.0
    """Iced to bare projected area ratio for fittings."""
    volumes: tuple[tuple[str, u.Volume], ...] = ()
    """Ice volume per additional tower component, before exposure factors."""

    def __post_init__(self) -> None:
        _exposure(self.exposure, self.volumes, u.Volume)
        if not (
            1 <= self.area_factor < math.inf
            and isinstance(self.thickness, u.Length)
            and 0 < self.thickness.si < math.inf
            and isinstance(self.density, u.Density)
            and 0 < self.density.si < math.inf
        ):
            raise ValueError("ice needs positive radial thickness and density")


class Equipment(Record, kw_only=False):
    """An additional force at a support's bundle center in structure axes.

    Use once per assembly for equipment outside the existing weight inventory.
    A negative vertical force loads the strings and yoke downwards.
    """

    support: Support
    across: u.Force = u.n(0)
    along: u.Force = u.n(0)
    up: u.Force = u.n(0)

    def __post_init__(self) -> None:
        if not isinstance(self.support, Support):
            raise TypeError("equipment needs a support")
        _check(u.Force, self.across, self.along, self.up)


class WirePull(Record):
    """Resultant of a span's wires at one support."""

    support: Support
    across: u.Force
    along: u.Force
    up: u.Force


class SpanLoad(Record, kw_only=False):
    """Pulls from one end of a span, in the supporting structure's axes.

    The line supplies the horizontal span. Bearing points from start to end,
    measured from along toward across. Rise is end height minus start height.
    Both describe the same span at either end. Accessory reactions follow
    their tributary lengths without changing catenary tension.
    """

    line: Line
    end: Literal["start", "end"]
    temperature: u.Temperature
    wind: Wind | None = None
    ice: Ice | None = None
    bearing: u.Angle = u.Angle(0)
    rise: u.Length = u.m(0)
    terminations: tuple[Support, ...] = ()
    """Choose one support per phase that has multiple terminations."""
    released: tuple[Support, ...] = ()
    """Supports whose complete bundle or shield pull has been removed at this end."""

    def __post_init__(self) -> None:
        _check(u.Angle, self.bearing)
        _check(u.Length, self.rise)
        if not isinstance(self.line, Line):
            raise TypeError("a span load needs a line")
        if not isinstance(self.line.span, u.Length) or not 0 < self.line.span.si < math.inf:
            raise ValueError("span must be positive and finite")
        phases = [p for c in self.line.circuits for p in c.phases]
        if len(self.terminations) != sum(len(p.supports) > 1 for p in phases) or len(
            set(self.terminations)
        ) != len(self.terminations):
            raise ValueError("select one termination per multi-support phase")
        selected = [self.termination(p) for p in phases]
        selected.extend(w.support for w in self.line.shields)
        if len(set(selected)) != len(selected):
            raise ValueError("each phase or shield needs a distinct termination")
        if len(set(self.released)) != len(self.released) or not set(selected).issuperset(
            self.released
        ):
            raise ValueError("release only distinct wire supports selected at this end")
        if self.wind is not None and not isinstance(self.wind, Wind):
            raise TypeError("expected wind conditions")
        if self.ice is not None and not isinstance(self.ice, Ice):
            raise TypeError("expected radial ice")
        if (self.wind and (self.wind.areas or self.wind.exposure)) or (
            self.ice and (self.ice.volumes or self.ice.exposure)
        ):
            raise ValueError("tower exposure and component loads do not apply to span wires")
        if self.end not in ("start", "end") or not (
            isinstance(self.temperature, u.Temperature) and 0 <= self.temperature.si < math.inf
        ):
            raise ValueError("specify span end and finite absolute temperature")

    def termination(self, phase: Phase) -> Support:
        """The wire support selected for this phase at the specified end."""
        if not any(phase in circuit.phases for circuit in self.line.circuits):
            raise ValueError("phase does not belong to this span")
        if len(phase.supports) == 1:
            return phase.supports[0]
        selected = [s for s in phase.supports if s in self.terminations]
        if len(selected) != 1:
            raise ValueError("select one termination per multi-support phase")
        return selected[0]

    @property
    def pulls(self) -> tuple[WirePull, ...]:
        """Bundle and shield resultants before transfer through the hardware."""
        from ._span import pulls

        return pulls(self)


type Action = (
    Load
    | Movement
    | Distributed
    | TemperatureChange
    | SelfWeight
    | SpanLoad
    | Wind
    | Ice
    | Pretension
    | Equipment
)


class LoadCase(Record):
    """Forces and imposed movements acting together."""

    name: str
    loads: tuple[Action, ...]

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.loads:
            raise ValueError("a load case needs a name and applied forces")
        if not all(isinstance(x, Action.__value__) for x in self.loads):
            raise TypeError("unknown structural action")
        if sum(isinstance(x, SelfWeight) for x in self.loads) > 1:
            raise ValueError("count self-weight once per load case")
        if sum(isinstance(x, Ice) for x in self.loads) > 1:
            raise ValueError("use one tower ice coating per load case")


class Combination(Record):
    """Factored actions. Solve the combined loading in a single equilibrium problem."""

    name: str
    cases: tuple[tuple[float, LoadCase], ...]

    def __post_init__(self) -> None:
        if (
            not self.name.strip()
            or not self.cases
            or any(not math.isfinite(f) or not isinstance(case, LoadCase) for f, case in self.cases)
        ):
            raise ValueError("give a name and finite factors on load cases")
        if (
            sum(
                isinstance(action, SelfWeight)
                for factor, case in self.cases
                if factor
                for action in case.loads
            )
            > 1
        ):
            raise ValueError("factor one self-weight source per combination")
        if sum(isinstance(a, Ice) for f, c in self.cases if f for a in c.loads) > 1:
            raise ValueError("use one tower ice coating per combination")
