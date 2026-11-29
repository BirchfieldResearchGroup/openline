r"""Steady and transient solutions of IEEE 738's heat balance: Joule and solar heat against
convection and radiation."""

import math
from datetime import timedelta

from openline.environment import Environment
from openline.records import Missing
from openline.units import Current, HeatFlux, PowerPerLength, Temperature, amperes, celsius, w_per_m

from ._ieee738 import STEP, Rated, convection, flux, radiation

__all__ = ["cooling", "held_current", "held_temperature", "reached_current", "reached_temperature"]

HOTTEST = 500.0  # °C: the highest temperature a steady state is looked for at


def held_current(rated: Rated, temperature: Temperature, environment: Environment) -> Current:
    r"""The steady current that holds the conductor at ``temperature``:

    .. math::  I = \sqrt{\frac{q_c(T) + q_r(T) - q_s}{R(T)}}"""
    spare = cooling(rated, temperature, environment).si
    if spare <= 0:
        raise ValueError(f"the sun alone holds the conductor above {temperature}")
    return amperes(math.sqrt(spare / rated.resistance(temperature).si))


def held_temperature(rated: Rated, current: Current, environment: Environment) -> Temperature:
    """The steady temperature at ``current``, by bisection to within 0.01 °C."""

    def excess(degrees: float) -> float:
        held = celsius(degrees)
        heat = current.si**2 * rated.resistance(held).si
        return cooling(rated, held, environment).si - heat

    low, high = environment.air.to(celsius), HOTTEST
    if excess(high) < 0:
        raise ValueError(f"{current} holds the conductor above {HOTTEST:g} °C")
    while high - low > 0.01:
        middle = (low + high) / 2
        low, high = (middle, high) if excess(middle) < 0 else (low, middle)
    return celsius((low + high) / 2)


def reached_temperature(
    rated: Rated,
    current: Current,
    environment: Environment,
    initial: Temperature,
    duration: timedelta,
) -> Temperature:
    r"""The temperature after ``duration`` at ``current`` from ``initial``, stepped through time
    no more than ``STEP`` at once, with :math:`C` the heat capacity per length:

    .. math::  T(t + \Delta t) = T(t) + \frac{\Delta t}{C}\Bigl[I^2R\bigl(T(t)\bigr) + q_s
               - q_c\bigl(T(t)\bigr) - q_r\bigl(T(t)\bigr)\Bigr]"""
    if rated.heat_capacity is None:
        raise Missing("a transient rating takes the conductor's heat capacity")
    if duration <= timedelta(0):
        raise ValueError("a transient rating takes a positive duration")
    seconds = duration.total_seconds()
    steps = max(1, math.ceil(seconds / STEP.total_seconds()))
    degrees = initial.to(celsius)
    for _ in range(steps):
        held = celsius(degrees)
        heat = current.si**2 * rated.resistance(held).si
        net = heat - cooling(rated, held, environment).si
        degrees += net / rated.heat_capacity.si * seconds / steps
    return celsius(degrees)


def reached_current(
    rated: Rated,
    temperature: Temperature,
    environment: Environment,
    initial: Temperature,
    duration: timedelta,
) -> Current:
    """The current that reaches ``temperature`` after ``duration`` from ``initial``, by
    bisection to within 0.1 A."""
    if temperature <= initial:
        raise ValueError(f"the conductor is already at {initial}, not below {temperature}")

    def reached(amps: float) -> Temperature:
        return reached_temperature(rated, amperes(amps), environment, initial, duration)

    low, high = 0.0, held_current(rated, temperature, environment).si
    while reached(high) < temperature:
        low, high = high, 2 * high
    while high - low > 0.1:
        middle = (low + high) / 2
        low, high = (middle, high) if reached(middle) < temperature else (low, middle)
    return amperes((low + high) / 2)


def cooling(rated: Rated, temperature: Temperature, environment: Environment) -> PowerPerLength:
    """Net cooling per length: convection and radiation less the solar heat absorbed."""
    sun = environment.sun
    incident = sun if isinstance(sun, HeatFlux) else flux(sun, environment.elevation)
    solar = w_per_m(rated.surface.absorptivity * incident.si * rated.diameter.si)
    convected = convection(rated, temperature, environment)
    return convected + radiation(rated, temperature, environment) - solar
