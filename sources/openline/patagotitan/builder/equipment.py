"""Proposed material, purchased weights and supports for the marked parts."""

from dataclasses import replace
from itertools import pairwise

import numpy as np

from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.damper import STOCKBRIDGE_1_2
from openline.hardware import Clamp
from openline.materials import Concrete, PierConcrete, Steel, StructuralSteel
from openline.structures.attachments import (
    AtJoint,
    Between,
    OnMember,
    Stay,
    Terminal,
)
from openline.structures.components import Component, Owner
from openline.structures.connections import Connection, Inventory
from openline.structures.geometry import Point
from openline.structures.sections import Pipe
from openline.structures.solids import Revolution, Tube
from openline.structures.spatial import xyz
from openline.structures.supports import Support, Wire

from .design import read_design


def components(raw: Inventory, supports: tuple[Support, ...]) -> tuple[Component, ...]:
    """Apply the specified masses, guard attachments and bundle positions."""
    from openline.mechanical import mass

    items = raw.by_mark
    assigned: dict[str, Component] = {}
    for spec in read_design()["equipment"]:
        between = None
        if "between" in spec:
            a, b = (items[k].attachment for k in spec["between"])
            if not isinstance(a, OnMember) or not isinstance(b, OnMember):
                raise ValueError("guard wire needs two scheduled arm attachments")
            between = Between(a, b)
        for mark in spec["marks"]:
            if mark in assigned or mark not in items:
                raise ValueError(f"duplicate or unknown equipment mark {mark}")
            part = items[mark]
            if between is not None:
                part = replace(part, attachment=between, material=StructuralSteel)
            if "mass_kg" in spec:
                part = replace(part, mass=u.kg(spec["mass_kg"]))
            if "wire" in spec:
                if part.owner is not Owner.ARMOUR:
                    raise ValueError(f"{mark} is not an armour rod")
                part = replace(part, group="Armour", wire=spec["wire"])
            assigned[mark] = part

    def assign(item: Component) -> Component:
        if item.material is Steel:
            item = replace(item, material=StructuralSteel)
        elif item.material is Concrete:
            item = replace(item, material=PierConcrete)
        if item.owner is Owner.ARMOUR and item.wire is None:
            raise ValueError(f"missing wire position for {item.mark}")
        if item.owner is Owner.SHIELD and isinstance(item.fitting, Clamp):
            item = replace(item, fitting=Clamp(diameter=a475_hs.IN_1_2.diameter))
        if item.owner is Owner.DAMPER:
            item = replace(item, fitting=STOCKBRIDGE_1_2)
        if item.support is None or item.owner is Owner.ARMOUR:
            return item
        support = supports[item.support]
        if item.owner is Owner.CONDUCTOR:
            wire = a475_hs.IN_1_2 if support.wire is Wire.SHIELD else TERN
            (tube,) = item.shapes
            assert isinstance(tube, Tube)
            length = sum(p.distance(q) for p, q in pairwise(tube.path))
            return replace(item, mass=u.kg(length * mass(wire).si))
        if support.wire is Wire.SHIELD and item.owner is Owner.TOWER:
            return replace(item, attachment=AtJoint(support.joints[0]))
        return item

    return tuple(assign(assigned.get(mark, item)) for mark, item in items.items())


def _link(seat: Point, anchor: Point, housing: u.Length) -> tuple[Revolution, Tube, Tube, u.Length]:
    # The cast lower terminal returns to the line of thrust above the rings.
    # The reference axis still joins the bundle centre to the frame joint.
    length = u.m(anchor.distance(seat))
    lower, upper = u.mm(1860), u.mm(230)
    axis = (xyz(anchor) - xyz(seat)) / length.si
    sx, sy = np.sign(axis[:2])

    def at(x: float, y: float, z: float) -> Point:
        return Point(seat.across + u.mm(sx * x), seat.along + u.mm(sy * y), seat.height + u.mm(z))

    def station(d: float) -> Point:
        return Point(*(u.m(a) for a in xyz(seat) + axis * d))

    elbow = at(230, 500, 1300)
    neck = station(lower.si - 0.02)

    def taper(t: float) -> Point:
        return Point(*(u.m(v) for v in (1 - t) * xyz(elbow) + t * xyz(neck)))

    route = (
        at(105, 31, 824),
        at(105, 410, 824),
        at(130, 500, 940),
        elbow,
        taper(0.50),
        taper(0.75),
        taper(0.90),
        taper(0.97),
        neck,
        station(lower.si),
    )
    radii = tuple(u.mm(v) for v in (78, 90, 94, 94, 75, 61, 48, 36, 30, 30))
    terminal = Tube(route, radii, False, "galv_hw")
    # The top shoe seats on the horizontal leg of the bridge chord.
    bearing = Point(anchor.across, anchor.along - u.mm(sy * 2), anchor.height - u.mm(63.5))
    shoe = Tube(
        (
            station(length.si - upper.si),
            station(length.si - upper.si + 0.012),
            bearing.raised(-u.mm(35)),
            bearing,
        ),
        (u.mm(39),) * 4,
        False,
        "galv_hw",
    )
    shape = Revolution(
        seat,
        anchor,
        profile=(
            (u.mm(0), lower),
            (u.mm(30), lower),
            (housing, lower + u.mm(600)),
            (housing, length - u.mm(450)),
            (u.mm(55), length - upper),
            (u.mm(0), length - upper),
        ),
    )
    return shape, terminal, shoe, lower + upper


def stays(joints: tuple[Connection, ...], supports: tuple[Support, ...]) -> tuple[Component, ...]:
    """Four insulated, pin-ended push-pull links at each phase."""
    core = Pipe(u.mm(210), u.mm(20))
    # Proposed double-shear pin seats and continuous effective weld throats.
    details = (
        Terminal(path=1, pin=u.mm(50), bearing=u.mm(40), throat=u.mm(24)),
        Terminal(path=2, pin=u.mm(40), bearing=u.mm(32), throat=u.mm(18)),
    )
    radius = core.diameter / 2
    housing = radius + u.mm(15)
    points = {j.mark: j.point for j in joints}
    result = []
    for n, anchors in enumerate(
        ((555, 565, 560, 570), (433, 455, 437, 459), (515, 525, 520, 530)), 2
    ):
        phase = "ABC"[n - 2]
        seat = supports[n].point
        assert isinstance(seat, Point)
        for i, number in enumerate(anchors, 1):
            mark = f"J{number:04}"
            anchor = points[mark]
            shape, terminal, shoe, ends = _link(seat, anchor, housing)
            result.append(
                Component(
                    mark=f"stay-{phase}-{i}",
                    name="insulated stay",
                    group="Stays",
                    owner=Owner.STRING,
                    support=n,
                    phase=phase,
                    shapes=(shape, terminal, shoe),
                    mass=u.kg(465),
                    attachment=Stay(mark, core=core, terminals=ends, ends=details),
                )
            )
    return tuple(result)
