"""IEEE 738 sample

Compare Drake's steady and 15-minute ratings with the IEEE 738-2023 sample. The
calculation uses the standard's local solar time and OpenLine's conductor
resistance.
"""

# %% Setup
from datetime import datetime, timedelta

from openline import ratings
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE
from openline.conductors import Surface
from openline.environment import Atmosphere, Environment, Sun

sun = Sun(
    latitude=u.degrees(30),
    azimuth=u.degrees(90),
    when=datetime(2026, 6, 10, 11),
    atmosphere=Atmosphere.CLEAR,
)
weather = Environment(
    air=u.celsius(40),
    wind=u.m_per_s(0.61),
    wind_angle=u.degrees(90),
    sun=sun,
    elevation=u.m(0),
)
surface = Surface(emissivity=0.8, absorptivity=0.8)
frequency = u.hz(60)

# %% Calculation
steady = ratings.ampacity(DRAKE, weather, surface, u.celsius(100), frequency)
hot = ratings.temperature(DRAKE, weather, surface, u.amperes(1000), frequency)
emergency = ratings.ampacity(
    DRAKE,
    weather,
    surface,
    u.celsius(125),
    frequency,
    duration=timedelta(minutes=15),
    initial=u.celsius(100),
)

comparison = [
    ("Steady ampacity", steady, u.amperes(1025)),
    ("Temperature at 1000 A", hot, u.celsius(97.5)),
    ("15-minute ampacity", emergency, u.amperes(1312)),
]

# Results: comparison | Calculation | OpenLine | IEEE 738
