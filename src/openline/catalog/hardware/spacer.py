"""Bundle spacers for overhead lines."""

import math

from openline.catalog._group import Group
from openline.catalog.conductors.astm.b232 import TERN
from openline.hardware import Bundle, Spacer
from openline.structures.geometry import Point
from openline.structures.schedule import Cylinder, Solid, Tube
from openline.units import kg, m, m2, mm


def _spacer(bundle: Bundle) -> tuple[Solid, ...]:
    offsets = bundle.offsets()
    radius = math.hypot(offsets[0][0].si, offsets[0][1].si)
    ring = 0.66 * radius
    path = tuple(
        Point(m(ring * math.cos(angle)), m(0), m(ring * math.sin(angle)))
        for angle in (math.tau * i / 48 for i in range(48))
    )
    shapes: list[Solid] = [Tube(path, (mm(17),) * len(path), True, "alu")]
    for x, z in offsets:
        root = Point(x * 0.62, m(0), z * 0.62)
        end = 1 - 0.020 / radius
        tip = Point(x * end, m(0), z * end)
        shapes.append(Tube((root, tip), (mm(20), mm(14)), False, "alu"))
        shapes.append(
            Cylinder(
                Point(x * 0.66, mm(-30), z * 0.66),
                Point(x * 0.66, mm(30), z * 0.66),
                radius=mm(30),
            )
        )
        shapes.append(
            Tube(
                tuple(Point(x, mm(y), z) for y in (-32, -24, 24, 32)),
                (mm(22), mm(27), mm(27), mm(22)),
                False,
                "alu",
            )
        )
    return tuple(shapes)


_SIX = Bundle(6, mm(381))
SIX_381 = Spacer(
    mass=kg(12), area=m2(0.10), conductor=TERN, diameter=mm(27), bundle=_SIX, shapes=_spacer(_SIX)
)

group = Group("hardware.spacer", Spacer, __file__, {"SIX_381": SIX_381})
