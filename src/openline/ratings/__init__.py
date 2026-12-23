"""Conductor thermal ratings and structural limits."""

from datetime import timedelta
from functools import lru_cache

from openline.conductors import Conductor, Surface
from openline.electrical import internal_impedance
from openline.environment import Environment
from openline.records import Missing
from openline.units import Current, Frequency, Temperature, celsius, j_per_m_k

from ..mechanical import masses
from . import _heat
from ._ieee738 import Rated
from ._structural import Rating, structural

__all__ = ["Rating", "ampacity", "structural", "temperature"]


def ampacity(
    conductor: Conductor,
    environment: Environment,
    surface: Surface,
    temperature: Temperature,
    frequency: Frequency,
    *,
    duration: timedelta | None = None,
    initial: Temperature | None = None,
) -> Current:
    """Current that brings the conductor to ``temperature``, in steady state or after
    ``duration`` from ``initial``. The inverse of :func:`temperature`."""
    rated, start = _rated(conductor, frequency, surface), _start(duration, initial)
    if duration is None or start is None:
        return _heat.held_current(rated, temperature, environment)
    return _heat.reached_current(rated, temperature, environment, start, duration)


def temperature(
    conductor: Conductor,
    environment: Environment,
    surface: Surface,
    current: Current,
    frequency: Frequency,
    *,
    duration: timedelta | None = None,
    initial: Temperature | None = None,
) -> Temperature:
    r"""Conductor temperature at ``current``, in steady state or after ``duration`` from
    ``initial``.

    The conductor follows IEEE 738-2023's heat balance per unit length,

    .. math::  C\,\frac{dT}{dt} = I^2R(T) + q_s - q_c(T) - q_r(T)

    with :math:`R(T)` the AC resistance at ``frequency``, linear between 25, 75 and 200 °C, and
    :math:`C` the heat capacity per unit length. Solar heat :math:`q_s`, convection
    :math:`q_c` and radiation :math:`q_r` follow from ``environment`` and ``surface``."""
    rated, start = _rated(conductor, frequency, surface), _start(duration, initial)
    if duration is None or start is None:
        return _heat.held_temperature(rated, current, environment)
    return _heat.reached_temperature(rated, current, environment, start, duration)


def _start(duration: timedelta | None, initial: Temperature | None) -> Temperature | None:
    """The temperature a rating over ``duration`` starts from; none for a steady rating."""
    if (duration is None) != (initial is None):
        raise TypeError("a rating over a duration takes an initial temperature, and only it does")
    return initial


@lru_cache(maxsize=4096)
def _rated(conductor: Conductor, frequency: Frequency, surface: Surface) -> Rated:
    """A conductor as IEEE 738 takes it: its AC resistance at 25 °C, 75 °C and 200 °C, and its
    heat capacity per unit length, the sum of each strand's mass times its specific heat
    (equation 34), or none where a metal's specific heat is not given."""
    resistances = tuple(
        (at, internal_impedance(conductor, temperature=at, frequency=frequency).resistance)
        for at in (celsius(25), celsius(75), celsius(200))
    )
    try:
        parts = zip(masses(conductor), conductor.strands, strict=True)
        capacity = j_per_m_k(sum(m.si * strand.material.specific_heat.si for m, strand in parts))
    except Missing:
        capacity = None
    return Rated(
        diameter=conductor.diameter,
        resistances=resistances,
        surface=surface,
        heat_capacity=capacity,
    )
