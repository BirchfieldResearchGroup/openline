"""Resistance at operating temperature

Calculate Drake's 60 Hz resistance at four conductor temperatures.
"""

from openline import electrical
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE

frequency = u.hz(60)
readings = []
for degrees in (20, 50, 75, 100):
    temperature = u.celsius(degrees)
    resistance = electrical.resistance(DRAKE, temperature, frequency)
    readings.append((temperature, resistance))

# Results: readings | Temperature | AC resistance
