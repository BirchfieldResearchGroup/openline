"""Coupling between circuits

Compare mutual impedance between the west and east circuits on a 380 kV tower.
Each phase carries two Drake conductors at 25 kN per conductor.
"""

# %% Setup
from openline import electrical
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE, TURKEY
from openline.catalog.hardware.yoke import Y2VS050S1845
from openline.catalog.structures.tower import BRACHIOSAURUS
from openline.environment import Earth
from openline.lines import Circuit, Line, Shield, Strung

tower = BRACHIOSAURUS
west, east = tower.circuits
stringing = Strung(u.kn(25), u.celsius(15))
shield_stringing = Strung(u.kn(8), u.celsius(15))
circuits = tuple(
    Circuit.uniform(DRAKE, supports, stringing, name=name, yoke=Y2VS050S1845)
    for name, supports in (("west", west), ("east", east))
)
line = Line(
    structure=tower,
    height=u.m(32),
    span=u.m(400),
    circuits=circuits,
    shields=Shield.each(TURKEY, tower.shields, shield_stringing),
    earth=Earth(u.ohm_m(100), 10),
)

# %% Calculation
parameters = electrical.parameters(line, u.celsius(75), u.hz(60))
mutual = parameters.impedance.block(rows="west", columns="east")
phase_a_mutual = mutual["west.A", "east.A"]
zero_sequence_mutual = parameters.sequence().impedance["west.0", "east.0"]

# Results: phase_a_mutual, zero_sequence_mutual
