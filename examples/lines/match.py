"""Match a branch to a catalog line

Fit the 60 Hz equivalent of a 230 kV branch with a minimum route length of 70 km.
The error is the largest relative difference in resistance, reactance or shunt
admittance.
"""

from openline import matching
from openline import units as u

resistance = u.ohms(4.2)
reactance = u.Reactance.of(u.ohms(27.5))
susceptance = u.Susceptance.of(u.siemens(300e-6))
conductance = u.siemens(0)

(best,) = matching.matches(
    resistance,
    reactance,
    susceptance,
    conductance,
    voltage=u.kv(230),
    distance=u.km(70),
    limit=1,
)
structure = best.line.structure.name
length_km = best.length.to(u.km)
error_percent = 100 * best.error

# Results: structure, length_km, error_percent
