"""Elastic section actions along the eccentric ends of a pin-ended link."""

import math
from collections.abc import Iterator
from itertools import pairwise

import numpy as np

from openline import units as u
from openline.mechanical.results import Response, StayResult, SupportResult
from openline.records import Record
from openline.structures._spatial import Array, unit, xyz
from openline.structures.schedule import Stay, Tube

from ._validation import positive
from .results import Check, Inputs, Value


class EndLimits(Record):
    """Project stresses and available articulation for each end of a stay."""

    equivalent: u.Stress
    pin_shear: u.Stress
    bearing: u.Stress
    weld: u.Stress
    rotation: u.Angle

    def __post_init__(self) -> None:
        positive(u.Stress, self.equivalent, self.pin_shear, self.bearing, self.weld)
        positive(u.Angle, self.rotation)


def _stress(
    force: Array, moment: Array, axis: Array, radius: float, throat: float | None = None
) -> float:
    """Upper envelope of direct, bending, transverse and torsional stresses in Pa.

    Add the absolute extrema even where peaks occur at different locations.
    The weld is a thin circular line group at the bar perimeter.
    """
    axial = force @ axis
    shear = np.linalg.norm(force - axial * axis)
    torque = moment @ axis
    bending = np.linalg.norm(moment - torque * axis)
    if throat is None:
        area = math.pi * radius**2
        modulus = area * radius / 4
        transverse = 4 * shear / (3 * area)
    else:
        area = math.tau * radius * throat
        modulus = area * radius / 2
        transverse = shear / area
    normal = abs(axial) / area + bending / modulus
    tangent = transverse + abs(torque) / (2 * modulus)
    return math.hypot(normal, math.sqrt(3) * tangent)


def checks(
    response: Response, state: SupportResult, stay: StayResult, limits: EndLimits
) -> Iterator[Check]:
    """Transport the same signed axial resultant to each cut of the installed route.

    The round terminals move rigidly with the link. Evaluate in their installed
    coordinates, since simultaneous rotation leaves the stresses invariant.
    """
    component = response.structure.components[stay.mark]
    link = component.attachment
    assert isinstance(link, Stay)

    def row(
        rule: str, demand: Value | None, resistance: Value | None, inputs: Inputs = ()
    ) -> Check:
        return Check(
            case=response.case.name,
            kind="support",
            mark=stay.mark,
            rule=rule,
            clause="Project stay terminal",
            support=state.support,
            load=stay.reaction,
            demand=demand,
            resistance=resistance,
            inputs=inputs,
            reason="Specify both terminal paths and dimensions" if demand is None else None,
        )

    if link.ends is None:
        yield row("Stay terminals", None, None)
        return
    anchor = next(j.point for j in response.structure.connections if j.mark == link.joint)
    seat = xyz(state.installed)
    axis = unit(xyz(anchor) - seat)
    turned = unit(xyz(stay.anchor) - xyz(state.position))
    angle = math.atan2(float(np.linalg.norm(np.cross(axis, turned))), float(axis @ turned))
    yield row("Stay articulation", u.Angle(angle), limits.rotation)
    force = stay.axial.si * axis
    for i, end in enumerate(link.ends):
        route = component.shapes[end.path]
        assert isinstance(route, Tube)
        name = "Upper" if i else "Lower"
        path = [xyz(p) for p in route.path]
        radii = [r.si for r in route.radii]
        if i:
            path.reverse()
            radii.reverse()
        peak, eccentricity, station, radius = -1.0, 0.0, 0, 0.0
        for k, (a, b) in enumerate(pairwise(path)):
            tangent = unit(b - a)
            # Moment varies linearly. Its stress norm is convex at fixed radius.
            # On a taper, bound each interval by its smaller end radius.
            r, s = radii[k : k + 2]
            count = max(1, math.ceil(abs(s - r) / 0.001))
            for j in range(count):
                lo, hi = j / count, (j + 1) / count
                bound = min(r + (s - r) * lo, r + (s - r) * hi)
                for point in (a + lo * (b - a), a + hi * (b - a)):
                    moment = np.cross(seat - point, force)
                    demand = _stress(force, moment, tangent, bound)
                    if demand > peak:
                        peak, station, radius = demand, k + 1, bound
                        eccentricity = float(np.linalg.norm(np.cross(point - seat, axis)))
        inputs: Inputs = (
            ("Axial", stay.axial),
            ("Eccentricity", u.m(eccentricity)),
            ("Moment", u.n_m(abs(stay.axial.si) * eccentricity)),
            ("Segment from seat or shoe", float(station)),
            ("Diameter", u.m(2 * radius)),
        )
        yield row(f"{name} terminal stress", u.Stress(peak), limits.equivalent, inputs)
        pin = end.pin.si
        yield row(
            f"{name} pin double shear",
            u.Stress(abs(stay.axial.si) / (math.pi * pin**2 / 2)),
            limits.pin_shear,
            (("Pin", end.pin),),
        )
        yield row(
            f"{name} lug bearing",
            u.Stress(abs(stay.axial.si) / (pin * end.bearing.si)),
            limits.bearing,
            (("Pin", end.pin), ("Thickness", end.bearing)),
        )
        weld = _stress(
            force, np.cross(seat - path[0], force), unit(path[1] - path[0]), radii[0], end.throat.si
        )
        yield row(f"{name} end weld", u.Stress(weld), limits.weld, (("Throat", end.throat),))
