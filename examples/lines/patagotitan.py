"""Build a 765 kV line on Patagotitan

Inspect the steel schedule and calculate midspan clearance for a 426.72 m span.
The drawing specifies the wire weights, diameters and horizontal tensions.
For the electrical calculation, use catalog Tern and a half-inch A475 shield wire.
The shield selection, 15 °C stringing temperature and 100 ohm meter earth are
illustrative inputs to that calculation.
"""

# %% Setup
from openline import electrical, mechanical
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V
from openline.catalog.structures.tower import PATAGOTITAN
from openline.environment import Earth
from openline.lines import Circuit, Line, Shield, Strung
from openline.structures.schedule import Bolt

# %% Calculation
tower = PATAGOTITAN
angles = sum(len(s.pieces) for s in tower.schedules)
angle_mass = sum((s.mass for s in tower.schedules), u.kg(0))
bolts = sum(isinstance(item.shape, Bolt) for item in tower.details)

# Results: angles, angle_mass, bolts

span = u.m(426.72)
phase_tension = u.kn(17.7)
shield_tension = u.kn(9.5)
phase_sag = mechanical.catenary(u.n_per_m(13.07), phase_tension, span)
shield_sag = mechanical.catenary(u.n_per_m(3.90), shield_tension, span)
lowest = min(
    point.height
    for support in tower.phases
    for point in support.held(SUSPENSION_765_35, SIX_381_V)
)
clearance = lowest - phase_sag - u.mm(27) / 2

# Results: phase_sag, shield_sag, clearance

temperature = u.celsius(15)
circuit = Circuit.uniform(
    TERN,
    tower.phases,
    Strung(phase_tension, temperature),
    insulator=SUSPENSION_765_35,
    yoke=SIX_381_V,
    voltage=u.kv(765),
    spacers=tuple(
        u.m(x)
        for x in (36.576, 85.344, 158.496, 207.264, 280.416, 329.184, 402.336)
    ),
)
shields = Shield.each(
    a475_hs.IN_1_2,
    tower.shields,
    Strung(shield_tension, temperature),
    dampers=(u.m(0.95), u.m(1.75), span - u.m(1.75), span - u.m(0.95)),
)
line = Line(
    structure=tower,
    height=u.m(0),
    span=span,
    circuits=(circuit,),
    shields=shields,
    earth=Earth(u.ohm_m(100), 10),
)
wire_count = len(electrical.wires(line, temperature))
positive_sequence = electrical.parameters(
    line, temperature, u.hz(60)
).positive.impedance

# Results: wire_count, positive_sequence
