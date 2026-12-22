"""Generate a suspension tower

Set the working dimensions and section sizes explicitly. Regenerate the tower
when the waist, bridge or shield elevations change. The two towers share a
string and yoke selection, each with a new schedule and joint inventory.
This is a framing study. Section capacities and connection design are outside
the generated geometry.
"""

# %% Setup
from dataclasses import replace

from openline import drawing, mechanical
from openline import units as u
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V
from openline.structures import Ground, Tower
from openline.structures.lattice import Suspension
from openline.structures.schedule import EqualAngle

# %% Calculation
layout = Suspension(
    base=u.m(11.2),
    waist=u.m(22.5),
    waist_width=u.m(3.4),
    bridge=u.m(39.4),
    depth=u.m(2.6),
    breadth=u.m(2.3),
    width=u.m(36.51),
    fork_spacing=u.m(13.8),
    peak=u.m(47.4),
    shield_spacing=u.m(22),
    phase_spacing=u.m(13.716),
    v_angle=u.degrees(72),
    body_panels=6,
    fork_panels=4,
    hanger_drop=u.mm(200),
    shield_drop=u.mm(220),
)


def build(name: str, dimensions: Suspension) -> Tower[Ground]:
    return dimensions.build(
        name,
        insulator=SUSPENSION_765_35,
        yoke=SIX_381_V,
        chord=EqualAngle(u.mm(152), u.mm(16)),
        brace=EqualAngle(u.mm(76), u.mm(6.4)),
        density=u.kg_per_m3(7850),
        voltage=u.kv(765),
    )


standard = build("Standard", layout)
raised = replace(layout, waist=u.m(24), bridge=u.m(45), peak=u.m(53))
tall = build("Tall", raised)
standard_mass = mechanical.takeoff(standard).mass
tall_mass = mechanical.takeoff(tall).mass
lift = tall.phases[0].point.height - standard.phases[0].point.height

# Results: standard_mass, tall_mass, lift

# %% Plot
frame = drawing.isometric(tall)
