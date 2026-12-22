r"""Conductor mass, weight, elastic modulus, thermal expansion, and rated strength, calculated
from wire geometry, materials, and the rules of the conductor's standard."""

from decimal import ROUND_HALF_EVEN, Decimal
from functools import lru_cache

from openline.conductors import Conductor, WireSpec
from openline.conductors.strands import Center, Helical, Layer, Strand
from openline.materials import Metal, Steel
from openline.records import Missing
from openline.units import (
    GRAVITY,
    Conversion,
    Force,
    ForcePerLength,
    MassPerLength,
    PerKelvin,
    Stress,
    kg_per_m,
    kn,
    lbf,
    n,
    n_per_m,
    per_kelvin,
)

__all__ = ["expansion", "mass", "masses", "modulus", "stiffness", "strength", "weight"]


def mass(conductor: Conductor | WireSpec) -> MassPerLength:
    """Mass per length from strands or specified unit weight under standard gravity."""
    if isinstance(conductor, WireSpec):
        return kg_per_m(conductor.weight.si / GRAVITY)
    return kg_per_m(sum(each.si for each in masses(conductor)))


def masses(conductor: Conductor | WireSpec) -> tuple[MassPerLength, ...]:
    """Each strand's mass per unit length, in the conductor's strand order."""
    return _masses(_construction(conductor))


def _construction(conductor: Conductor | WireSpec) -> Conductor:
    if isinstance(conductor, WireSpec):
        raise Missing(f"{conductor.title} has no specified strand construction")
    return conductor


@lru_cache(maxsize=4096)
def _masses(conductor: Conductor) -> tuple[MassPerLength, ...]:
    """Each strand's mass per unit length, found once for a conductor."""
    found = dict.fromkeys(conductor.strands, 0.0)
    for layer in conductor.layers:
        factor = _factor(conductor, layer)
        for wire in layer.wires:
            found[wire] += wire.material.density.si * wire.area.si / wire.count * factor
    return tuple(kg_per_m(total) for total in found.values())


def weight(conductor: Conductor | WireSpec) -> ForcePerLength:
    """Weight per unit length under standard gravity."""
    return conductor.weight if isinstance(conductor, WireSpec) else _weight(conductor)


@lru_cache(maxsize=4096)
def _weight(conductor: Conductor) -> ForcePerLength:
    """Weight per unit length, found once for a conductor."""
    return n_per_m(mass(conductor).si * GRAVITY)


def modulus(conductor: Conductor | WireSpec) -> Stress:
    r"""Axial elastic modulus from strand stiffness and cross-sectional area:

    .. math::  E = \frac{1}{A}\sum_s k_s"""
    return Stress(sum(k.si for k in stiffness(conductor)) / _construction(conductor).area.si)


def expansion(conductor: Conductor | WireSpec) -> PerKelvin:
    r"""Thermal expansion coefficient, weighted by axial strand stiffness:

    .. math::  \alpha = \frac{\sum_s \alpha_s k_s}{\sum_s k_s}"""
    parts = zip(stiffness(conductor), _construction(conductor).strands, strict=True)
    weighted = [(k.si, strand.material.expansion.si) for k, strand in parts]
    return per_kelvin(sum(k * a for k, a in weighted) / sum(k for k, _ in weighted))


def stiffness(conductor: Conductor | WireSpec) -> tuple[Force, ...]:
    r"""Axial stiffness of each strand, in the conductor's strand order:

    .. math::  k_s = \sum_{i \in s} E_i A_i \cos^3\theta_i

    Wire :math:`i` has modulus :math:`E_i`, area :math:`A_i` and lay angle :math:`\theta_i`,
    zero for a straight wire. A conductor strain :math:`\varepsilon` strains the wire by
    :math:`\varepsilon\cos^2\theta_i`, and the wire's tension acts along the axis by another
    :math:`\cos\theta_i`. Bending and torsion are neglected. Raises ``Missing`` without the lay
    or a modulus."""
    return _stiffness(_construction(conductor))


@lru_cache(maxsize=4096)
def _stiffness(conductor: Conductor) -> tuple[Force, ...]:
    """Each strand's axial stiffness, found once for a conductor."""
    found = []
    for strand in conductor.strands:
        metal = strand.material
        total = 0.0
        for layer in conductor.layers:
            turned = _factor(conductor, layer) ** -3
            wires = sum(1 for wire in layer.wires if wire == strand)
            total += wires * metal.modulus.si * strand.area.si / strand.count * turned
        found.append(n(total))
    return tuple(found)


def strength(conductor: Conductor | WireSpec, *, core: type[Steel] | None = None) -> Force:
    r"""Rated breaking strength: each strand's area :math:`A_s`, times the stress
    :math:`\sigma_s` its standard rates its wires at for their nominal diameter :math:`d_s`
    (``Conductor.stress``), times its rating factor :math:`f_s`, summed,

    .. math::  \sum_s f_s\,\sigma_s(d_s)\,A_s

    to three significant figures in pounds-force, or in newtons for a conductor sized in SI
    units (ASTM B231, 9; ASTM B232, 10; ASTM B399, 9.3; ASTM B524, 8; ASTM B856, 9;
    Practice E29).

    Aluminum takes its grade's tensile strength for conductor rating: a lot average for ASTM
    B230, B398 and B609, an individual minimum for EN 50183. ``core`` names the grade of a core
    the design leaves open, one of ``Conductor.grades``: ``strength(DRAKE, core=SteelGA2)``. A
    strand its standard rates whole takes the tabulated strength (``Conductor.strengths``;
    ASTM A475, table 1). Raises ``Missing`` without the rating factors, stresses or tabulated
    strengths."""
    conductor = _construction(conductor)
    if core is not None and core not in conductor.grades:
        raise ValueError(f"{conductor.standard} names no core of {core}")
    if conductor.strengths:
        return _tabulated(conductor)
    given = conductor.stranding or ()
    factors = [rule.rating_factor for rule in given if rule.rating_factor is not None]
    if not given or len(factors) != len(given):
        raise Missing(
            f"{conductor.title}: openline does not have {conductor.standard}'s rating factors"
        )
    metric = conductor.designation.metric
    total = 0.0
    for strand, factor in zip(conductor.strands, factors, strict=True):
        metal = core if core is not None and issubclass(core, strand.material) else strand.material
        total += factor * conductor.stress(metal, strand.diameter, metric).si * strand.area.si
    return _three_figures(n(total), kn if metric else lbf)


def _tabulated(conductor: Conductor) -> Force:
    """The strength a standard tabulates for a strand of one metal, by its wires."""
    (strand,) = conductor.strands
    rated = conductor.strengths.get((strand.count, strand.diameter))
    if rated is None:
        raise Missing(
            f"{conductor.title}: openline does not have {conductor.standard}'s strength for "
            f"{strand.count} wires of {strand.diameter}"
        )
    return rated


def _three_figures(force: Force, unit: Conversion[Force]) -> Force:
    """A force rounded to three significant figures in ``unit``, half to even (Practice E29)."""
    value = Decimal(repr(force.to(unit)))
    step = Decimal(1).scaleb(value.adjusted() - 2)
    return unit(float(value.quantize(step, rounding=ROUND_HALF_EVEN)))


def _factor(conductor: Conductor, layer: Layer[Strand[Metal]]) -> float:
    """A layer's stranding factor: its helix's or helical band's, or one on the axis. A ring or
    band without lay raises ``Missing``."""
    match layer:
        case Helical():
            return layer.factor
        case Center():
            return 1.0
        case _:
            raise Missing(
                f"{conductor.title}: openline does not have {conductor.standard}'s lay for its "
                "rings"
            )
