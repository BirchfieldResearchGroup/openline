"""Trace a load through a steel test frame

The attachment halfway along the beam makes a jump in shear. Each case
carries its own set of six simultaneous actions to the two fixed feet.
Dimensions and forces are illustrative. The calculations are elastic.
"""

# %% Setup
from openline import drawing, mechanical
from openline import units as u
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


# %% Calculation
def point(x: float, z: float) -> Point:
    return Point(u.m(x), u.m(0), u.m(z))


post = Pipe(u.mm(324), u.mm(13))
beam = Pipe(u.mm(273), u.mm(10))
a, b, c, d = point(-3, 0), point(-3, 8), point(3, 8), point(3, 0)
steel = Schedule(
    group="Portal",
    material=StructuralSteel,
    density=StructuralSteel.density,
    pieces=tuple(
        Piece.straight(
            start,
            end,
            mark=mark,
            section=section,
            role="chord",
            behavior=Behavior.FLEXURAL,
        )
        for mark, start, end, section in (
            ("L", a, b, post),
            ("B1", b, c, beam),
            ("R", d, c, post),
        )
    ),
)
fixed = Restraint(
    across=True,
    along=True,
    up=True,
    rotation_across=True,
    rotation_along=True,
    rotation_up=True,
)
rigid = Attachment.RIGID
joints = (
    Connection(
        mark="A",
        name="West foot",
        point=a,
        restraint=fixed,
        members=(Incidence("L", "start", attachment=rigid),),
    ),
    Connection(
        mark="B",
        name="West knee",
        point=b,
        members=(
            Incidence("L", "end", attachment=rigid),
            Incidence("B1", "start", attachment=rigid),
        ),
    ),
    Connection(
        mark="H",
        name="Attachment",
        point=point(0, 8),
        members=(Incidence("B1", "through", attachment=Attachment.PINNED),),
    ),
    Connection(
        mark="C",
        name="East knee",
        point=c,
        members=(
            Incidence("B1", "end", attachment=rigid),
            Incidence("R", "end", attachment=rigid),
        ),
    ),
    Connection(
        mark="D",
        name="East foot",
        point=d,
        restraint=fixed,
        members=(Incidence("R", "start", attachment=rigid),),
    ),
)
frame = Tower(
    name="Portal test",
    datum=Ground((u.m(0),)),
    supports=(),
    voltages=(),
    line_angles=(),
    bases=(),
    legs=(),
    body=(Body(construction=steel),),
    crossarms=(),
    peaks=(),
    head=(),
    inventory=Inventory(connections=joints),
)
dead = mechanical.LoadCase(name="Steel weight", loads=(mechanical.SelfWeight(),))


def pull(name: str, across: float, along: float) -> mechanical.Combination:
    action = mechanical.Load(
        joint="H", across=u.kn(across), along=u.kn(along), up=u.kn(-8)
    )
    case = mechanical.LoadCase(name=name, loads=(action,))
    return mechanical.Combination(name=name, cases=((1.0, dead), (1.0, case)))


cases = (
    dead,
    pull("Across +", 28, 0),
    pull("Across -", -28, 0),
    pull("Along +", 0, 12),
    pull("Along -", 0, -12),
    pull("Diagonal", 24, 8),
)
study = mechanical.study(frame, cases, order=2, divisions=8, steps=4)
results = study.envelope
critical = results.member("B1").moment_y.maximum
governing = results.response(critical.case)
peak = critical.value
uplift = -results.reaction("A").up.minimum.value
before = governing.member("B1").at(u.m(3), side="before").shear_y
after = governing.member("B1").at(u.m(3), side="after").shear_y

# Results: peak, uplift, before, after

# %% Plot
actions = drawing.member(governing, "B1")
foundation = drawing.foundation(results, "A")
motion = drawing.deformed(governing, scale=20)
