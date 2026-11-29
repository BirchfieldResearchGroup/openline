"""Compare earth-return assumptions

Compare the series earth-return impedance for a wire 20 m above ground across soil
resistivities, relative permittivities, and frequencies.
"""

# %% Setup
from itertools import product

from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE
from openline.electrical import series
from openline.environment import Earth
from openline.lines import Placed
from openline.structures.geometry import Point

position = Point(u.m(0), u.m(0), u.m(20))
wire = Placed(DRAKE.diameter / 2, position)
frequencies = (60, 1000, 100_000, 1_000_000)

# %% Calculation
readings = []
for soil, permittivity in product((10, 100, 1000), (1, 10)):
    earth = Earth(u.ohm_m(soil), permittivity)
    for hertz in frequencies:
        frequency = u.hz(hertz)
        impedance = series.earth(wire, wire, frequency, earth)
        readings.append((earth.resistivity, permittivity, frequency, impedance))

# Results: readings | Soil resistivity | Relative permittivity | Frequency | Z earth
