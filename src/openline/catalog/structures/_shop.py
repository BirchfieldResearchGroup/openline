"""Shop details shared by the catalog families. Draft in metres at working points."""

import math
from collections import defaultdict
from dataclasses import dataclass, field

from openline.hardware import Fitting
from openline.materials import Copper, Material, PierConcrete, StructuralSteel, Wood
from openline.structures.attachments import AtJoint
from openline.structures.components import Component, Owner
from openline.structures.connections import BoltGroup, Connection, Hole, Incidence, Inventory
from openline.structures.geometry import Point
from openline.structures.members import Role
from openline.structures.schedule import Piece, Schedule
from openline.structures.sections import EqualAngle, Pipe, Rectangle
from openline.structures.solids import Bolt, Cylinder, Prism, Solid, Tube
from openline.units import Angle, kg_per_m3, m, mm


def pt(x: float, y: float, z: float) -> Point:
    return Point(m(x), m(y), m(z))


def move(p: Point, x: float = 0, y: float = 0, z: float = 0) -> Point:
    return pt(p.across.si + x, p.along.si + y, p.height.si + z)


def rod(a: Point, b: Point, r: float) -> Cylinder:
    return Cylinder(a, b, radius=m(r))


def tube(path: tuple[Point, ...], r: float, *, closed: bool = False) -> Tube:
    return Tube(path, (m(r),) * len(path), closed, "round")


def ring(p: Point, r: float, wire: float) -> Tube:
    return tube(
        tuple(
            move(p, r * math.cos(i * math.tau / 32), r * math.sin(i * math.tau / 32))
            for i in range(32)
        ),
        wire,
        closed=True,
    )


def plate(p: Point, w: float, d: float, h: float, *, clip: float = 0) -> Prism:
    """Plate normal to the line with optional clipped corners."""
    a, b = w / 2, h / 2
    profile: tuple[tuple[float, float], ...] = ((-a, -b), (a, -b), (a, b), (-a, b))
    if clip:
        c = clip
        profile = (
            (-a + c, -b),
            (a - c, -b),
            (a, -b + c),
            (a, b - c),
            (a - c, b),
            (-a + c, b),
            (-a, b - c),
            (-a, -b + c),
        )
    return Prism(*(tuple(move(p, x, y, z) for x, z in profile) for y in (-d / 2, d / 2)))


def hexagon(p: Point, depth: float, r: float) -> Prism:
    return Prism(
        *(
            tuple(
                move(p, r * math.cos(i * math.pi / 3), y, r * math.sin(i * math.pi / 3))
                for i in range(6)
            )
            for y in (0, depth)
        )
    )


@dataclass
class Joint:
    mark: str
    point: Point
    members: list[Incidence] = field(default_factory=list)
    parts: list[str] = field(default_factory=list)
    groups: list[BoltGroup] = field(default_factory=list)
    holes: list[Hole] = field(default_factory=list)
    name: str = "panel joint"

    def connection(self) -> Connection:
        return Connection(
            mark=self.mark,
            name=self.name,
            point=self.point,
            members=tuple(self.members),
            parts=tuple(self.parts),
            bolt_groups=tuple(self.groups),
            holes=tuple(self.holes),
        )


class Shop:
    """Assign stable drawing marks, sharing only explicitly chosen joint datums."""

    def __init__(self) -> None:
        self.members: dict[tuple[str, type[Material]], list[Piece]] = defaultdict(list)
        self.parts: list[Component] = []
        self.joints: dict[Point, Joint] = {}
        self.count = 0
        self.labels: dict[int, str] = {}

    def joint(self, p: Point) -> Joint:
        if p not in self.joints:
            self.joints[p] = Joint(f"J{len(self.joints) + 1:04}", p)
        return self.joints[p]

    def member(
        self,
        group: str,
        a: Point,
        b: Point,
        role: Role,
        stock: EqualAngle | Rectangle | Pipe | tuple[float, float],
        material: type[Material] = StructuralSteel,
        *,
        start: Point | None = None,
        end: Point | None = None,
    ) -> Piece:
        self.count += 1
        mark = f"M{self.count:04}"
        if isinstance(stock, tuple):
            piece = Piece.tapered(a, b, mark=mark, role=role, bottom=m(stock[0]), top=m(stock[1]))
        else:
            piece = Piece.straight(
                a,
                b,
                mark=mark,
                role=role,
                section=stock,
                rotation=Angle(math.pi / 2 if isinstance(stock, Rectangle) else 0),
            )
        self.members[group, material].append(piece)
        self.joint(start or a).members.append(Incidence(mark, "start"))
        self.joint(end or b).members.append(Incidence(mark, "end"))
        return piece

    def part(
        self,
        j: Joint,
        group: str,
        name: str,
        *shapes: Solid,
        material: type[Material] = StructuralSteel,
        owner: Owner = Owner.TOWER,
        support: int | None = None,
        wire: int | None = None,
        fitting: Fitting | None = None,
    ) -> str:
        mark = f"C{len(self.parts) + 1:05}"
        part = Component(
            mark=mark,
            name=name,
            group=group,
            material=material,
            owner=owner,
            support=support,
            phase=self.labels.get(support) if support is not None else None,
            wire=wire,
            fitting=fitting,
            shapes=shapes,
            attachment=AtJoint(j.mark),
        )
        self.parts.append(part)
        if owner in (Owner.FOUNDATION, Owner.TOWER) and not isinstance(shapes[0], Bolt):
            j.parts.append(mark)
        return mark

    def splice(self, j: Joint, grip: float, *, heavy: bool = False) -> None:
        """Opposed clipped cheek plates, washers and threaded through bolts."""
        p = j.point
        w, h = (0.38, 0.46) if heavy else (0.205, 0.28)
        t = 0.014
        plates = tuple(
            self.part(
                j,
                "Gussets",
                "splice plate",
                plate(move(p, y=side * (grip - t / 2)), w, t, h, clip=0.045),
            )
            for side in (-1, 1)
        )
        bolts = []
        for x in (-0.103, 0.103) if heavy else (0.0,):
            for z in (-0.28 * h, 0.28 * h):
                a, b = (move(p, x, y, z) for y in (-grip, grip))
                fastener = self.part(
                    j,
                    "Fasteners",
                    "M22 through bolt",
                    Bolt(a, b, diameter=mm(22), pitch=mm(2.5)),
                    rod(a, move(a, y=-0.005), 0.028),
                    hexagon(move(a, y=-0.005), -0.016, 0.020),
                    rod(b, move(b, y=0.005), 0.028),
                    hexagon(move(b, y=0.005), 0.022, 0.020),
                    rod(move(b, y=0.027), move(b, y=0.039), 0.011),
                )
                bolts.append(fastener)
                for mark, start, end in (
                    (plates[0], a, move(a, y=t)),
                    (plates[1], move(b, y=-t), b),
                ):
                    j.holes.append(Hole(start, end, part=mark, bolt=fastener, diameter=mm(24)))
        j.groups.append(
            BoltGroup(members=tuple(i.member for i in j.members), parts=plates, bolts=tuple(bolts))
        )

    def footing(self, p: Point) -> None:
        j = self.joint(p)
        j.name = "anchor cage"
        self.part(
            j,
            "Footings",
            "cast pier and plinth",
            rod(move(p, z=-0.85), move(p, z=-0.11), 0.56),
            plate(move(p, z=-0.075), 0.81, 0.81, 0.09),
            owner=Owner.FOUNDATION,
            material=PierConcrete,
        )
        self.part(j, "Footings", "base plate", plate(move(p, z=-0.012), 0.72, 0.72, 0.036))
        for x in (-0.26, 0.26):
            for y in (-0.26, 0.26):
                q = move(p, x, y)
                self.part(
                    j,
                    "Anchors",
                    "anchor stud and locknuts",
                    rod(move(q, z=-0.47), move(q, z=0.137), 0.019),
                    rod(q, move(q, z=0.015), 0.054),
                    rod(move(q, z=0.015), move(q, z=0.095), 0.036),
                )
        self.part(
            j,
            "Grounding",
            "earth tail",
            tube(
                (
                    move(p, z=0.32),
                    move(p, 0.32, z=0.17),
                    move(p, 0.64, z=0.06),
                    move(p, 0.68, z=-0.74),
                ),
                0.012,
            ),
            material=Copper,
            owner=Owner.FOUNDATION,
        )

    def finish(self) -> Inventory:
        schedules = tuple(
            Schedule(
                group=group,
                material=material,
                density=kg_per_m3(590) if issubclass(material, Wood) else material.density,
                pieces=tuple(pieces),
            )
            for (group, material), pieces in self.members.items()
        )
        return Inventory(
            schedules=schedules,
            components=tuple(self.parts),
            connections=tuple(j.connection() for j in self.joints.values()),
        )
