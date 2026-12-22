"""Individual axial resistance equations from ASCE/SEI 10-15.

The designer supplies the applicable area, effective slenderness
and yield stress. These equations alone do not
establish member, connection or structure compliance.
"""

import math

from openline.units import Area, Force, Stress, n

__all__ = ["block_shear", "compression", "tension"]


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

    Determine section effectiveness, local buckling, bracing and slenderness
    limits separately. Excludes angles requiring a local stress reduction.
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
