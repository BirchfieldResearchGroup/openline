"""Convert quantities

Read Drake's outside diameter in inches and its internal impedance in ohms per mile.
The designation gives nominal aluminum area. The total area includes the steel core.
"""

from openline import electrical
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE

designation = DRAKE.designation
diameter_inches = DRAKE.diameter.to(u.inch)
aluminum_area = DRAKE.outer.area
total_area = DRAKE.area

impedance = electrical.internal_impedance(DRAKE, u.celsius(75), u.hz(60))
ohms_per_mile = impedance.to(u.ohm_per_mi)

# Results: designation, diameter_inches, aluminum_area, total_area, ohms_per_mile
