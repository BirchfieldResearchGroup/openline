"""Build a line and read its sequence impedance

Build a 230 kV Drake line on a Triceratops H-frame. The 22 m height sets its datum.
Read the phase-A self impedance and the positive- and zero-sequence values at 60 Hz.
"""

# %% Setup
from openline import electrical
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE, TURKEY
from openline.catalog.hardware.disc_string import TM_1A_230_12
from openline.catalog.structures.frame import TRICERATOPS
from openline.environment import Earth
from openline.lines import Circuit, Line, Shield, Strung

# %% Calculation
stringing = Strung(u.kn(28), u.celsius(15))
shield_stringing = Strung(u.kn(8), u.celsius(15))
circuit = Circuit.uniform(
    DRAKE, TRICERATOPS.phases, stringing, insulator=TM_1A_230_12, voltage=u.kv(230)
)
shields = Shield.each(TURKEY, TRICERATOPS.shields, shield_stringing)
line = Line(
    structure=TRICERATOPS,
    height=u.m(22),
    span=u.m(300),
    circuits=(circuit,),
    shields=shields,
    earth=Earth(u.ohm_m(100), 10),
)

parameters = electrical.parameters(line, u.celsius(50), u.hz(60))
phase_a = parameters.impedance["main.A", "main.A"]
positive_sequence = parameters.positive.impedance
zero_sequence = parameters.zero.impedance
positive_admittance = parameters.positive.admittance

# Results: phase_a, positive_sequence, zero_sequence, positive_admittance
