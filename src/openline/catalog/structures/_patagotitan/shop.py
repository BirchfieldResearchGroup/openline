"""Proposed field connections and shop welds, dimensioned on the installed flats."""

import json
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass, replace

import numpy as np

from openline import units as u
from openline.structures._spatial import Array, basis, unit, xyz
from openline.structures.connections import BoltGroup, Connection, Incidence, Inventory, Weld
from openline.structures.geometry import Point
from openline.structures.schedule import Bolt, Component, Cylinder, Owner, Piece, Prism, Tube
from openline.structures.sections import EqualAngle

from .equipment import FrameSteel
from .steelwork import Detail, details, table


def _point(v: Array) -> Point:
    return Point(*map(u.m, v))


def _prism(face: Array, offset: Array) -> Prism:
    return Prism(tuple(map(_point, face)), tuple(map(_point, face + offset)))


def _bolt(mark: str, start: Array, end: Array, d: float) -> Component:
    axis = unit(end - start)
    frame = basis(axis)[:, :2]

    def end_piece(at: Array, sides: int, r: float, length: float) -> Prism:
        angles = np.arange(sides) * (2 * np.pi / sides)
        polygon = np.column_stack((np.cos(angles), np.sin(angles)))
        return _prism(at + d * r * (polygon @ frame.T), length * d * axis)

    return Component(
        mark=mark,
        group="Bolts",
        name="bolt",
        material=FrameSteel,
        area=u.m2(0),
        shapes=(
            Bolt(_point(start), _point(end), diameter=u.m(d)),
            end_piece(start, 6, 0.89, -0.70),
            end_piece(end, 6, 0.89, 0.95),
            end_piece(end + 0.95 * d * axis, 5, 0.50, 0.40),
        ),
    )


class _Flat:
    """Heel at the working station, with the first axis pointing into the piece."""

    def __init__(self, j: Connection, i: Incidence, p: Piece):
        assert isinstance(p.section, EqualAngle)
        assert isinstance(p.solid, Prism)
        self.b, self.t = p.section.leg.si, p.section.thickness.si
        first, last = p.solid.first, p.solid.last
        if i.at == "end":
            first, last = last, first
        axis = unit(xyz(last[0]) - xyz(first[0]))
        origin = xyz(p.centroid(j.station(p)))
        a = xyz(first[0])
        self.h = a + axis * ((origin - a) @ axis)
        self.x = axis
        self.low = max(float((xyz(q) - self.h) @ axis) for q in first)
        self.high = min(float((xyz(q) - self.h) @ axis) for q in last)

        def leg(n: int) -> Array:
            v = xyz(first[n]) - a
            return unit(v - axis * (axis @ v))

        self.y, self.z = leg(1), leg(-1)

    def shop(
        self, used: list[tuple[float, float, int]], station: float, end: bool
    ) -> tuple[Weld, ...]:
        """Two longitudinal seams per leg, stopped short of oblique end cuts."""
        length = min(max(0.12, 1.7 * self.b), 0.44 * (self.high - self.low))
        start = max(self.low + 0.004, min(-length / 2, self.high - length - 0.004))
        throat = u.m(min(0.012, self.t * 0.6))
        lo = station - start - length if end else station + start
        hi = lo + length
        # Give neighboring diaphragms separate runs where their projections overlap.
        occupied = {lane for a, b, lane in used if a < hi and b > lo}
        lane = next(n for n in range(len(used) + 1) if n not in occupied)
        used.append((lo, hi, lane))
        shift = lane * 1.6 * throat.si
        if self.b - 1.5 * self.t - 2 * shift < 1.5 * throat.si:
            raise ValueError(f"insufficient flat width for the weld runs {lane} {self.b} {self.t}")
        return tuple(
            Weld(_point(q), _point(q + length * self.x), throat=throat)
            for leg in (self.y, self.z)
            for gauge in (self.t + shift, self.b - self.t / 2 - shift)
            for q in (self.h + self.x * start + leg * gauge,)
        )


class _Parts(dict[str, Component]):
    serial: int = 0

    def next_bolt(self) -> str:
        self.serial += 1
        return f"bolt-{self.serial}"


def _splice(j: Connection, face: _Flat, parts: _Parts) -> tuple[BoltGroup, ...]:
    """Double cover plates on each leg. Stagger the two flats by half a pitch."""
    groups = []
    for side, (leg, normal) in enumerate(((face.y, face.z), (face.z, face.y))):
        names = j.parts[2 * side : 2 * side + 2]
        for name, lo, hi in zip(names, (-0.016, face.t), (0.0, face.t + 0.016), strict=True):
            # Clear the sleeve bore outside and the other cover inside.
            a = 0.020 if lo < 0 else 0.043
            corners = np.array(
                [
                    face.h + x * face.x + g * leg + lo * normal
                    for x, g in ((-0.610, a), (0.610, a), (0.610, 0.203), (-0.610, 0.203))
                ]
            )
            parts[name] = replace(parts[name], shapes=(_prism(corners, (hi - lo) * normal),))
        for sign, i in zip((1, -1), j.members, strict=True):
            bolts = []
            for row in range(4):
                for gauge in (0.080, 0.155):
                    q = face.h + sign * (0.240 + side * 0.045 + row * 0.090) * face.x + gauge * leg
                    name = parts.next_bolt()
                    parts[name] = _bolt(
                        name, q + (face.t + 0.016) * normal, q - 0.016 * normal, 0.024
                    )
                    bolts.append(name)
            groups.append(BoltGroup(bolts=tuple(bolts), members=(i.member,), parts=names))
    return tuple(groups)


@dataclass(frozen=True)
class _Cleat:
    diameter: float
    first: float
    outside: bool
    root: float


def _cleat(j: Connection, i: Incidence, f: _Flat, size: _Cleat, parts: _Parts) -> BoltGroup:
    """Fitted outside angle, bolted on both flats and shop joined to the diaphragm."""
    b = f.b
    t = max(0.008, f.t)
    d, start = size.diameter, size.first
    if start - size.root < 2 * d - 1e-9:
        raise ValueError(f"short root margin at {j.mark} on {i.member}")
    pitch = 3.5 * d
    end = start + 2 * pitch + 2 * d
    name = f"cleat-{j.mark}-{i.member}"
    outline = ((-t, -t), (b, -t), (b, 0), (0, 0), (0, b), (-t, b))
    root = size.root
    corners = np.array([f.h + root * f.x + g * f.y + s * f.z for g, s in outline])
    parts[name] = Component(
        mark=name,
        name="angle cleat",
        group="Gussets",
        material=FrameSteel,
        shapes=(_prism(corners, (end - root) * f.x),),
        area=u.m2(2 * t * (end - root)),
    )
    bolts = []
    for row in range(3):
        for leg, normal in ((f.y, f.z), (f.z, f.y)):
            q = f.h + (start + row * pitch) * f.x + 0.60 * b * leg
            key = parts.next_bolt()
            # At the two center hangers, place the nut inside the angle
            # to keep the projecting tail away from the hanger channels.
            a, b_face = q + f.t * normal, q - t * normal
            if size.outside:
                a, b_face = b_face, a
            parts[key] = _bolt(key, a, b_face, d)
            bolts.append(key)
    return BoltGroup(bolts=tuple(bolts), members=(i.member,), parts=(name,))


def _bond(j: Connection, face: _Flat, parts: _Parts) -> BoltGroup:
    """Seat the ground lug above the first gusset and route its lead to the elbow."""
    lead, _, _, plate = j.parts
    item = parts[plate]
    corners = np.array(
        [
            face.h + 0.10 * face.y + v * face.y + w * face.x
            for v, w in ((-0.045, -0.045), (0.045, -0.045), (0.045, 0.045), (-0.045, 0.045))
        ]
    )
    parts[plate] = replace(item, shapes=(_prism(corners, -0.006 * face.z),))
    (wire,) = parts[lead].shapes
    assert isinstance(wire, Tube)
    start = face.h + 0.10 * face.y - 0.006 * face.z
    n = next(k for k, p in enumerate(wire.path) if abs(p.along.si) > 5.60)
    # Start normal to the lug so the whole termination bears on its face.
    wire = replace(
        wire,
        path=(_point(start), _point(start - 0.050 * face.z), *wire.path[n:]),
        radii=(wire.radii[0], wire.radii[0], *wire.radii[n:]),
    )
    parts[lead] = replace(parts[lead], shapes=(wire,))
    bolts = []
    for a, b in ((-0.022, 0.016), (0.022, 0.016), (0, -0.022)):
        q = start + a * face.y + b * face.x
        key = parts.next_bolt()
        parts[key] = replace(
            _bolt(key, q, q + (face.t + 0.006) * face.z, 0.012), owner=Owner.FOUNDATION
        )
        bolts.append(key)
    return BoltGroup(bolts=tuple(bolts), members=(j.members[0].member,), parts=(plate,))


def _ring(part: Component, face: _Flat) -> tuple[Weld, ...]:
    """Effective segments around the fitted spacer at the contact face."""
    (ring,) = part.shapes
    assert isinstance(ring, Cylinder)
    axis = unit(xyz(ring.end) - xyz(ring.start))
    center = min((xyz(ring.start), xyz(ring.end)), key=lambda v: abs(float((v - face.h) @ axis)))
    angle = np.arange(12) * (2 * np.pi / 12)
    vertices = (
        center
        + ring.radius.si * np.column_stack((np.cos(angle), np.sin(angle))) @ basis(axis)[:, :2].T
    )
    return tuple(
        Weld(_point(q), _point(vertices[n - 1]), throat=u.mm(4)) for n, q in enumerate(vertices)
    )


def _fork_head(
    j: Connection, pieces: Mapping[str, Piece], parts: _Parts, incidences: list[Incidence]
) -> list[Incidence]:
    # Two effective shear strips, one on each cheek.
    thickness = u.mm(20)
    area = u.m2(2 * u.mm(120).si * thickness.si)
    incidences = [
        replace(end, brace=replace(end.brace, force=None, shear_area=area)) if end.brace else end
        for end in incidences
    ]
    # Seat the outer cheek on the sloping fork face. Stop at the
    # bridge soffit so the return lands at the chord heel.
    fork = next(end for end in j.members if end.at == "end")
    seat = _Flat(j, fork, pieces[fork.member])
    inward = max((seat.y, seat.z), key=lambda v: abs(float(v[1])))

    def project(point: Point) -> Array:
        q = xyz(point)
        q[2] = min(q[2], seat.h[2])
        q[1] -= float((q - seat.h) @ inward) / inward[1]
        return q

    part = parts[j.parts[0]]
    (shape,) = part.shapes
    assert isinstance(shape, Prism)
    # Horizontal cuts, with true plate thickness measured normally.
    offset = np.array([0.0, -thickness.si / inward[1], 0.0])
    outline = np.stack([project(v) for v in shape.first])
    parts[part.mark] = replace(part, shapes=(_prism(outline, offset),))
    return incidences


def detail(inventory: Inventory, pieces: Mapping[str, Piece]) -> Inventory:
    """Issue a single shop and field schedule for the resized frame."""
    parts = _Parts((c.mark, c) for c in inventory.components if not isinstance(c.shapes[0], Bolt))
    design = json.loads(table.read_text(encoding="utf8"))
    types = details()
    # Drawing table in mm. Measure the root cut and first bolt row from
    # the working station into the member, after fitting the surrounding steel.
    cleats = {
        (j, m): _Cleat(d / 1000, x / 1000, head == "out", cut / 1000)
        for d, x, head, locations in design["cleats"]
        for j, m, cut in locations
    }
    joints = []
    used: dict[str, list[tuple[float, float, int]]] = defaultdict(list)
    for j in inventory.connections:
        detail_type = types.pop(j.mark, None)
        groups: list[BoltGroup] = []
        incidences = []
        for i in j.members:
            p = pieces[i.member]
            flat = _Flat(j, i, p)
            if detail_type is Detail.SPLICE:
                if not groups:
                    groups.extend(_splice(j, flat, parts))
            elif detail_type is Detail.CLIP:
                if not groups:
                    (old,) = j.bolts
                    key = parts.next_bolt()
                    parts[key] = replace(inventory.by_mark[old], mark=key)
                    groups.append(replace(j.bolt_groups[0], bolts=(key,)))
                i = replace(i, welds=_ring(parts[j.parts[0]], flat))
            elif detail_type is Detail.BOND:
                groups.append(_bond(j, flat, parts))
            elif size := cleats.pop((j.mark, i.member), None):
                groups.append(_cleat(j, i, flat, size, parts))
            else:
                i = replace(i, welds=flat.shop(used[i.member], j.station(p).si, i.at == "end"))
            # Splice covers, cleats and the four shop seams all engage both flats.
            incidences.append(i if i.at == "through" else replace(i, legs=2))
        if detail_type is Detail.FORK:
            incidences = _fork_head(j, pieces, parts, incidences)
        joints.append(
            replace(
                j,
                parts=(
                    *j.parts,
                    *(name for g in groups for name in g.parts if name not in j.parts),
                ),
                members=tuple(incidences),
                bolt_groups=tuple(groups),
            )
        )
    if types:
        raise ValueError(f"unknown connection marks {sorted(types)}")
    if cleats:
        raise ValueError(f"unknown cleat locations {sorted(cleats)}")
    # The shop schedule specifies the installed coarse thread, including
    # reused crossing fasteners. Strength checks never select a thread.
    pitch: dict[float, float] = {12: 1.75, 16: 2, 18: 2.5, 20: 2.5, 24: 3}
    for key, part in parts.items():
        if isinstance(part.shapes[0], Bolt):
            shank, *rest = part.shapes
            assert isinstance(shank, Bolt)
            thread = u.mm(pitch[round(shank.diameter.to(u.mm), 6)])
            parts[key] = replace(
                part, material=FrameSteel, shapes=(replace(shank, pitch=thread), *rest)
            )
    return Inventory(components=tuple(parts.values()), connections=tuple(joints))
