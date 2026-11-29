"""Frequency, resistance, and GMR

Compare Drake's AC/DC resistance ratio and geometric mean radius at 75 °C.
"""

from openline import electrical
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE

temperature = u.celsius(75)
dc = electrical.resistance(DRAKE, temperature, u.hz(0))

readings = []
for hertz in (10, 60, 1_000, 10_000, 100_000, 1_000_000):
    frequency = u.hz(hertz)
    ac = electrical.resistance(DRAKE, temperature, frequency)
    gmr = electrical.gmr(DRAKE, temperature, frequency)
    readings.append((frequency, ac / dc, gmr))

# Results: readings | Frequency | AC/DC resistance | GMR
