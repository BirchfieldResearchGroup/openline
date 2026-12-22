"""Follow a moving conductor clamp

Two spans meet at a steel mast. Wind and ice act on the mast and the
conductors. See how the clamp follows the mast tip and swings beneath it.
The dimensions, weather and equipment weight are illustrative.
"""

# %% Setup
from dataclasses import replace

from openline import drawing, mechanical
from openline import units as u
from openline.catalog.conductors.astm.b232 import TERN
from openline.environment import Earth
from openline.hardware import InsulatorString
from openline.lines import Circuit, Line, Strung
from openline.materials import StructuralSteel
from openline.structures import Ground, Tower
from openline.structures.connections import (
    Attachment,
    Connection,
    Incidence,
    Inventory,
    Restraint,
)
from openline.structures.geometry import Point
from openline.structures.members import Behavior
from openline.structures.panels import Body
from openline.structures.schedule import Piece, Schedule
from openline.structures.sections import Pipe
from openline.structures.supports import Hold, Support, Wire

# %% Calculation
base = Point(u.m(0), u.m(0), u.m(0))
tip = base.raised(u.m(12))
post = Piece.straight(
    base,
    tip,
    mark="M",
    role="chord",
    section=Pipe(u.mm(406), u.mm(14)),
    behavior=Behavior.FLEXURAL,
)
steel = Schedule(
    group="Mast",
    material=StructuralSteel,
    density=StructuralSteel.density,
    pieces=(post,),
)
foot = Connection(
    mark="A",
    name="Foot",
    point=base,
    restraint=Restraint(
        across=True,
        along=True,
        up=True,
        rotation_across=True,
        rotation_along=True,
        rotation_up=True,
    ),
    members=(Incidence("M", "start", attachment=Attachment.RIGID),),
)
pin = Connection(
    mark="B",
    name="Pin",
    point=tip,
    members=(Incidence("M", "end", attachment=Attachment.RIGID),),
)
support = Support(Wire.PHASE, tip, Hold.SUSPENSION, joints=("B",))
mast = Tower(
    name="Suspension mast",
    datum=Ground((u.m(0),)),
    supports=(support,),
    voltages=(),
    line_angles=(),
    bases=(),
    legs=(),
    body=(Body(construction=steel),),
    crossarms=(),
    peaks=(),
    head=(),
    inventory=Inventory(connections=(foot, pin)),
)
circuit = Circuit.uniform(
    TERN,
    mast.phases,
    Strung(u.kn(17.7), u.celsius(15)),
    insulator=InsulatorString(hold=Hold.SUSPENSION, design_length=u.m(2)),
)
line = Line(
    structure=mast,
    height=u.m(0),
    span=u.m(300),
    circuits=(circuit,),
    shields=(),
    earth=Earth(u.ohm_m(100), 10),
)
wind = mechanical.Wind(
    speed=u.m_per_s(15), direction=u.degrees(90), density=u.kg_per_m3(1.2), drag=1.1
)
ice = mechanical.Ice(thickness=u.mm(6), density=u.kg_per_m3(900))
back = mechanical.SpanLoad(
    line, "end", u.celsius(-5), bearing=u.degrees(-2), wind=wind, ice=ice
)
ahead = replace(
    back,
    line=replace(line, span=u.m(270)),
    end="start",
    bearing=u.degrees(2),
    rise=u.m(5),
)
case = mechanical.LoadCase(
    name="Iced turn",
    loads=(
        mechanical.SelfWeight(),
        wind,
        ice,
        back,
        ahead,
        mechanical.Equipment(support, up=u.n(-700)),
    ),
)
response = mechanical.analyze(mast, case, order=2, divisions=8, steps=4)
string = response.support(support)
swing = string.swing
tension = string.tensions[0]
pin_shift = response.displacement("B").across
clamp_shift = string.position.across
base_moment = response.reaction("A").moment_along

# Results: swing, tension, pin_shift, clamp_shift, base_moment

# %% Plot
motion = drawing.deformed(response, scale=10)
actions = drawing.member(response, "M")
hardware = drawing.swing(response)
