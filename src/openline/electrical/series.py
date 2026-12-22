r"""Series impedance from internal, external, and earth-return contributions."""

import math
from functools import lru_cache

import numpy as np
from numpy.typing import NDArray

from openline.conductors import Conductor, WireSpec
from openline.conductors.strands import Center, Hand, HelicalBand, Helix
from openline.electrical import _earth, _line, _wires
from openline.electrical.matrices import Phases, impedance_matrix, impedance_value
from openline.environment import Earth
from openline.lines import Line, Placed
from openline.materials import ByTemperature, CladSteel, Iron, Metal
from openline.records import Missing
from openline.units import (
    MU_0,
    Frequency,
    Impedance,
    Length,
    PerKelvin,
    ReactancePerLength,
    ResistancePerLength,
    Resistivity,
    Temperature,
    celsius,
    per_kelvin,
)

__all__ = ["earth", "external"]


def impedance(line: Line, temperature: Temperature, frequency: Frequency) -> Phases[Impedance]:
    r"""Phase impedance matrix per unit length, ordered by circuit and phase.

    Wire :math:`i` hangs at its mean height :math:`h_i` along the span at ``temperature``
    (:func:`wires`). Wires :math:`i` and :math:`k` lie :math:`x_{ik}` apart horizontally,
    :math:`d_{ik}` apart, and :math:`D_{ik}` from one to the other's image, with
    :math:`d_{ii} = r_i` and :math:`D_{ii} = 2h_i`. With each wire's :func:`internal_impedance`
    :math:`z_i`, and
    Carson's integral over earth of resistivity :math:`\rho` and relative permittivity
    :math:`\varepsilon_r` (Wise 1948),

    .. math::  Z_{ik} = \delta_{ik}\,z_i
               + j\frac{\omega\mu_0}{2\pi}\left[\ln\frac{D_{ik}}{d_{ik}} + 2J_{ik}\right]

    .. math::  J_{ik} &= \int_0^\infty
                   \frac{e^{-(h_i+h_k)\xi}\cos x_{ik}\xi}{\xi + \sqrt{\xi^2 + m^2}}\,d\xi \\
               m^2 &= j\omega\mu_0
                   \left[\frac{1}{\rho} + j\omega\varepsilon_0(\varepsilon_r - 1)\right]

    Subconductors share their phase's voltage and shield wires are grounded:

    .. math::  \mathbf Z_\phi = \left(\mathbf U^\mathsf T\mathbf Z^{-1}\mathbf U\right)^{-1}

    with :math:`U_{i\phi} = 1` where wire :math:`i` belongs to phase :math:`\phi`, else 0."""
    wires = _line.held(line, temperature)
    at = _line.geometry(line, wires, temperature)
    own = internal_by_wire(wires, temperature=temperature, frequency=frequency)
    (rows,) = _impedances(at, own, earth=line.earth, frequency=frequency)
    return impedance_matrix(rows, line.labels)


def internal_by_wire(
    wires: list[_line.Held], *, temperature: Temperature, frequency: Frequency
) -> NDArray[np.complex128]:
    """One row of internal impedance values in wire order, in ohms per meter."""
    own = [
        _complex(internal_impedance(wire.conductor, temperature=temperature, frequency=frequency))
        for wire in wires
    ]
    return np.asarray([own], dtype=np.complex128)


def _impedances(
    at: _line.Geometry, internal: NDArray[np.complex128], *, earth: Earth, frequency: Frequency
) -> NDArray[np.complex128]:
    """Phase impedance matrices per length, in Ω/m, one for each line of a geometry
    (``impedance``). ``internal`` is each wire's internal impedance in each line. Across many
    lines, Carson's integral is interpolated in each kind of pair's lift
    (``_earth.interpolated``)."""
    pairs = at.pairs
    z = 1j * frequency.si * MU_0 * np.log(np.hypot(pairs.apart, pairs.above) / pairs.near)
    if frequency.si > 0:
        m, _ = _earth._constants(frequency.si, earth.resistivity.si, earth.relative_permittivity)
        carson = _earth.interpolated(
            lambda lifts: _earth.carsons(pairs.held + lifts[:, pairs.kinds], pairs.apart, m),
            pairs.lowered,
            pairs.kinds,
        )
        z = z + 2j * frequency.si * MU_0 * carson
    full = z[:, pairs.whole]
    diagonal = np.arange(len(at.across))
    full[:, diagonal, diagonal] += internal
    return _wires.reduced(full, at.groups)


def internal_impedance(
    conductor: Conductor | WireSpec,
    temperature: Temperature,
    frequency: Frequency,
) -> Impedance:
    r"""Internal impedance per unit length of a conductor; at zero frequency, its DC resistance.

    Every wire conducts, steel cores included (ASTM B232, 12.2). A wire of radius :math:`r`,
    resistivity :math:`\rho` and relative permeability :math:`\mu_r` has its skin effect
    (Schelkunoff 1934),

    .. math::  z &= \frac{\kappa\rho}{2\pi r}\,\frac{I_0(\kappa r)}{I_1(\kappa r)} \\
               \kappa &= \sqrt{\frac{j\omega\mu_0\mu_r}{\rho}}

    times its stranding factor :math:`\sec\theta`; a clad wire is a steel core under its skin.
    The wires conduct in parallel, coupled by their fields, the field along the axis that each
    helical layer makes included. Resistivity and steel's permeability follow temperature, not
    current. A steel core under an odd number of aluminum layers also carries an axial field
    that rises with current, which is not modeled (IEEE 738-2023, 4.4.6.3). Raises ``Missing``
    without the lay or its direction. A wire specified by measured properties
    requires internal impedance at the requested temperature and frequency."""
    if isinstance(conductor, WireSpec):
        for point in conductor.internal:
            if point.frequency == frequency and point.temperature == temperature:
                return point.impedance
        raise Missing(f"{conductor.title} has no internal impedance at {temperature}, {frequency}")
    within = _internal(conductor, temperature, frequency)
    outside = frequency.si * MU_0 * math.log(2 / conductor.diameter.si)
    return impedance_value(within - 1j * outside)


def resistance(
    conductor: Conductor | WireSpec, temperature: Temperature, frequency: Frequency
) -> ResistancePerLength:
    """Resistance per unit length of a conductor: the real part of its
    :func:`internal_impedance`."""
    return internal_impedance(conductor, temperature=temperature, frequency=frequency).resistance


def external(a: Placed, b: Placed, frequency: Frequency) -> Impedance:
    """External impedance per unit length of two wires over a perfectly conducting earth: the
    logarithm term of ``impedance``."""
    near, image = _line.images(a, b)
    reactance = ReactancePerLength(_earth.external(near, image, frequency.si))
    return Impedance(ResistancePerLength(0), reactance)


def earth(a: Placed, b: Placed, frequency: Frequency, earth: Earth) -> Impedance:
    r"""Earth-return impedance per unit length of two wires: the :math:`J_{ik}` term of
    ``impedance``, Carson's integral in closed form (Theodoulidis 2015)."""
    above = a.point.height.si + b.point.height.si
    apart = abs(a.point.across.si - b.point.across.si)
    resistivity, permittivity = earth.resistivity.si, earth.relative_permittivity
    z = _earth.earth(above, apart, frequency.si, resistivity, permittivity)
    return impedance_value(z)


def gmr(conductor: Conductor | WireSpec, temperature: Temperature, frequency: Frequency) -> Length:
    r"""Geometric mean radius of a conductor at a positive frequency,

    .. math::  r\,e^{-2\pi\,\mathrm{Im}\,z/\omega\mu_0}

    with :math:`r` its radius and :math:`z` its :func:`internal_impedance`. It approaches
    :math:`r` as frequency rises and current crowds to the surface."""
    if frequency.si <= 0:
        raise ValueError("GMR requires a positive frequency")
    reactance = internal_impedance(
        conductor, temperature=temperature, frequency=frequency
    ).reactance.si
    return conductor.diameter / 2 * math.exp(-reactance / (frequency.si * MU_0))


def resistivity(metal: type[Metal], temperature: Temperature) -> Resistivity:
    r"""Resistivity of a metal at a temperature, linear from 20 °C:

    .. math::  \rho(T) = \rho_{20} + \frac{d\rho}{dT}\,(T - 20\ ^\circ\mathrm{C})

    Grades and alloys share their base metal's slope (NBS Handbook 100, p. 14, Matthiessen's
    rule)."""
    rise = temperature.to(celsius) - 20
    rho = metal.resistivity.si + metal.resistivity_rise.si * rise
    return Resistivity(rho)


def temperature_coefficient(metal: type[Metal]) -> PerKelvin:
    r"""Temperature coefficient of resistance of a metal at 20 °C and constant mass,
    :math:`(d\rho/dT)/\rho_{20}`."""
    return per_kelvin(metal.resistivity_rise.si / metal.resistivity.si)


@lru_cache(maxsize=4096)
def _internal(conductor: Conductor, temperature: Temperature, frequency: Frequency) -> complex:
    """Calculate the wires' impedance in parallel.

    The wires of a layer of one strand carry equal current, so each such layer is one unknown.
    A layer that mixes strands is solved wire by wire."""
    paths, groups = _wires_of(conductor, temperature)
    rows = _wires.rows([group[0] for group in groups], paths, frequency.si)
    summed = np.stack([rows[:, group].sum(axis=1) for group in groups], axis=1)
    currents = np.linalg.solve(summed, np.ones(len(groups)))
    return complex(1 / (np.array([len(group) for group in groups]) @ currents))


def _wires_of(
    conductor: Conductor, temperature: Temperature
) -> tuple[list[_wires.Wire | _wires.Laid], list[list[int]]]:
    """Build wire paths with layer geometry, resistivity, and material permeability, and group
    the paths that carry equal current."""
    found: list[_wires.Wire | _wires.Laid] = []
    groups: list[list[int]] = []
    for layer in conductor.layers:
        places = list(range(len(found), len(found) + len(layer.wires)))
        groups.extend([places] if len(set(layer.wires)) == 1 else ([place] for place in places))
        for place, strand in enumerate(layer.wires):
            radius = strand.diameter.si / 2
            match layer:
                case Helix() | HelicalBand() if layer.hand is None:
                    raise Missing(
                        f"{conductor.title}: openline does not have {conductor.standard}'s "
                        "direction of lay"
                    )
                case Helix() | HelicalBand():
                    angle = 2 * math.pi * place / len(layer.wires)
                    x, y = layer.radius.si * math.cos(angle), layer.radius.si * math.sin(angle)
                    turn = 1 if layer.hand is Hand.RIGHT else -1
                    wire = _wire(strand.material, x, y, radius, temperature)
                    found.append(
                        _wires.Laid(wire, layer.radius.si, layer.lay.si, turn, layer.factor)
                    )
                case Center():
                    found.append(_wire(strand.material, 0.0, 0.0, radius, temperature))
                case _:
                    raise Missing(
                        f"{conductor.title}: openline does not have {conductor.standard}'s lay "
                        "for its rings"
                    )
    return found, groups


def _wire(
    metal: type[Metal], x: float, y: float, radius: float, temperature: Temperature
) -> _wires.Wire:
    r"""A wire at a place. A clad steel wire is a steel core under its skin; the core's
    resistivity keeps the whole wire's, with the skin a share :math:`f` of the area:

    .. math::  \frac{1}{\rho} = \frac{f}{\rho_2} + \frac{1 - f}{\rho_1}"""
    rho = resistivity(metal, temperature=temperature).si
    if not issubclass(metal, CladSteel):
        return _wires.Wire(x, y, radius, rho, _permeability(metal, temperature))
    skin = metal.cladding
    outer = resistivity(skin, temperature=temperature).si
    share = 1 - (1 - metal.cladding_thickness) ** 2
    inner = (1 - share) / (1 / rho - share / outer)
    if not inner > resistivity(Iron, temperature=temperature).si:
        raise Missing(f"the skin given for {metal} leaves its core more conductive than iron")
    core = _wires.Core(
        radius * (1 - metal.cladding_thickness), inner, _permeability(metal, temperature)
    )
    return _wires.Wire(x, y, radius, outer, _permeability(skin, temperature), core)


def _permeability(metal: type[Metal], temperature: Temperature) -> complex:
    """A metal's relative permeability: its number, or its measured value at ``temperature``."""
    given = metal.relative_permeability
    return given.at(temperature) if isinstance(given, ByTemperature) else complex(given)


def _complex(value: Impedance) -> complex:
    return complex(value.resistance.si, value.reactance.si)
