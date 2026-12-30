r"""Shunt admittance from external and earth potential coefficients.

Bare conductor surfaces are equipotential; there is no internal contribution.
"""

import math

import numpy as np
from numpy.typing import NDArray

from openline.electrical import _earth, _wires, layout
from openline.electrical.matrices import Phases, admittance_matrix
from openline.environment import Earth
from openline.lines import Line, Placed
from openline.units import (
    EPSILON_0,
    Admittance,
    Elastance,
    Frequency,
    PotentialCoefficient,
    Temperature,
)

__all__ = ["correction", "earth", "external"]


def admittance(line: Line, temperature: Temperature, frequency: Frequency) -> Phases[Admittance]:
    r"""Phase admittance matrix per unit length, ordered by circuit and phase.

    In the geometry of :func:`impedance`, with Wise's (1948) integral over the same earth,

    .. math::  P_{ik} = \frac{1}{2\pi\varepsilon_0}\left[\ln\frac{D_{ik}}{d_{ik}} + 2W_{ik}\right]

    .. math::  W_{ik} &= \int_0^\infty
                   \frac{e^{-(h_i+h_k)\xi}\cos x_{ik}\xi}{n^2\xi + \sqrt{\xi^2 + m^2}}\,d\xi \\
               n^2 &= \varepsilon_r - \frac{j}{\omega\varepsilon_0\rho}

    Bare wires have no internal term. Phases reduce as in :func:`impedance`:

    .. math::  \mathbf Y_\phi = j\omega\,\mathbf U^\mathsf T\mathbf P^{-1}\mathbf U

    At high frequencies the quasi-TEM model can give negative phase loss.
    We project the conductance onto the positive semidefinite cone at each
    frequency. :func:`correction` gives the added matrix in S/m. This
    enforces pointwise dissipation only. It does not establish broadband
    causality or extend the physical range of the earth model."""
    wires = layout.held(line, temperature)
    at = layout.geometry(line, wires, temperature)
    (rows,) = _admittances(at, earth=line.earth, frequency=frequency)
    return admittance_matrix(rows, line.labels)


def correction(line: Line, temperature: Temperature, frequency: Frequency) -> Phases[Admittance]:
    """Conductance added to the reduced Wise result, zero for a passive sample.

    Subtract this from the reported admittance to inspect the unmodified integral.
    """
    at = layout.geometry(line, layout.held(line, temperature), temperature)
    raw = _wise(at, earth=line.earth, frequency=frequency)
    return admittance_matrix(_loss(raw)[0].astype(complex), line.labels)


def _loss(y: NDArray[np.complex128]) -> NDArray[np.float64]:
    """Nearest symmetric PSD conductance in the Frobenius norm (Higham, 1988)."""
    g = y.real
    w, v = np.linalg.eigh((g + g.swapaxes(-1, -2)) / 2)
    delta: NDArray[np.float64] = (v * np.maximum(-w, 0)[:, None, :]) @ v.swapaxes(-1, -2)
    return delta


def _admittances(
    at: layout.Geometry, *, earth: Earth, frequency: Frequency
) -> NDArray[np.complex128]:
    y = _wise(at, earth=earth, frequency=frequency)
    y.real += _loss(y)
    return y


def _wise(at: layout.Geometry, *, earth: Earth, frequency: Frequency) -> NDArray[np.complex128]:
    """Phase admittance matrices per length, in S/m, one for each line of a geometry
    (``admittance``). The earth's corrections are integrated on shared panels, to a tolerance
    relative to the smallest external coefficient; across many lines, they are interpolated in
    each kind of pair's lift (``_earth.interpolated``)."""
    pairs = at.pairs
    outside = np.log(np.hypot(pairs.apart, pairs.above) / pairs.near) / (2 * math.pi * EPSILON_0)
    least = pairs.lowered.min(axis=0)
    shared = np.column_stack((pairs.held + least[pairs.kinds], pairs.apart))
    corrections = _earth.interpolated(
        lambda raised: _earth.potentials(
            shared,
            frequency.si,
            earth.resistivity.si,
            earth.relative_permittivity,
            float(outside.min()),
            raised,
            pairs.kinds,
        ),
        pairs.lowered - least,
        pairs.kinds,
    )
    p = (outside + corrections)[:, pairs.whole]
    found: NDArray[np.complex128] = 2j * math.pi * frequency.si * _wires.collected(p, at.groups)
    return found


def external(a: Placed, b: Placed) -> PotentialCoefficient:
    """Potential coefficient of two wires over a perfectly conducting earth: the logarithm term
    of ``admittance``."""
    near, image = layout.images(a, b)
    real = Elastance(math.log(image / near) / (2 * math.pi * EPSILON_0))
    return PotentialCoefficient(real, Elastance(0))


def earth(a: Placed, b: Placed, frequency: Frequency, earth: Earth) -> PotentialCoefficient:
    r"""Earth's correction to the potential coefficient of two wires: the :math:`W_{ik}` term of
    ``admittance``, zero at DC."""
    resistivity, permittivity = earth.resistivity.si, earth.relative_permittivity
    (value,) = _earth.potentials([_between(a, b)], frequency.si, resistivity, permittivity)
    return PotentialCoefficient(Elastance(float(value.real)), Elastance(float(value.imag)))


def _between(a: Placed, b: Placed) -> tuple[float, float]:
    """Sum of two wires' heights and their horizontal separation, in meters."""
    return a.point.height.si + b.point.height.si, abs(a.point.across.si - b.point.across.si)
