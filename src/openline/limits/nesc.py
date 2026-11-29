"""National Electrical Safety Code limits, quoted from the USBR Transmission Line Design
Manual (1980)."""

from openline.limits.rules import Clearance, TensionLimit
from openline.units import celsius, kv, mm

# USBR Transmission Line Design Manual, p. 27: "Both the NESC and California codes recommend
# that conductors and overhead ground wires be strung at tensions such that the final unloaded
# tension at 15.5 °C (60 °F) will not exceed 25 percent of the ultimate strength".
FINAL_UNLOADED = TensionLimit(0.25, celsius(15.5))

# USBR Transmission Line Design Manual, pp. 34-35, quoting NESC (1977), Rule 232: 232.A, a
# basic clearance of 6706 mm "in heavy loading area where equipment operating height is less
# than 4.3 m"; 232.B.1.a, "plus 10.2 mm (0.4 in) for each kilovolt above 50 kV" to ground, at
# "5 percent overvoltage"; 232.B.2.c(3), the sag of a line operating "below 49 °C". Below an
# elevation of 1005.8 m, which 232.B.1.b leaves without an increase.
GROUND = Clearance(
    temperature=celsius(49),
    basic=mm(6706),
    threshold=kv(50),
    rise=mm(10.2),
    overvoltage=1.05,
)
