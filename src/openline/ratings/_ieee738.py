"""IEEE Std 738-2023: the heat balance's terms, solar heat, resistance, and time step.

Solar flux follows the position and atmosphere model in 4.4.5. Resistance is linear between
the two temperatures nearest that it is given at (4.4.6, equation 33)."""

import math
from datetime import timedelta
from itertools import pairwise

from openline.conductors import Surface
from openline.environment import Atmosphere, Environment, Sun
from openline.records import Record
from openline.units import (
    HeatCapacityPerLength,
    HeatFlux,
    Length,
    PowerPerLength,
    ResistancePerLength,
    Temperature,
    celsius,
    w_per_m,
    w_per_m2,
)

__all__ = ["STEP", "Rated", "convection", "flux", "radiation"]

STEP = timedelta(seconds=10)  # transient steps shall be 10 s or less (4.2.1)

SUN = {
    Atmosphere.CLEAR: (
        -42.2391, 63.8044, -1.9220, 3.46921e-2, -3.61118e-4, 1.94318e-6, -4.07608e-9
    ),
    Atmosphere.INDUSTRIAL: (
        53.1821, 14.2110, 6.6138e-1, -3.1658e-2, 5.4654e-4, -4.3446e-6, 1.3236e-8
    ),
}  # fmt: skip
"""The coefficients, from the sun's altitude in degrees, of the heat flux it gives at sea level,
in clear air (table 4) and in industrial air (table 5), which is less conservative, for
engineering judgment (4.4.5.5)."""


class Rated(Record):
    """A conductor as IEEE 738 takes it: from the catalog (``ratings._rated``), or as a document
    states it."""

    diameter: Length
    """Outside diameter."""
    resistances: tuple[tuple[Temperature, ResistancePerLength], ...]
    """AC resistance at two temperatures or more, from the coldest up."""
    surface: Surface
    """Emissivity and solar absorptivity."""
    heat_capacity: HeatCapacityPerLength | None = None
    """Heat capacity per length; only a transient rating takes it."""

    def __post_init__(self) -> None:
        temperatures = [at for at, _ in self.resistances]
        if len(temperatures) < 2 or any(a >= b for a, b in pairwise(temperatures)):
            raise ValueError("resistances run from the coldest of two temperatures or more up")

    def resistance(self, temperature: Temperature) -> ResistancePerLength:
        """AC resistance at a temperature by equation 33: linear between the nearest two
        given, and beyond the end ones."""
        degrees = temperature.to(celsius)
        inner = [at.to(celsius) for at, _ in self.resistances[1:-1]]
        index = sum(degrees > at for at in inner)
        (low, cold), (high, hot) = self.resistances[index : index + 2]
        share = (degrees - low.to(celsius)) / (high.to(celsius) - low.to(celsius))
        return cold + (hot - cold) * share


def convection(rated: Rated, temperature: Temperature, environment: Environment) -> PowerPerLength:
    """Convective heat loss per length, the largest of forced and natural (4.4.3); negative
    below air temperature."""
    surface, air = temperature.to(celsius), environment.air.to(celsius)
    rise = abs(surface - air)
    film = (surface + air) / 2
    height = environment.elevation.si
    density = (1.293 - 1.525e-4 * height + 6.379e-9 * height**2) / (1 + 0.00367 * film)
    viscosity = 1.458e-6 * (film + 273) ** 1.5 / (film + 383.4)
    conductivity = 2.424e-2 + 7.477e-5 * film - 4.407e-9 * film**2
    diameter = rated.diameter.si
    reynolds = diameter * density * environment.wind.si / viscosity
    phi = environment.wind_angle.si
    direction = 1.194 - math.cos(phi) + 0.194 * math.cos(2 * phi) + 0.368 * math.sin(2 * phi)
    low = direction * (1.01 + 1.35 * reynolds**0.52) * conductivity * rise
    high = direction * 0.754 * reynolds**0.6 * conductivity * rise
    natural = 3.645 * density**0.5 * diameter**0.75 * rise**1.25
    return w_per_m(math.copysign(max(low, high, natural), surface - air))


def radiation(rated: Rated, temperature: Temperature, environment: Environment) -> PowerPerLength:
    """Net radiative heat loss per length to surroundings at air temperature (4.4.4)."""
    hot = (temperature.to(celsius) + 273) / 100
    cold = (environment.air.to(celsius) + 273) / 100
    emissivity = rated.surface.emissivity
    return w_per_m(17.8 * rated.diameter.si * emissivity * (hot**4 - cold**4))


def flux(sun: Sun, elevation: Length) -> HeatFlux:
    """Solar heat flux on the conductor from the sun's position, the air and the elevation
    (4.4.5); zero at night."""
    lat = sun.latitude.si
    day = sun.when.timetuple().tm_yday
    declination = math.radians(23.45 * math.sin(math.radians((284 + day) / 365 * 360)))
    hours = sun.when.hour + sun.when.minute / 60 + sun.when.second / 3600
    hour = math.radians(15 * (hours - 12))
    altitude = math.asin(
        math.cos(lat) * math.cos(declination) * math.cos(hour)
        + math.sin(lat) * math.sin(declination)
    )
    if altitude <= 0:
        return w_per_m2(0)
    chi = math.sin(hour) / (math.sin(lat) * math.cos(hour) - math.cos(lat) * math.tan(declination))
    afternoon, behind = hour >= 0, chi < 0
    constant = 180.0 * (afternoon + behind)  # table 3's solar azimuth constant: 0, 180 or 360
    solar_azimuth = math.radians(constant + math.degrees(math.atan(chi)))
    incidence = math.acos(math.cos(altitude) * math.cos(solar_azimuth - sun.azimuth.si))
    degrees = math.degrees(altitude)
    found = sum(c * degrees**power for power, c in enumerate(SUN[sun.atmosphere]))
    height = elevation.si
    found *= 1 + 1.148e-4 * height - 1.108e-8 * height**2
    return w_per_m2(max(found, 0.0) * math.sin(incidence))
