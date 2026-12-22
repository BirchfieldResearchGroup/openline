"""Raise a suspension tower

Raise the waist, bridge and peaks. How much steel does the taller tower take?
Study the steel alone with rigid panel joints and pinned foundations.
"""

# %% Setup
from dataclasses import replace

from openline import drawing, mechanical
from openline import units as u
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V
from openline.materials import StructuralSteel
from openline.structures import Ground, Tower
from openline.structures.connections import Attachment, Restraint
from openline.structures.lattice import Suspension
from openline.structures.members import Behavior
from openline.structures.sections import EqualAngle

# %% Calculation
layout = Suspension(
    base_width=u.m(11.2),
    waist=u.m(22.5),
    waist_width=u.m(3.4),
    bridge=u.m(39.4),
    bridge_span=u.m(36.51),
    bridge_depth=u.m(2.6),
    bridge_width=u.m(2.3),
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
        material=StructuralSteel,
        behavior=Behavior.FLEXURAL,
        attachment=Attachment.RIGID,
        restraint=Restraint(across=True, along=True, up=True),
        voltage=u.kv(765),
    )


standard = build("Standard", layout)
raised = replace(layout, waist=u.m(24), bridge=u.m(45), peak=u.m(53))
tall = build("Tall", raised)
standard_mass = mechanical.takeoff(standard).mass
tall_mass = mechanical.takeoff(tall).mass
lift = tall.phases[0].point.height - standard.phases[0].point.height

# Results: standard_mass, tall_mass, lift

dead = mechanical.LoadCase(name="Steel weight", loads=(mechanical.SelfWeight(),))
response = mechanical.analyze(standard, dead, divisions=4)
base = response.reaction("J0001").up
# An elastic factor below one flags instability under this idealization.
stability = mechanical.buckling(response, count=4)
factor = stability.factors[0]

# Results: base, factor


# %% Plot
frame = drawing.isometric(tall)
forces = drawing.axial(response)
shape = drawing.buckling(stability)
