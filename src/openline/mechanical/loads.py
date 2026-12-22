"""Actions on structures in across, along and up coordinates."""

import math
from typing import Literal

from openline import units as u
from openline.lines import Line
from openline.records import Record
from openline.structures.supports import Support

__all__ = [
    "Combination",
    "Distributed",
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

    def __post_init__(self) -> None:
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
    """Uniform radial ice on each wire."""

    thickness: u.Length
    density: u.Density

    def __post_init__(self) -> None:
        if not (
            isinstance(self.thickness, u.Length)
            and 0 < self.thickness.si < math.inf
            and isinstance(self.density, u.Density)
            and 0 < self.density.si < math.inf
        ):
            raise ValueError("ice needs positive radial thickness and density")


class WirePull(Record):
    """Resultant of a span's wires at one support."""

    support: Support
    across: u.Force
    along: u.Force
    up: u.Force


class SpanLoad(Record, kw_only=False):
    """Conductor and shield pulls from one end of a level span.

    Positive along points from start to end. Equipment weight is separate.
    """

    line: Line
    end: Literal["start", "end"]
    temperature: u.Temperature
    wind: Wind | None = None
    ice: Ice | None = None

    def __post_init__(self) -> None:
        if self.wind is not None and not isinstance(self.wind, Wind):
            raise TypeError("expected wind conditions")
        if self.ice is not None and not isinstance(self.ice, Ice):
            raise TypeError("expected radial ice")
        if self.end not in ("start", "end") or not (
            isinstance(self.temperature, u.Temperature) and 0 <= self.temperature.si < math.inf
        ):
            raise ValueError("specify span end and finite absolute temperature")

    @property
    def pulls(self) -> tuple[WirePull, ...]:
        """Bundle and shield resultants before transfer through the hardware."""
        from ._loading import pulls

        return pulls(self)


type Action = (
    Load | Movement | Distributed | TemperatureChange | SelfWeight | SpanLoad | Wind | Pretension
)


class LoadCase(Record):
    """Forces and imposed movements acting together."""

    name: str
    loads: tuple[Action, ...]

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.loads:
            raise ValueError("a load case needs a name and applied forces")
        if not all(
            isinstance(
                x,
                Load
                | Movement
                | Distributed
                | TemperatureChange
                | SelfWeight
                | SpanLoad
                | Wind
                | Pretension,
            )
            for x in self.loads
        ):
            raise TypeError("unknown structural action")
        if sum(isinstance(x, SelfWeight) for x in self.loads) > 1:
            raise ValueError("count self-weight once per load case")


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
