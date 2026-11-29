"""Line impedance and admittance, current-wave propagation, and conductor resistance."""

import math
from collections.abc import Iterable
from itertools import pairwise

from openline.electrical.waves import Propagation, PropagationSweep
from openline.lines import Line
from openline.units import Frequency, Length, Temperature

from ._line import wires
from ._parameters import parameters
from ._propagation import calculate
from .series import (
    gmr,
    impedance,
    internal_impedance,
    resistance,
    resistivity,
    temperature_coefficient,
)
from .shunt import admittance

__all__ = [
    "admittance",
    "gmr",
    "impedance",
    "internal_impedance",
    "parameters",
    "propagation",
    "propagation_sweep",
    "resistance",
    "resistivity",
    "temperature_coefficient",
    "wires",
]


def propagation(
    line: Line, temperature: Temperature, frequency: Frequency, length: Length
) -> Propagation:
    r"""Forward current waves over ``length`` of a line at one frequency.

    With the phase matrices :math:`\mathbf Z_\phi` and :math:`\mathbf Y_\phi` of
    :func:`parameters` and the length :math:`\ell`,

    .. math::  \boldsymbol\Gamma &= \sqrt{\mathbf Y_\phi\mathbf Z_\phi} \\
               \mathbf H &= e^{-\ell\boldsymbol\Gamma} \\
               \mathbf Y_c &= \boldsymbol\Gamma^{-1}\mathbf Y_\phi

    so that forward phase currents and voltages satisfy
    :math:`\mathbf I(\ell) = \mathbf H\,\mathbf I(0)` and :math:`\mathbf I = \mathbf Y_c\mathbf V`.
    The length is independent of ``line.span``, which sets the sag."""
    return propagation_sweep(
        line, temperature=temperature, frequencies=(frequency,), length=length
    )[0]


def propagation_sweep(
    line: Line, temperature: Temperature, frequencies: Iterable[Frequency], length: Length
) -> PropagationSweep:
    """:func:`propagation` at each of ``frequencies``, positive and increasing, with each mode
    tracked from one frequency to the next by eigenvector overlap."""
    sampled = tuple(frequencies)
    if not sampled or any(not math.isfinite(f.si) or f.si <= 0 for f in sampled):
        raise ValueError("propagation requires positive, finite frequencies")
    if any(a.si >= b.si for a, b in pairwise(sampled)):
        raise ValueError("propagation frequencies must be strictly increasing")
    if not math.isfinite(length.si) or length.si < 0:
        raise ValueError("propagation length must be finite and nonnegative")
    return calculate(line, temperature=temperature, frequencies=sampled, length=length)
