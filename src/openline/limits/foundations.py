"""Check simultaneous actions at the design point of each foundation."""

import math
from dataclasses import replace

from openline import units as u
from openline.mechanical.loads import Load
from openline.mechanical.results import Response, Study
from openline.records import Record
from openline.structures.foundations import Bearing, SoilCurve, Springs
from openline.structures.geometry import Point

from ._validation import index, positive
from .results import Check, Checks, Inputs, collect, responses

__all__ = ["Contact", "Footing", "Pier", "check"]


class Contact(Record):
    """Rectangular base aligned with structure axes, checked for full soil contact."""

    across: u.Length
    along: u.Length
    pressure: u.Stress
    """Permitted peak compressive pressure for this foundation and loading basis."""

    def __post_init__(self) -> None:
        positive(u.Length, self.across, self.along)
        positive(u.Stress, self.pressure)


class Pier(Record):
    """Uniform allowable tractions on a circular shaft below the reaction datum.

    Specify an effective embedment, omitting disturbed or scoured soil.
    The tip takes compression only. Shaft friction carries uplift, excess
    compression and torque. Lateral reaction varies linearly with depth.
    """

    diameter: u.Length
    embedment: u.Length
    tip: u.Stress
    friction: u.Stress
    lateral: u.Stress

    def __post_init__(self) -> None:
        positive(u.Length, self.diameter, self.embedment)
        positive(u.Stress, self.tip, self.friction, self.lateral)

    def springs(
        self,
        point: Point,
        *,
        tip: u.Length,
        shaft: u.Length,
        lateral: u.Length,
        layers: int = 4,
        sectors: int = 8,
    ) -> Springs:
        """Distribute trial soil curves on a rigid shaft below the grade point.

        Supply the displacement mobilizing each specified traction. Independent
        elastic-perfectly-plastic branches model compression-only toe bearing,
        signed shaft shear and lateral pressure. Check the combined tractions
        separately. Curve endpoints bound the investigated motion.
        """
        positive(u.Length, tip, shaft, lateral)
        if type(layers) is not int or layers < 2 or type(sectors) is not int or sectors < 3:
            raise ValueError("use at least two depth intervals and three radial sectors")

        def curve(x: u.Length, force: float, one_way: bool = False) -> SoilCurve:
            f = u.n(force)
            return SoilCurve(
                (
                    (-x * 10, -f),
                    (-x, -f),
                    (u.m(0), u.n(0)),
                    (x, u.n(0) if one_way else f),
                    (x * 10, u.n(0) if one_way else f),
                )
            )

        d, h = self.diameter.si, self.embedment.si
        base = curve(tip, math.pi * d**2 * self.tip.si / (4 * sectors), True)
        skin = curve(shaft, math.pi * d * h * self.friction.si / sectors)
        side = curve(lateral, d * h * self.lateral.si / layers)
        bearings: list[Bearing] = []
        vertical = (0.0, 0.0, 1.0)
        for i in range(sectors):
            theta = math.tau * i / sectors
            x, y = math.cos(theta), math.sin(theta)

            def offset(radius: float, depth: float, dx: float = x, dy: float = y) -> Point:
                return Point(
                    point.across + u.m(radius * dx),
                    point.along + u.m(radius * dy),
                    point.height - u.m(depth),
                )

            # A ring at R/sqrt(2) matches the disk's second moments.
            toe = offset(d / math.sqrt(8), h)
            wall = offset(d / 2, h / 2)
            bearings.extend(
                (
                    Bearing(point=toe, axis=vertical, stiffness=base),
                    Bearing(point=wall, axis=vertical, stiffness=skin),
                    Bearing(point=wall, axis=(-y, x, 0.0), stiffness=skin),
                )
            )
        for j in range(layers):
            at = point.raised(u.m(-(j + 0.5) * h / layers))
            for axis in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)):
                bearings.append(Bearing(point=at, axis=axis, stiffness=side))
        return Springs(bearings=tuple(bearings))

    def _checks(self, case: str, load: Load, inputs: Inputs) -> list[Check]:
        d, h = self.diameter.si, self.embedment.si
        end = math.pi * d * d / 4 * self.tip.si
        axial = max(load.up.si, -load.up.si - end, 0.0)
        tangential = 2 * abs(load.moment_up.si) / d
        skin = math.hypot(axial, tangential) / (math.pi * d * h)
        # Integrate p(z) = a + bz against the projected width, matching
        # both horizontal forces and both grade moments simultaneously.
        forces = (load.across.si, load.along.si)
        moments = (-load.moment_along.si, load.moment_across.si)

        def pressure(a: float, b: float) -> float:
            return math.hypot(
                *(a * f + b * m / h for f, m in zip(forces, moments, strict=True))
            ) / (d * h)

        top, bottom = pressure(4, -6), pressure(-2, 6)
        values: Inputs = (
            *inputs,
            ("Diameter", self.diameter),
            ("Depth", self.embedment),
            ("Tip capacity", u.n(end)),
            ("Shaft axial", u.n(axial)),
            ("Pressure at grade", u.Stress(top)),
            ("Pressure at toe", u.Stress(bottom)),
        )
        return [
            Check(
                kind="foundation",
                mark=load.joint,
                case=case,
                load=load,
                rule=name,
                clause="Project circular shaft equilibrium",
                demand=u.Stress(value),
                resistance=limit,
                inputs=values,
            )
            for name, value, limit in (
                ("Shaft friction and torque", skin, self.friction),
                ("Lateral soil pressure", max(top, bottom), self.lateral),
            )
        ]


class Footing(Record):
    """Independent limits at one supported joint. The point is the base centroid."""

    joint: str
    point: Point | None = None
    """Where to compare moments. Defaults to the joint itself."""
    weight: u.Force | None = None
    """Additional downward load through the base centroid in every case."""
    compression: u.Force | None = None
    uplift: u.Force | None = None
    sliding: u.Force | None = None
    overturning: u.Moment | None = None
    torsion: u.Moment | None = None
    contact: Contact | None = None
    pier: Pier | None = None

    def __post_init__(self) -> None:
        if self.contact and self.pier:
            raise ValueError("choose a shaft or rectangular contact model")
        if not self.joint.strip():
            raise ValueError("a footing needs a joint mark")
        positive(u.Force, self.weight, self.compression, self.uplift, self.sliding)
        positive(u.Moment, self.overturning, self.torsion)


def _pressure(case: str, load: Load, contact: Contact, inputs: Inputs) -> Check:
    b, length = contact.across.si, contact.along.si
    axial = -load.up.si
    spread = 6 * (abs(load.moment_across.si) / length + abs(load.moment_along.si) / b)
    low = u.Stress((axial - spread) / (b * length))
    full = low.si >= 0
    return Check(
        kind="foundation",
        mark=load.joint,
        case=case,
        load=load,
        rule="Bearing pressure",
        clause="Elastic full contact",
        resistance=contact.pressure,
        demand=u.Stress((axial + spread) / (b * length)) if full else None,
        reason=None if full else "Base loses contact. Solve for partial contact.",
        inputs=(
            *inputs,
            ("Across", contact.across),
            ("Along", contact.along),
            ("Minimum pressure", low),
        ),
    )


def check(source: Response | Study, *, basis: tuple[Footing, ...]) -> Checks:
    """Reverse each reaction and transport it to the base before adding footing weight.

    Every nonzero action needs a resistance. A contact check may provide the vertical
    compression check. Project limits must already match the case factors and datum.
    """
    joints = {j.mark: j.point for j in source.structure.connections if j.restraint or j.springs}
    footings = index(basis, lambda b: b.joint, joints)
    checks: list[Check] = []
    for response in responses(source):
        for reaction in response.reactions:
            mark = reaction.joint
            case = response.case.name
            footing = footings.get(mark, Footing(joint=mark))
            point = footing.point or joints[mark]
            weight = footing.weight or u.n(0)
            base = response.foundation(mark, point=point)
            load = replace(base, up=base.up - weight)
            inputs: Inputs = (
                ("Across datum", point.across),
                ("Along datum", point.along),
                ("Height datum", point.height),
                ("Added weight", weight),
            )
            actions: tuple[tuple[str, u.Force | u.Moment, u.Force | u.Moment | None], ...] = (
                ("Compression", -load.up, footing.compression),
                ("Uplift", load.up, footing.uplift),
                ("Sliding", u.n(math.hypot(load.across.si, load.along.si)), footing.sliding),
                (
                    "Overturning",
                    u.n_m(math.hypot(load.moment_across.si, load.moment_along.si)),
                    footing.overturning,
                ),
                ("Torsion", abs(load.moment_up), footing.torsion),
            )
            for name, demand, limit in actions:
                if footing.pier is not None and limit is None:
                    continue
                if demand.si <= 0 or (name == "Compression" and footing.contact and limit is None):
                    continue
                checks.append(
                    Check(
                        kind="foundation",
                        mark=mark,
                        case=case,
                        load=load,
                        inputs=inputs,
                        rule=name,
                        demand=demand,
                        resistance=limit,
                        clause="Specified foundation limit",
                        reason=None if limit is not None else f"Missing {name.lower()} resistance",
                    )
                )
            if footing.pier is not None:
                checks.extend(footing.pier._checks(case, load, inputs))
            if footing.contact is not None:
                checks.append(_pressure(case, load, footing.contact, inputs))
    return collect(source, checks, basis=basis)
