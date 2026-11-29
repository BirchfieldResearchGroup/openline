"""Compare bundle counts

Compare surge impedance and loading for one to four Drake conductors per phase
at 380 kV. The bundled conductors are spaced 0.4 m apart on the west circuit of
an unshielded tower.
"""

# %% Setup
from cmath import sqrt

from openline import electrical
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE
from openline.catalog.structures.tower import BRACHIOSAURUS
from openline.environment import Earth
from openline.hardware import Bundle, Yoke
from openline.lines import Circuit, Line, Strung
from openline.structures.supports import Hold

tower = BRACHIOSAURUS
west, _ = tower.circuits
voltage = u.kv(380)
stringing = Strung(u.kn(25), u.celsius(15))
temperature, frequency = u.celsius(75), u.hz(60)
earth = Earth(u.ohm_m(100), 10)

# %% Calculation
readings = []
for count in (1, 2, 3, 4):
    yoke = None
    if count > 1:
        bundle = Bundle(count, u.m(0.4))
        yoke = Yoke(bundle=bundle, hold=Hold.SUSPENSION, strings=2, drop=u.m(0.2))

    circuit = Circuit.uniform(DRAKE, west, stringing, yoke=yoke, voltage=voltage)
    line = Line(
        structure=tower,
        height=u.m(32),
        span=u.m(400),
        circuits=(circuit,),
        shields=(),
        earth=earth,
    )
    positive = electrical.parameters(line, temperature, frequency).positive
    z = positive.impedance.to(u.ohm_per_m)
    y = positive.admittance.to(u.s_per_m)
    surge_ohms = abs(sqrt(z / y))
    loading_mw = voltage.to(u.kv) ** 2 / surge_ohms
    readings.append((count, positive.impedance, surge_ohms, loading_mw))

# Results: readings | Wires/phase | Positive impedance | Surge (Ω) | SIL (MW)
