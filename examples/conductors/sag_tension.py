"""Sag and tension as temperature changes

Calculate midspan sag and horizontal tension for Drake in a 300 m level span.
The stringing tension includes creep.
"""

from openline import mechanical
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE
from openline.lines import Strung

span = u.m(300)
stringing = Strung(u.kn(28), u.celsius(15))

readings = []
for degrees in (-20, 15, 75, 100, 150):
    temperature = u.celsius(degrees)
    sag = mechanical.sag(DRAKE, stringing, span, temperature)
    tension = mechanical.tension(DRAKE, stringing, span, temperature)
    readings.append((temperature, sag, tension))

# Results: readings | Temperature | Midspan sag | Horizontal tension
