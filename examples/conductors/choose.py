"""Select by resistance

Find the smallest 26/7 ASTM B232 conductor below 0.078 Ω/km DC at 20 °C.
"""

from openline import catalog, electrical
from openline import units as u
from openline.conductors.astm import B232

limit = u.ohm_per_km(0.078)
temperature, dc = u.celsius(20), u.hz(0)
candidates = []
for conductor in catalog.of(B232):
    if conductor.wire_counts != (26, 7):
        continue
    if electrical.resistance(conductor, temperature, dc) < limit:
        candidates.append(conductor)

smallest = min(candidates, key=lambda conductor: conductor.area, default=None)
selection = smallest.title if smallest else "No matching conductor"

# Results: selection
