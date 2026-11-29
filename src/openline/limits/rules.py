"""Published limits on conductor tension and ground clearance."""

import math

from openline.records import Record
from openline.units import Length, Temperature, Voltage, kv

__all__ = ["Clearance", "TensionLimit"]


class TensionLimit(Record, kw_only=False):
    """Maximum final unloaded tension as a fraction of rated strength:
    ``TensionLimit(0.25, celsius(15.5))``."""

    fraction: float
    """Fraction of rated strength."""
    temperature: Temperature
    """Conductor temperature the limit applies at."""

    def __post_init__(self) -> None:
        if not 0 < self.fraction <= 1:
            raise ValueError("a tension limit is a fraction of rated strength, above 0 and up to 1")


class Clearance(Record):
    """Minimum conductor height above ground, a basic height plus a height for each kilovolt
    to ground above a threshold."""

    temperature: Temperature
    """Conductor temperature at which sag is taken."""
    basic: Length
    """Clearance up to the threshold."""
    threshold: Voltage
    """Highest voltage to ground the basic clearance covers."""
    rise: Length
    """Clearance added for each kilovolt to ground above the threshold."""
    overvoltage: float
    """Highest operating voltage over nominal voltage."""

    def at(self, voltage: Voltage) -> Length:
        """Clearance of a line of a nominal voltage between phases."""
        to_ground = voltage * self.overvoltage / math.sqrt(3)
        above = max(to_ground.to(kv) - self.threshold.to(kv), 0.0)
        return self.basic + self.rise * above
