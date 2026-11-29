"""Temperature, sag, and impedance

Compare midspan sag and phase-A self impedance as a 300 m Drake span warms.
"""

# %% Setup
from openline import electrical, mechanical
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE, TURKEY
from openline.catalog.hardware.disc_string import TM_1A_230_12
from openline.catalog.structures.frame import TRICERATOPS
from openline.environment import Earth
from openline.lines import Circuit, Line, Shield, Strung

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
frequency = u.hz(60)

# %% Calculation
readings = []
for degrees in (15, 75, 150):
    temperature = u.celsius(degrees)
    sag = mechanical.sag(DRAKE, stringing, line.span, temperature)
    impedance = electrical.impedance(line, temperature, frequency)
    readings.append((temperature, sag, impedance["main.A", "main.A"]))

# Results: readings | Temperature | Midspan sag | Phase A self impedance
