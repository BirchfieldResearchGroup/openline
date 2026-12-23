"""Proposed material, purchased weights and supports for the marked parts."""

from dataclasses import replace
from itertools import pairwise

import numpy as np

from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.damper import STOCKBRIDGE_1_2
from openline.hardware import Clamp
from openline.materials import Concrete, Steel, StructuralSteel
from openline.structures._spatial import xyz
from openline.structures.connections import Connection, Inventory
from openline.structures.geometry import Point
from openline.structures.schedule import (
    AtJoint,
    Between,
    Component,
    OnMember,
    OnSpan,
    OnSupport,
    Owner,
    Prism,
    Revolution,
    Stay,
    Tube,
)
from openline.structures.sections import Pipe
from openline.structures.supports import Support, Wire


class FrameSteel(StructuralSteel):
    """Minimum strengths specified for the proposed angles."""

    name = "Proposed 350 MPa steel"
    yield_strength = u.mpa(350)
    ultimate_strength = u.mpa(450)


class PierConcrete(Concrete):
    name = "Proposed pier concrete"
    density = u.kg_per_m3(2400)


def _string(item: Component, support: Support) -> OnSupport:
    """Resolve a fitting's center along the installed pin-to-pin line."""
    shape = item.shapes[0]
    if isinstance(shape, Prism):
        points = (*shape.first, *shape.last)
    elif isinstance(shape, Tube):
        points = shape.path
    else:
        points = (shape.start, shape.end)
    center = np.mean([xyz(p) for p in points], axis=0)
    leg = int(center[0] > support.point.across.si)
    upper, lower = support.mounts[leg], support.pins[leg]
    assert isinstance(upper, Point)
    assert isinstance(lower, Point)
    delta = xyz(lower) - xyz(upper)
    fraction = float((center - xyz(upper)) @ delta / (delta @ delta))
    return OnSupport(leg=leg, fraction=min(1.0, max(0.0, fraction)))


def components(raw: Inventory, supports: tuple[Support, ...]) -> tuple[Component, ...]:
    """Use the drawing's unique joint assignments for plates, bolts and piers."""
    from openline.mechanical import mass

    items = raw.by_mark
    purchased = {"disc": u.kg(8.5), "clamp": u.kg(5), "damper weight": u.kg(2)}

    # Proposed assembly areas. Small fittings are included in the parent
    # allowance or frame drag. New drawing items require a decision here.
    areas = {
        "disc": 0.051,
        "bundle yoke": 1.25,
        "shield clamp": 0.20,
        "guard wire": 0.05,
        "damper clamp": 0.035,
    }
    included = {
        "bolt",
        "gusset",
        "armour rod",
        "step bolt",
        "splice plate",
        "clip plate",
        "ring filler",
        "wire stub",
        "clamp",
        "filler plate",
        "damper weight",
        "hanger channel",
        "adjustable link",
        "link pin",
        "grading ring arm",
        "ring arm",
        "yoke pin",
        "fork head plate",
        "damper cable",
        "guard arm",
        "guard plate",
        "waist plate",
        "hanger plate",
        "V-yoke plate",
        "shield bracket",
        "socket clevis",
        "clevis pin",
        "socket barrel",
        "ball",
        "ball eye",
        "shackle",
        "grading ring",
        "bundle shield ring",
        "drilled pier",
        "plan gusset",
        "bonding lead",
        "ground rod",
        "ground connector",
        "bonding plate",
        "yoke neck",
        "tip plate",
        "peak cap",
        "bracket pin",
    }

    def assign(item: Component) -> Component:
        item = replace(item, area=u.m2(0 if item.name in included else areas[item.name]))
        if item.owner is Owner.ARMOUR:
            item = replace(item, group="Armour")
        if item.owner is Owner.SHIELD and isinstance(item.fitting, Clamp):
            item = replace(item, fitting=Clamp(diameter=a475_hs.IN_1_2.diameter))
        if item.owner is Owner.DAMPER:
            item = replace(item, fitting=STOCKBRIDGE_1_2)
        if item.material is Steel:
            item = replace(item, material=StructuralSteel)
        if item.material is Concrete:
            return replace(item, material=PierConcrete)
        if item.name in purchased:
            item = replace(item, mass=purchased[item.name])
        if item.name == "guard wire":
            first = 1 + 2 * ((int(item.mark.split("-")[-1]) - 1) // 5)
            a, b = (items[f"guard-arm-{i}"].attachment for i in (first, first + 1))
            assert isinstance(a, OnMember)
            assert isinstance(b, OnMember)
            return replace(item, material=StructuralSteel, attachment=Between(a, b))
        if item.support is None:
            return item
        support = supports[item.support]
        if item.owner is Owner.CONDUCTOR:
            wire = a475_hs.IN_1_2 if support.wire is Wire.SHIELD else TERN
            (tube,) = item.shapes
            assert isinstance(tube, Tube)
            length = sum(p.distance(q) for p, q in pairwise(tube.path))
            return replace(item, attachment=OnSpan(), mass=u.kg(length * mass(wire).si))
        if support.wire is Wire.SHIELD and item.owner is Owner.TOWER:
            return replace(item, attachment=AtJoint(support.joints[0]))
        if item.owner is Owner.STRING:
            return replace(item, attachment=_string(item, support))
        return replace(item, attachment=OnSupport())

    return tuple(map(assign, raw.components))


def stays(joints: tuple[Connection, ...], supports: tuple[Support, ...]) -> tuple[Component, ...]:
    """Four insulated, pin-ended push-pull links at each phase."""
    core = Pipe(u.mm(210), u.mm(20))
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
            # Clearance envelope. The lower fitting tapers into the common yoke hub.
            length = u.m(anchor.distance(seat))
            shape = Revolution(
                seat,
                anchor,
                profile=(
                    (u.mm(0), u.mm(0)),
                    (u.mm(18), u.mm(700)),
                    (u.mm(45), u.mm(900)),
                    (housing, u.mm(900)),
                    (housing, length - u.mm(900)),
                    (u.mm(65), length - u.mm(900)),
                    (u.mm(65), length),
                    (u.mm(0), length),
                ),
            )
            result.append(
                Component(
                    mark=f"stay-{phase}-{i}",
                    name="insulated stay",
                    group="Stays",
                    owner=Owner.STRING,
                    support=n,
                    phase=phase,
                    shapes=(shape,),
                    mass=u.kg(260),
                    area=u.m2(2.5),
                    attachment=Stay(mark, u.kn_per_m(2000), core=core),
                )
            )
    return tuple(result)
