"""Suspension, dead-end, post and earth-wire assemblies for reference drawings."""

import math
from collections import Counter
from typing import Any

from openline.geometry.framing import between, point
from openline.hardware import Armour, Clamp, Ring
from openline.materials import Aluminum, Copper, Glass, Porcelain, StructuralSteel
from openline.structures import Structure
from openline.structures.components import Owner
from openline.structures.geometry import Point
from openline.structures.solids import Revolution, Solid
from openline.structures.spatial import basis, unit, xyz
from openline.structures.supports import Hold, Wire
from openline.units import m

from ._shop import Joint, Shop, move, plate, pt, rod, tube


def _string(
    shop: Shop, j: Joint, i: int, a: Point, b: Point, *, post: bool, jumper: bool, volts: float
) -> None:
    """Skirted units with metal caps, spindle, end clevises and grading rings."""
    length = a.distance(b)
    owner = Owner.TOWER if jumper else Owner.STRING
    radius = 0.084 if post else 0.132 if volts < 300000 else 0.167
    count = max(2, round((length - 0.23) / (0.081 if post else 0.157)))
    pitch = (length - 0.18) / count

    def at(d: float) -> Point:
        return between(a, b, d / length)

    profile = tuple(
        (m(r * radius), m(h * pitch))
        for r, h in (
            (0, 0),
            (0.32, 0),
            (0.43, 0.11),
            (0.48, 0.4),
            (1, 0.68),
            (1, 0.76),
            (0.91, 0.76),
            (0.89, 0.69),
            (0.73, 0.61),
            (0.71, 0.78),
            (0.64, 0.78),
            (0.62, 0.58),
            (0.37, 0.49),
            (0.32, 0.91),
            (0, 0.91),
        )
    )
    caps: list[Solid] = [rod(a, b, 0.023)]
    for k in range(count):
        start = 0.09 + k * pitch
        top = at(start)
        shop.part(
            j,
            "Insulators",
            "post shed" if post else "cap and pin disc",
            Revolution(top, at(start + pitch), profile=profile),
            material=Porcelain if post else Glass,
            owner=owner,
            support=i,
        )
        caps.append(rod(at(start - 0.1 * pitch), at(start + 0.16 * pitch), radius * 0.36))
    shop.part(j, "Sockets", "pins and sockets", *caps, owner=owner, support=i)
    for p in (a, b):
        shop.part(
            j,
            "Hardware",
            "clevis and cotter",
            *(plate(move(p, y=y), 0.086, 0.018, 0.15, clip=0.018) for y in (-0.037, 0.037)),
            rod(move(p, y=-0.07), move(p, y=0.07), 0.017),
            rod(move(p, y=-0.068, z=-0.028), move(p, y=-0.068, z=0.028), 0.004),
            owner=owner,
            support=i,
        )
    if volts >= 220000 and not post:
        for d in [0.26, length - 0.26] if volts >= 380000 else [length - 0.26]:
            center = at(d)
            # The ring and its three outriggers lie normal to the string.
            axes = basis(unit(xyz(b) - xyz(a)))
            hoop = tuple(
                pt(
                    *(
                        xyz(center)
                        + 0.35
                        * (
                            math.cos(t * math.tau / 36) * axes[:, 0]
                            + math.sin(t * math.tau / 36) * axes[:, 1]
                        )
                    )
                )
                for t in range(36)
            )
            shop.part(
                j,
                "Rings",
                "grading ring",
                tube(hoop, 0.026, closed=True),
                *(rod(at(d - 0.10), p, 0.012) for p in hoop[::12]),
                fitting=Ring(purpose="grading", tube_diameter=m(0.052)),
                material=Aluminum,
                owner=owner,
                support=i,
            )


def _wire(
    shop: Shop, j: Joint, i: int, p: Point, *, shield: bool, dead: int, high: bool, wire: int = 0
) -> None:
    """A short wire sample, keeper and armour either side of a suspension clamp."""
    r = 0.008 if shield else 0.016
    reach = 2.35 if high else 1.35
    owner = Owner.SHIELD if shield else Owner.YOKE
    stop = 0.32 if dead else 0.13
    shop.part(
        j,
        "Clamps",
        "compression sleeve" if dead else "saddle and keeper",
        rod(move(p, y=-stop), move(p, y=stop), r + 0.021),
        plate(move(p, z=0.045), 0.095, 0.165, 0.03),
        *(
            rod(move(p, x, y, -0.045), move(p, x, y, 0.077), 0.008)
            for x in (-0.036, 0.036)
            for y in (-0.052, 0.052)
        ),
        support=i,
        material=Aluminum,
        owner=owner,
        wire=wire,
        fitting=Clamp(diameter=m(2 * r)),
    )
    a, b = (-reach, 0.0) if dead < 0 else (0.0, reach) if dead else (-reach, reach)
    shop.part(
        j,
        "ShieldWires" if shield else "Conductors",
        "wire sample",
        rod(move(p, y=a), move(p, y=b), r),
        owner=Owner.CONDUCTOR,
        wire=wire,
        support=i,
        material=StructuralSteel if shield else Aluminum,
    )
    if not dead:
        rods = []
        for k in range(8):
            path = []
            for n in range(33):
                t = math.tau * (k / 8 + n / 16)
                path.append(
                    move(p, (r + 0.002) * math.cos(t), (n - 16) * 0.035, (r + 0.002) * math.sin(t))
                )
            rods.append(tube(tuple(path), 0.0025))
        shop.part(
            j,
            "Armour",
            "helical armour",
            *rods,
            support=i,
            owner=Owner.ARMOUR,
            material=Aluminum,
            wire=wire,
            fitting=Armour(diameter=m(2 * r), rod_diameter=m(0.005)),
        )
    if shield or high:
        for side in [dead] if dead else [-1, 1]:
            c = move(p, y=side * 0.84)
            q = move(c, z=-0.125)
            shop.part(
                j,
                "Dampers",
                "twin mass damper",
                rod(c, q, 0.018),
                rod(move(q, y=-0.23), move(q, y=0.23), 0.009),
                *(rod(move(q, y=t * 0.146), move(q, y=t * 0.26), 0.052) for t in (-1, 1)),
                owner=Owner.DAMPER,
                wire=wire,
                support=i,
            )


def equip(shop: Shop, s: Structure[Any], mounts: dict[Point, Joint]) -> None:
    counts: Counter[int | None] = Counter()
    multiple = len({at.circuit for at in s.phases}) > 1
    for i, support in enumerate(s.supports):
        if support.wire is Wire.PHASE:
            n = counts[support.circuit]
            counts[support.circuit] += 1
            prefix = f"{support.circuit}." if multiple else ""
            shop.labels[i] = prefix + chr(ord("A") + n)
        p = point(support.point)
        j = mounts[point((support.mounts or (support.point,))[0])]
        volts = (
            max((v.si for v in s.rated(support.circuit) if v.si), default=138000.0)
            if support.wire is not Wire.SHIELD
            else 0.0
        )
        high = volts >= 220000
        if support.wire is Wire.SHIELD:
            _wire(shop, j, i, p, shield=True, dead=0, high=False)
            shop.part(
                j,
                "Grounding",
                "shield bond",
                tube(
                    (
                        move(p, y=0.09),
                        move(p, 0.21, 0.21, -0.08),
                        move(p, 0.18, 0.14, -0.24),
                        move(p, z=-0.15),
                    ),
                    0.009,
                ),
                support=i,
                material=Copper,
            )
            continue
        post = support.hold in (Hold.POST, Hold.PIN)
        jumper = support.wire is Wire.JUMPER
        for side in (-1, 1) if support.hold is Hold.STRAIN else (0,):
            length = max(0.78, min(6.6, volts / 92000 + 0.21))
            if support.mounts:
                legs = [
                    (point(a), point(b)) for a, b in zip(support.mounts, support.pins, strict=True)
                ]
                center = p
            elif post:
                legs = [(j.point, p)]
                center = p
            else:
                center = move(p, y=side * length, z=0 if side else -length)
                legs = [(p, center)]
            for a, b in legs:
                anchor = j if post else mounts[a]
                _string(shop, anchor, i, a, b, post=post, jumper=jumper, volts=volts)
            if jumper:
                shop.part(
                    j,
                    "Jumpers",
                    "jumper saddle",
                    rod(move(p, y=-0.1), move(p, y=0.1), 0.044),
                    support=i,
                )
                continue
            if high:
                shop.part(
                    j,
                    "Yokes",
                    "twin suspension link",
                    plate(move(center, z=-0.13), 0.54, 0.04, 0.23, clip=0.05),
                    *(
                        rod(move(center, x, z=-0.16), move(center, x, z=-0.33), 0.023)
                        for x in (-0.2, 0.2)
                    ),
                    support=i,
                    owner=Owner.YOKE,
                )
            for wire, x in enumerate((-0.20, 0.20) if high else (0.0,)):
                _wire(
                    shop,
                    j,
                    i,
                    move(center, x, z=-0.33 if high else 0.0),
                    shield=False,
                    dead=side,
                    wire=wire,
                    high=high,
                )
