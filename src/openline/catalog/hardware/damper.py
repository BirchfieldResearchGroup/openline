"""Vibration dampers for individual wires."""

from openline.catalog._group import Group
from openline.catalog.conductors.astm import a475_hs
from openline.hardware import Damper
from openline.structures.geometry import Point
from openline.structures.schedule import Prism, Revolution, Solid, Tube
from openline.units import kg, m2, mm


def _stockbridge() -> tuple[Solid, ...]:
    # The wire passes through the origin along the second axis.
    corners = tuple(
        Point(mm(x), mm(y), mm(-85))
        for x, y in ((16, -22.5), (16, 22.5), (-16, 22.5), (-16, -22.5))
    )
    clamp = Prism(corners, tuple(p.raised(mm(100)) for p in corners))
    cable = Tube(
        tuple(
            Point(mm(0), mm(y), mm(-85 - sag))
            for y, sag in ((-210, 0), (-100, 6), (0, 0), (100, 6), (210, 0))
        ),
        (mm(6),) * 5,
        False,
        "galv_hw",
    )
    profile = tuple(
        (mm(r), mm(z)) for r, z in ((0, -50), (20, -50), (27, -35), (27, 45), (20, 55), (0, 55))
    )
    weights = tuple(
        Revolution(
            Point(mm(0), mm(sign * 215), mm(-85)),
            Point(mm(0), mm(sign * 270), mm(-85)),
            profile=profile,
        )
        for sign in (-1, 1)
    )
    return clamp, cable, *weights


STOCKBRIDGE_11_5 = Damper(mass=kg(4.762), area=m2(0.035), diameter=mm(11.5), shapes=_stockbridge())

# Proposed half-inch clamp on the same body and messenger.
STOCKBRIDGE_1_2 = Damper(
    diameter=a475_hs.IN_1_2.diameter,
    conductor=a475_hs.IN_1_2,
    shapes=_stockbridge(),
    mass=kg(4.762),
    area=m2(0.035),
)

group = Group(
    "hardware.damper",
    Damper,
    __file__,
    {"STOCKBRIDGE_11_5": STOCKBRIDGE_11_5, "STOCKBRIDGE_1_2": STOCKBRIDGE_1_2},
)
