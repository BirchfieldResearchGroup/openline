"""Compare candidate sizes

Compare ampacity and 60 Hz resistance for three 26/7 ASTM B232 conductors at 100 °C.
"""

# %% Setup
from openline import electrical, ratings
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE, GROSBEAK, STARLING
from openline.conductors import Surface
from openline.environment import Environment

weather = Environment(
    air=u.celsius(40),
    wind=u.m_per_s(0.61),
    wind_angle=u.degrees(90),
    sun=u.w_per_m2(1000),
    elevation=u.m(0),
)
surface = Surface(emissivity=0.8, absorptivity=0.8)
frequency = u.hz(60)
temperature = u.celsius(100)

# %% Calculation
readings = []
for conductor in (GROSBEAK, STARLING, DRAKE):
    ampacity = ratings.ampacity(conductor, weather, surface, temperature, frequency)
    resistance = electrical.resistance(conductor, temperature, frequency)
    readings.append((conductor.title, ampacity, resistance))

# Results: readings | Conductor | Ampacity | AC resistance
