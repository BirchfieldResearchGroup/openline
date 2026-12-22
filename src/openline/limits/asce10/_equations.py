"""Individual resistance equations from ASCE/SEI 10-15.

The designer supplies the applicable area, effective slenderness
and yield stress. These equations alone do not
establish member, connection or structure compliance.
"""

import math
from typing import Literal

from openline.units import Area, Force, Length, Stress, mm, mpa, n

from .._validation import fraction, positive


def _validate(area: Area, stress: Stress) -> None:
    if not (
        isinstance(area, Area)
        and isinstance(stress, Stress)
        and 0 < area.si < math.inf
        and 0 < stress.si < math.inf
    ):
        raise ValueError("expected positive finite area and stress")


def compression(
    area: Area, *, modulus: Stress, yield_strength: Stress, slenderness: float
) -> Force:
    """Section 3.6 axial resistance of a fully effective member. Give KL/r and Fy.

    For angles use the stress from angle_stress as yield_strength. Establish
    section effectiveness, bracing and slenderness limits separately.
    """
    _validate(area, yield_strength)
    _validate(area, modulus)
    if not 0 < slenderness < math.inf:
        raise ValueError("expected positive finite effective slenderness")
    transition = math.pi * math.sqrt(2 * modulus.si / yield_strength.si)
    if slenderness <= transition:
        strength = yield_strength.si * (1 - 0.5 * (slenderness / transition) ** 2)
    else:
        strength = modulus.si * (math.pi / slenderness) ** 2
    return n(area.si * strength)


def tension(net: Area, *, yield_strength: Stress, one_leg: bool) -> Force:
    """Sections 3.10.1 and 3.10.2 for concentric members or single-leg angles.

    Give the critical design net area including hole deductions and any required
    reduction for connection by the short leg of an unequal angle.
    """
    _validate(net, yield_strength)
    if type(one_leg) is not bool:
        raise ValueError("specify whether the angle is connected by one leg")
    return n(net.si * yield_strength.si * (0.9 if one_leg else 1.0))


def block_shear(
    *, shear: Area, tension: Area, yield_strength: Stress, ultimate_strength: Stress
) -> Force:
    """Angle connection rupture per Eq. 3.10-1, given the two critical net areas."""
    _validate(shear, ultimate_strength)
    _validate(tension, yield_strength)
    return n(0.6 * shear.si * ultimate_strength.si + tension.si * yield_strength.si)


def angle_slenderness(
    ratio: float,
    *,
    eccentric_ends: Literal[0, 1, 2],
    restrained_ends: Literal[0, 1, 2],
    redundant: bool = False,
) -> float:
    """Sections 3.7.4.2 and 3.7.4.3 for a single non-leg angle.

    Give L/r for the unsupported panel. Count normal framing eccentricities
    for short panels and partial rotation restraints for long panels.
    """
    fraction(ratio)
    if any(type(v) is not int or v not in (0, 1, 2) for v in (eccentric_ends, restrained_ends)):
        raise ValueError("count zero, one or two ends")
    if ratio <= 120:
        return (ratio, 30 + 0.75 * ratio, 60 + 0.5 * ratio)[eccentric_ends]
    limits = (250, 290, 330) if redundant else (200, 225, 250)
    if ratio > limits[restrained_ends]:
        raise ValueError("panel exceeds the range of the selected angle equation")
    return (ratio, 28.6 + 0.762 * ratio, 46.2 + 0.615 * ratio)[restrained_ends]


def angle_stress(ratio: float, *, yield_strength: Stress, modulus: Stress) -> Stress:
    """Section 3.7.3 stress to use in the column curve, given the largest flat w/t."""
    fraction(ratio)
    positive(Stress, yield_strength, modulus)
    if ratio > 25:
        raise ValueError("flat width exceeds the angle width-to-thickness limit")
    limit = 80 * 2.62 / math.sqrt(yield_strength.to(mpa))
    if ratio <= limit:
        return yield_strength
    if ratio <= 1.8 * limit:
        return Stress((1.677 - 0.677 * ratio / limit) * yield_strength.si)
    return Stress(0.0332 * math.pi**2 * modulus.si / ratio**2)


def net_area(
    gross: Area,
    *,
    thickness: Length,
    holes: tuple[Length, ...],
    punched: bool,
    stagger: tuple[tuple[Length, Length], ...] = (),
) -> Area:
    """Section 3.10.1 area along one chain of nominal holes through a constant thickness.

    Give longitudinal pitch and transverse gauge for each staggered link.
    Use the least area among the admissible chains before any short-leg adjustment.
    """
    positive(Area, gross)
    positive(Length, thickness, *holes)
    if type(punched) is not bool or len(stagger) > max(0, len(holes) - 1):
        raise ValueError("specify hole preparation and at most one stagger per link")
    loss = sum(d.si + (mm(1.6).si if punched else 0.0) for d in holes)
    for pitch, gauge in stagger:
        positive(Length, pitch, gauge)
        loss -= pitch.si**2 / (4 * gauge.si)
    net = Area(gross.si - thickness.si * loss)
    if not 0 < net.si <= gross.si:
        raise ValueError("net area must be positive and within gross area")
    return net


def bolt_stress_area(diameter: Length, *, pitch: Length) -> Area:
    """Threaded stress area per Eq. 3.10-2, with pitch measured along the axis."""
    positive(Length, diameter, pitch)
    if diameter <= pitch:
        raise ValueError("pitch must be smaller than diameter")
    return Area(math.pi / 4 * (diameter.si - 0.974 * pitch.si) ** 2)


def bolt_interaction(
    *, shear: Force, tension: Force, shear_limit: Force, tension_limit: Force
) -> float:
    """Section 4.3.4 interaction at one cross section, including any prying tension."""
    positive(Force, shear_limit, tension_limit)
    if not all(isinstance(f, Force) and 0 <= f.si < math.inf for f in (shear, tension)):
        raise ValueError("use nonnegative shear and tension")
    return math.hypot(shear.si / shear_limit.si, tension.si / tension_limit.si)


def bearing(diameter: Length, *, thickness: Length, plate: Stress, bolt: Stress) -> Force:
    """Section 4.4 bearing for one plate. Supply ultimate strengths of plate and bolt."""
    positive(Length, diameter, thickness)
    positive(Stress, plate, bolt)
    return n(1.5 * min(plate.si, bolt.si) * diameter.si * thickness.si)
