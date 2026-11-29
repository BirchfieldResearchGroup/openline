r"""Wire impedance matrices, magnetic coupling, and phase reduction in SI units."""

import cmath
import math
from collections.abc import Sequence
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray
from scipy import special  # type: ignore[import-untyped]

from openline.units import MU_0

__all__ = ["Core", "Laid", "Wire", "collected", "matrix", "own", "reduced", "rows"]

type Matrix = NDArray[np.complex128]


class Core(NamedTuple):
    """A wire's core, of another metal than the rest of it."""

    radius: float
    """Its radius, in meters."""
    resistivity: float
    """Its resistivity, in ohm meters."""
    permeability: complex
    """Its relative permeability."""


class Wire(NamedTuple):
    """A solid round wire of one metal, or of a skin over a core of another."""

    x: float
    """Across, from the conductor's axis, in meters."""
    y: float
    """Up, from the conductor's axis, in meters."""
    radius: float
    """Its radius, in meters."""
    resistivity: float
    """Its resistivity, in ohm meters; a clad wire's skin's."""
    permeability: complex
    """Its relative permeability, the imaginary part its magnetic loss; a clad wire's skin's."""
    core: Core | None = None
    """Its core; none for a wire of one metal."""


class Laid(NamedTuple):
    """A wire following a helical path around the conductor axis."""

    wire: Wire
    """The wire."""
    ring: float
    """The radius of its ring, in meters."""
    lay: float
    """The length along the conductor of one turn, in meters."""
    turn: int
    """The way it turns: 1 right-hand, -1 left-hand."""
    factor: float
    """How much longer it is than the conductor: its ring's stranding factor."""


def matrix(paths: Sequence[Wire | Laid], frequency: float) -> Matrix:
    r"""The wires' impedances per meter: with currents :math:`\mathbf I` along them, their
    voltages per length are :math:`\mathbf V = \mathbf Z\,\mathbf I`, against a return a meter
    away,

    .. math::

        Z_{ii} &= z_i + j\frac{\omega\mu_0}{2\pi}\ln\frac{1}{r_i} + j\omega M_{ii} \\
        Z_{ik} &= j\frac{\omega\mu_0}{2\pi}\ln\frac{1}{d_{ik}} + j\omega M_{ik}

    with :math:`z_i` a wire's own impedance (``own``), :math:`r_i` its radius and :math:`d_{ik}`
    the distance between wires. A ring turns about the others along the span, and over a turn the
    mean log of the distance from a wire to another ring's wire is the log of the outer of their
    rings' radii, by the mean value of the logarithm over a circle,
    :math:`\overline{\ln d_{ik}} = \ln\max(a_i, a_k)`; within a ring the wires keep their places.
    A ring's current turns once in each lay :math:`\lambda`, so a ring is a solenoid, its field
    along the axis its current over its lay within it, and through another ring it links

    .. math::

        M_{ik} &= \pm\frac{1}{\lambda_i\lambda_k}\,\Lambda\bigl(\min(a_i, a_k)\bigr) \\
        \Lambda(a) &= \mu_0\Bigl[\pi a^2 + \sum_k (\mu_k - 1)\,A_k(a)\Bigr]

    plus where their rings turn the same way, the sum over every wire :math:`k`, :math:`A_k(a)`
    the part of its cross-section within the circle of radius :math:`a`. Along a wire of radius
    :math:`r_k`, the alternating field drives eddy currents that screen its middle, its
    permeability to the field

    .. math::

        \mu_k &= \mu_r\,\frac{2 I_1(\kappa r_k)}{\kappa r_k\,I_0(\kappa r_k)} \\
        \kappa &= \sqrt{\frac{j\omega\mu_0\mu_r}{\rho}}

    which at DC is :math:`\mu_r`."""
    return rows(range(len(paths)), paths, frequency)


def rows(chosen: Sequence[int], paths: Sequence[Wire | Laid], frequency: float) -> Matrix:
    """Rows of ``matrix`` for the paths at the places in ``chosen``."""
    omega = 2 * math.pi * frequency
    wires = [_wire(path) for path in paths]
    at = np.asarray(chosen, dtype=int)
    x, y = np.array([wire.x for wire in wires]), np.array([wire.y for wire in wires])
    laid = np.array([isinstance(path, Laid) for path in paths])
    ring = np.array([path.ring if isinstance(path, Laid) else 0.0 for path in paths])
    turns = np.array([path.turn / path.lay if isinstance(path, Laid) else 0.0 for path in paths])

    apart = np.hypot(x[at, None] - x, y[at, None] - y)
    across = laid[at, None] & laid & (ring[at, None] != ring)
    apart = np.where(across, np.maximum(ring[at, None], ring), apart)
    apart[np.arange(len(at)), at] = [wires[i].radius for i in at]
    found: Matrix = -1j * omega * MU_0 / (2 * math.pi) * np.log(apart)

    levels = np.unique(ring[laid])
    if len(levels):
        axial = {wire: _axial(wire, frequency) for wire in {_bare(wire) for wire in wires}}
        permeance = np.array([_permeance(wires, axial, radius) for radius in levels])
        inner = permeance[np.searchsorted(levels, np.minimum(ring[at, None], ring))]
        found += 1j * omega * turns[at, None] * turns * np.where(laid[at, None] & laid, inner, 0)
    found[np.arange(len(at)), at] += [own(paths[i], frequency) for i in at]
    return found


def own(path: Wire | Laid, frequency: float) -> complex:
    r"""A wire's own impedance per meter, of the field within it, Schelkunoff's (1934) in
    modified Bessel functions of the first kind,

    .. math::

        z &= \frac{\kappa\rho}{2\pi r}\,\frac{I_0(\kappa r)}{I_1(\kappa r)} \\
        \kappa &= \sqrt{\frac{j\omega\mu_0\mu_r}{\rho}}

    with :math:`r` its radius, :math:`\rho` its resistivity and :math:`\mu_r` its relative
    permeability: at DC, :math:`\rho/\pi r^2`, and at low frequency
    :math:`\mathrm{Im}\,z = \omega\mu_0\mu_r/8\pi`. A wire with a core has the field matched
    where its metals meet (``_clad``). A wire laid at :math:`\theta` is longer than the
    conductor by its stranding factor :math:`\sec\theta`, and its impedance per length of
    conductor is :math:`\sec\theta` times a straight wire's."""
    if isinstance(path, Laid):
        return path.factor * _straight(path.wire, frequency)
    return _straight(path, frequency)


def reduced(z: Matrix, groups: Sequence[Sequence[int]]) -> Matrix:
    r"""The impedance between groups of paths, each group's in parallel at one voltage, a phase's,
    and a path in no group at none, a grounded shield wire:

    .. math::  \left(\mathbf B^\mathsf T\,\mathbf Z^{-1}\mathbf B\right)^{-1}

    (``collected``)."""
    found: Matrix = np.linalg.solve(collected(z, groups), np.eye(len(groups)))
    return found


def collected(matrix: Matrix, groups: Sequence[Sequence[int]]) -> Matrix:
    r"""What flows into each group of paths per volt of each group's voltage, each group's paths
    at its voltage, a phase's, and a path in no group at none: of impedances, the admittance
    between the groups, :math:`\mathbf B^\mathsf T\,\mathbf Z^{-1}\mathbf B`; of potential
    coefficients, their capacitance, :math:`\mathbf B^\mathsf T\,\mathbf P^{-1}\mathbf B`; with
    :math:`B_{i\phi}` one where path :math:`i` is of group :math:`\phi`, else zero. ``matrix``
    may be a stack of matrices."""
    member = np.zeros((matrix.shape[-1], len(groups)), dtype=complex)
    for column, group in enumerate(groups):
        member[list(group), column] = 1
    found: Matrix = member.T @ np.linalg.solve(np.asarray(matrix, dtype=complex), member)
    return found


def _wire(path: Wire | Laid) -> Wire:
    return path.wire if isinstance(path, Laid) else path


def _bare(wire: Wire) -> Wire:
    """A wire's radius and metal, wherever it lies."""
    return wire._replace(x=0.0, y=0.0)


def _permeance(wires: Sequence[Wire], axial: dict[Wire, complex], radius: float) -> complex:
    """The axial flux per ampere-turn per meter through the circle of ``radius`` about the axis,
    in H m. ``axial`` is each bare wire's permeability to a field along it (``_axial``)."""
    within: complex = math.pi * radius**2
    for wire in wires:
        part = _overlap(radius, math.hypot(wire.x, wire.y), wire.radius)
        within += (axial[_bare(wire)] - 1) * part
    return MU_0 * within


def _axial(wire: Wire, frequency: float) -> complex:
    """A wire's permeability to a field along it, eddy currents screening it."""
    core = wire.core
    if frequency == 0:
        if core is None:
            return complex(wire.permeability)
        inside = core.permeability * core.radius**2
        return (inside + wire.permeability * (wire.radius**2 - core.radius**2)) / wire.radius**2
    if core is not None:
        return _clad(wire, core, frequency)[1]
    kappa = _kappa(wire.resistivity, wire.permeability, frequency)
    ratio = complex(special.ive(1, kappa * wire.radius) / special.ive(0, kappa * wire.radius))
    return wire.permeability * 2 * ratio / (kappa * wire.radius)


def _overlap(radius: float, distance: float, wire: float) -> float:
    """The area common to a circle of ``radius`` about the axis and a wire's cross-section, of
    radius ``wire`` about a point ``distance`` from the axis, in square meters."""
    if distance + wire <= radius:
        return math.pi * wire**2
    if distance >= radius + wire:
        return 0.0
    if distance + radius <= wire:
        return math.pi * radius**2
    a = math.acos((distance**2 + wire**2 - radius**2) / (2 * distance * wire))
    b = math.acos((distance**2 + radius**2 - wire**2) / (2 * distance * radius))
    kite = (-distance + wire + radius) * (distance + wire - radius)
    kite *= (distance - wire + radius) * (distance + wire + radius)
    return wire**2 * a + radius**2 * b - math.sqrt(kite) / 2


def _straight(wire: Wire, frequency: float) -> complex:
    """A straight wire's own impedance per meter: ``own``'s equation."""
    core = wire.core
    if frequency == 0:
        if core is None:
            return complex(wire.resistivity / (math.pi * wire.radius**2))
        skin = math.pi * (wire.radius**2 - core.radius**2) / wire.resistivity
        return complex(1 / (skin + math.pi * core.radius**2 / core.resistivity))
    if core is not None:
        return _clad(wire, core, frequency)[0]
    kappa = _kappa(wire.resistivity, wire.permeability, frequency)
    ratio = complex(special.ive(0, kappa * wire.radius) / special.ive(1, kappa * wire.radius))
    return kappa * wire.resistivity / (2 * math.pi * wire.radius) * ratio


def _clad(wire: Wire, core: Core, frequency: float) -> tuple[complex, complex]:
    r"""A wire with a core: its own impedance per meter, and its permeability to a field along
    it. The core has :math:`\kappa_1`, :math:`\rho_1` out to :math:`r_1`; the skin has
    :math:`\kappa_2`, :math:`\rho_2`, :math:`\mu_2` out to :math:`r_2`. With
    :math:`\zeta_0 = \kappa_1 r_1`, :math:`\zeta_1 = \kappa_2 r_1`, :math:`\zeta_2 = \kappa_2 r_2`,
    the fields are matched where the metals meet:

    .. math::

        z &= \frac{\kappa_2\rho_2}{2\pi r_2}\,
            \frac{I_0(\zeta_2) + t K_0(\zeta_2)}{I_1(\zeta_2) - t K_1(\zeta_2)} \\
        t &= \frac{q I_1(\zeta_1) - I_0(\zeta_1)}{K_0(\zeta_1) + q K_1(\zeta_1)} \\
        q &= \frac{\kappa_1\rho_1 I_0(\zeta_0)}{\kappa_2\rho_2 I_1(\zeta_0)}

    .. math::

        \mu &= \frac{2\mu_2}{\zeta_2}\,
            \frac{I_1(\zeta_2) - u K_1(\zeta_2)}{I_0(\zeta_2) + u K_0(\zeta_2)} \\
        u &= \frac{I_1(\zeta_1) - p I_0(\zeta_1)}{K_1(\zeta_1) + p K_0(\zeta_1)} \\
        p &= \frac{\kappa_1\rho_1 I_1(\zeta_0)}{\kappa_2\rho_2 I_0(\zeta_0)}

    Bessel functions are taken scaled, so none overflows at high frequency."""
    inner = _kappa(core.resistivity, core.permeability, frequency)
    outer = _kappa(wire.resistivity, wire.permeability, frequency)
    zeta = (inner * core.radius, outer * core.radius, outer * wire.radius)
    i0c, i1c, _, _ = _bessels(zeta[0])
    i0x, i1x, k0x, k1x = _bessels(zeta[1])
    i0y, i1y, k0y, k1y = _bessels(zeta[2])
    # undoes the scaling of K at r1 against I at r2
    shift = cmath.exp(zeta[1] + zeta[1].real - zeta[2] - zeta[2].real)
    ratio = inner * core.resistivity / (outer * wire.resistivity)
    q = ratio * i0c / i1c
    t = shift * (q * i1x - i0x) / (k0x + q * k1x)
    surface = outer * wire.resistivity / (2 * math.pi * wire.radius)
    z = surface * (i0y + t * k0y) / (i1y - t * k1y)
    p = ratio * i1c / i0c
    u = shift * (i1x - p * i0x) / (k1x + p * k0x)
    mu = wire.permeability * 2 / zeta[2] * (i1y - u * k1y) / (i0y + u * k0y)
    return complex(z), complex(mu)


def _bessels(zeta: complex) -> tuple[complex, complex, complex, complex]:
    """:math:`I_0`, :math:`I_1`, :math:`K_0` and :math:`K_1` at ``zeta``, scaled as SciPy's
    ``ive`` and ``kve`` scale them."""
    i0, i1 = complex(special.ive(0, zeta)), complex(special.ive(1, zeta))
    k0, k1 = complex(special.kve(0, zeta)), complex(special.kve(1, zeta))
    return i0, i1, k0, k1


def _kappa(resistivity: float, permeability: complex, frequency: float) -> complex:
    """A metal's propagation constant, in 1/m."""
    return cmath.sqrt(2j * math.pi * frequency * MU_0 * permeability / resistivity)
