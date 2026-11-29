"""Ampacity, temperature, and sag

Find Drake's ampacity at 100 °C, then its temperature and midspan sag at 1000 A.
"""

# %% Setup
from openline import mechanical, ratings
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE
from openline.conductors import Surface
from openline.environment import Environment
from openline.lines import Strung

weather = Environment(
    air=u.celsius(40),
    wind=u.m_per_s(0.61),
    wind_angle=u.degrees(90),
    sun=u.w_per_m2(1000),
    elevation=u.m(0),
)
surface = Surface(emissivity=0.8, absorptivity=0.8)
frequency = u.hz(60)
span = u.m(300)
stringing = Strung(u.kn(28), u.celsius(15))

# %% Calculation
ampacity = ratings.ampacity(DRAKE, weather, surface, u.celsius(100), frequency)
temperature = ratings.temperature(
    DRAKE, weather, surface, u.amperes(1000), frequency
)
midspan_sag = mechanical.sag(DRAKE, stringing, span, temperature)

# Results: ampacity, temperature, midspan_sag
