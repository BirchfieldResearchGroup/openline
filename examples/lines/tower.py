"""Find support heights

Find the lowest phase support above ground at each available tower datum height.
"""

from openline.catalog.structures.tower import BRACHIOSAURUS
from openline.structures.supports import Wire

heights = []
for datum in BRACHIOSAURUS.datum.heights:
    supports = BRACHIOSAURUS.at(datum)
    lowest = min(s.point.height for s in supports if s.wire is Wire.PHASE)
    heights.append((datum, lowest))

# Results: heights | Datum height | Lowest phase support
