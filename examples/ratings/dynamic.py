"""Temperature during an overload

Follow Drake through a 1200 A overload, a wind drop, and recovery at 600 A.
Each minute starts at the temperature reached the minute before.
"""

# %% Setup
from dataclasses import replace
from datetime import timedelta

import matplotlib.pyplot as plt

from openline import ratings
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE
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
calm = replace(weather, wind=u.m_per_s(0.2))
minute = timedelta(minutes=1)

# %% Calculation
schedule = (
    [(900, weather)] * 60
    + [(1200, weather)] * 20
    + [(1200, calm)] * 20
    + [(600, weather)] * 60
)
initial = ratings.temperature(DRAKE, weather, surface, u.amperes(900), frequency)
temperatures = [initial]
for amps, air in schedule:
    temperature = ratings.temperature(
        DRAKE,
        air,
        surface,
        u.amperes(amps),
        frequency,
        duration=minute,
        initial=temperatures[-1],
    )
    temperatures.append(temperature)

peak = max(temperatures)
final = temperatures[-1]

# Results: peak, final

# %% Plot
plt.style.use("openline.gallery")
fig, (load, wind, temp) = plt.subplots(
    3,
    sharex=True,
    height_ratios=(1, 1, 2),
    figsize=(7.2, 5),
    num="Overload response",
)
currents = [amps for amps, _ in schedule]
wind_speeds = [air.wind.to(u.m_per_s) for _, air in schedule]
load.stairs(currents, baseline=None)
wind.stairs(wind_speeds, baseline=None)
temp.plot([t.to(u.celsius) for t in temperatures])

load.set(ylabel="Current (A)", yticks=sorted(set(currents)))
wind.set(ylabel="Wind (m/s)", yticks=sorted(set(wind_speeds)))
temp.set(xlabel="Time (min)", ylabel="Temperature (°C)", xlim=(0, len(schedule)))
plt.show()
