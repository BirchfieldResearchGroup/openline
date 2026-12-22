"""Check a space truss by hand

Six identical angles form a regular tetrahedron. Joint A restrains all
translations, B can move across the line and C can slide in the base plane.
A downward load P at D puts P/sqrt(6) in compression in each leg. The three
ties carry one third that force in tension. Virtual work gives a downward
movement of 5PL/(9EA) for edge length L, modulus E and section area A.

The force and displacement limits are illustrative values for this test.
"""

# %% Setup
from math import sqrt

from openline import drawing, mechanical, reporting
from openline import units as u
from openline.limits import axial, foundations, serviceability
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
from openline.structures.schedule import AxialCapacity, Piece, Schedule
from openline.structures.sections import EqualAngle

# %% Calculation
edge = u.m(6)
height = edge * sqrt(2 / 3)
points = {
    "A": Point(u.m(0), u.m(0), u.m(0)),
    "B": Point(edge, u.m(0), u.m(0)),
    "C": Point(edge / 2, edge * sqrt(3) / 2, u.m(0)),
    "D": Point(edge / 2, edge * sqrt(3) / 6, height),
}
feet = {
    "A": Restraint(across=True, along=True, up=True),
    "B": Restraint(along=True, up=True),
    "C": Restraint(up=True),
}
section = EqualAngle(u.mm(100), u.mm(10))
bar = AxialCapacity(tension=u.kn(60), compression=u.kn(40))
pin = AxialCapacity(tension=u.kn(35), compression=u.kn(35))
edges = ("AB", "BC", "AC", "AD", "BD", "CD")
steel = Schedule(
    group="Truss",
    material=StructuralSteel,
    density=StructuralSteel.density,
    pieces=tuple(
        Piece.straight(
            points[mark[0]],
            points[mark[1]],
            mark=mark,
            role="chord" if mark.endswith("D") else "brace",
            section=section,
            behavior=Behavior.AXIAL,
            capacity=bar,
        )
        for mark in edges
    ),
)
joints = tuple(
    Connection(
        mark=joint,
        name="Foot" if joint in feet else "Apex",
        point=point,
        restraint=feet.get(joint),
        members=tuple(
            Incidence(
                mark,
                "start" if mark[0] == joint else "end",
                attachment=Attachment.PINNED,
                capacity=pin,
            )
            for mark in edges
            if joint in mark
        ),
    )
    for joint, point in points.items()
)
tower = Tower(
    name="Space truss",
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
vertical = mechanical.Load(joint="D", up=u.kn(-60))
lateral = mechanical.Load(joint="D", across=u.kn(15))
cases = (
    mechanical.LoadCase(name="Vertical", loads=(vertical,)),
    mechanical.LoadCase(name="Lateral", loads=(lateral,)),
    mechanical.LoadCase(name="Steel weight", loads=(mechanical.SelfWeight(),)),
)
study = mechanical.study(tower, cases)
response = study.response("Vertical")
leg = response.member("AD").axial
tie = response.member("AB").axial
drop = -response.displacement("D").up
stiffness = steel.material.modulus.si * section.area.si
by_hand = edge * (-5 * vertical.up.si / (9 * stiffness))

# Results: leg, tie, drop, by_hand

strength = axial.check(study)
motion_limits = serviceability.check(
    study, joints=(serviceability.Joint(mark="D", vertical=u.mm(1)),)
)
footings = tuple(
    foundations.Footing(
        joint=mark, compression=u.kn(50), uplift=u.kn(25), sliding=u.kn(20)
    )
    for mark in feet
)
soil = foundations.check(study, basis=footings)

# %% Plot
forces = drawing.axial(response)
motion = drawing.deformed(response, scale=500)
loading = drawing.loads(response)
report = reporting.structural(
    study,
    strength,
    motion_limits,
    soil,
    basis="Illustrative pin joint and footing limits",
    assumptions=("Each case acts alone. The supports are ideal restraints.",),
    drawings=(loading, forces, motion),
)
# report.save("truss.pdf")
