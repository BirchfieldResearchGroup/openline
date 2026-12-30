"""Face-to-face drilling along the grip axes of an installed bolt group."""

import math
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from openline.records import Record

if TYPE_CHECKING:
    from openline.structures import Structure
from dataclasses import replace
from itertools import pairwise

import numpy as np

from openline import units as u
from openline.structures.components import Component
from openline.structures.schedule import Piece
from openline.structures.solids import Bolt, Cylinder, Prism, Revolution, Solid

from .connections import Connection, Hole, Inventory
from .geometry import Point
from .sections import Pipe
from .spatial import Array, unit, xyz

__all__ = ["Conflict", "conflicts", "drill"]


def _polygon(shape: Prism, origin: Array, direction: Array) -> list[tuple[float, float]]:
    """Clip an infinite line against an extrusion, including reentrant profiles."""
    first = np.array([xyz(p) for p in shape.first])
    axis = xyz(shape.last[0]) - first[0]
    # Coordinates in two face directions and the extrusion, including oblique cuts.
    edge = unit(first[1] - first[0])
    normal = unit(np.cross(edge, first[-1] - first[0]))
    frame = np.linalg.inv(np.column_stack([edge, np.cross(normal, edge), axis]))
    x, y, z = frame @ (origin - first[0])
    dx, dy, dz = frame @ direction
    polygon = (first - first[0]) @ frame[:2].T
    cuts = [-z / dz, (1 - z) / dz] if abs(dz) > 1e-10 else []
    edges = list(pairwise([*polygon, polygon[0]]))
    for (a, b), (c, d) in edges:
        det = dx * (d - b) - dy * (c - a)
        if abs(det) > 1e-12:
            cuts.append(((a - x) * (d - b) - (b - y) * (c - a)) / det)

    def inside(t: float) -> bool:
        if not -1e-10 <= z + t * dz <= 1 + 1e-10:
            return False
        px, py = x + t * dx, y + t * dy
        return bool(
            sum(
                1
                for (a, b), (c, d) in edges
                if (b > py) != (d > py) and px < a + (py - b) * (c - a) / (d - b)
            )
            % 2
        )

    return [(a, b) for a, b in pairwise(sorted(cuts)) if b - a > 1e-8 and inside((a + b) / 2)]


def _round(
    shape: Cylinder | Revolution, origin: Array, direction: Array
) -> list[tuple[float, float]]:
    if isinstance(shape, Cylinder):
        outer, inner = shape.radius.si, 0.0
    else:
        section = shape.section
        if not isinstance(section, Pipe):
            return []
        outer = section.diameter.si / 2
        inner = outer - section.thickness.si
    axis = xyz(shape.end) - xyz(shape.start)
    length = float(np.linalg.norm(axis))
    axis /= length
    p = origin - xyz(shape.start)
    z, dz = float(axis @ p), float(axis @ direction)
    p = p - z * axis
    v = direction - dz * axis
    a, b, c = float(v @ v), float(p @ v), float(p @ p)
    cuts = [-z / dz, (length - z) / dz] if abs(dz) > 1e-10 else []
    if a > 1e-15:
        for radius in (inner, outer):
            disc = b * b - a * (c - radius**2)
            if radius and disc > 0:
                h = math.sqrt(disc)
                cuts.extend(((-b - h) / a, (-b + h) / a))

    def inside(t: float) -> bool:
        return 0 <= z + t * dz <= length and inner**2 <= a * t * t + 2 * b * t + c < outer**2

    return [
        (lo, hi) for lo, hi in pairwise(sorted(cuts)) if hi - lo > 1e-8 and inside((lo + hi) / 2)
    ]


def intervals(shape: Solid, bolt: Bolt) -> list[tuple[float, float]]:
    """Material intervals in metres from grip start along the shank axis."""
    p = xyz(bolt.start)
    v = unit(xyz(bolt.end) - p)
    if isinstance(shape, Prism):
        cuts = _polygon(shape, p, v)
    elif isinstance(shape, Cylinder | Revolution):
        cuts = _round(shape, p, v)
    else:
        return []
    merged: list[tuple[float, float]] = []
    for a, b in cuts:
        if merged and a - merged[-1][1] < 1e-8:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return [(a, b) for a, b in merged if b > 1e-7 and a < bolt.grip.si - 1e-7]


def _point(p: Array) -> Point:
    return Point(u.m(p[0]), u.m(p[1]), u.m(p[2]))


def _move(shape: Solid, delta: Array) -> Prism:
    if not isinstance(shape, Prism):
        raise ValueError("bolt ends must be prismatic")

    def shifted(face: tuple[Point, ...]) -> tuple[Point, ...]:
        return tuple(_point(xyz(p) + delta) for p in face)

    return Prism(shifted(shape.first), shifted(shape.last))


def _drill(
    joint: Connection, pieces: Mapping[str, Piece], parts: dict[str, Component], clearance: u.Length
) -> Connection:
    if joint.holes:
        raise ValueError("a drilling schedule already exists")
    holes = []
    groups = []
    tubes = tuple(i.reinforcement for i in joint.members if i.reinforcement)
    for group in joint.bolt_groups:
        assigned = list(group.parts)
        for mark in group.bolts:
            part = parts[mark]
            bolt, *ends = part.shapes
            if not isinstance(bolt, Bolt):
                raise ValueError("expected a bolt grip followed by its ends")
            origin = xyz(bolt.start)
            axis = unit(xyz(bolt.end) - origin)
            low, high = 0.0, bolt.grip.si
            for name in dict.fromkeys((*group.members, *group.parts, *tubes)):
                shapes = (pieces[name].solid,) if name in pieces else parts[name].shapes
                for shape in shapes:
                    for a, b in intervals(shape, bolt):
                        if name in tubes and name not in assigned:
                            assigned.append(name)
                        holes.append(
                            Hole(
                                _point(origin + axis * a),
                                _point(origin + axis * b),
                                part=name,
                                diameter=bolt.diameter + clearance,
                                bolt=mark,
                            )
                        )
                        low, high = min(low, a), max(high, b)
            if low < -1e-10 or high > bolt.grip.si + 1e-10:
                grip = replace(
                    bolt, start=_point(origin + axis * low), end=_point(origin + axis * high)
                )
                hardware = tuple(
                    _move(h, axis * (low if n == 0 else high - bolt.grip.si))
                    for n, h in enumerate(ends)
                )
                parts[mark] = replace(part, shapes=(grip, *hardware))
        groups.append(replace(group, parts=tuple(assigned)))
    return replace(joint, holes=tuple(holes), bolt_groups=tuple(groups))


def drill(inventory: Inventory, pieces: Mapping[str, Piece], *, clearance: u.Length) -> Inventory:
    """Drill shank crossings of assigned prisms, cylinders and reinforcement pipes.

    Extend short grips to the pierced faces, translating the head, nut and tail.
    The bolt axis never moves laterally. Check the stack for gaps, missed parts
    and inadequate edge distances before accepting this layout.
    """
    if not isinstance(clearance, u.Length) or not 0 <= clearance.si < math.inf:
        raise ValueError("specify finite nonnegative diametral clearance")
    parts = dict(inventory.by_mark)
    joints = tuple(_drill(j, pieces, parts, clearance) for j in inventory.connections)
    return Inventory(
        schedules=inventory.schedules, components=tuple(parts.values()), connections=joints
    )


class Conflict(Record):
    """A shank axis meets material outside its assigned drilling."""

    joint: str
    bolt: str
    part: str
    depth: u.Length


def conflicts(tower: "Structure[Any]") -> tuple[Conflict, ...]:
    """Find undrilled shank crossings in scheduled steel, plates and pipe walls.

    Test finite grip axes against all candidate parts, including other joints.
    Head envelopes and grazing contact outside the axis require separate review.
    """
    solids: list[tuple[str, Solid]] = [(p.mark, p.solid) for p in tower.pieces.values()]
    for mark in dict.fromkeys(part for j in tower.connections for part in j.parts):
        for shape in tower.components[mark].shapes:
            if isinstance(shape, Prism | Cylinder) or (
                isinstance(shape, Revolution) and isinstance(shape.section, Pipe)
            ):
                solids.append((mark, shape))
    if not solids:
        return ()
    boxes = []
    for _, solid in solids:
        if isinstance(solid, Prism):
            points = np.stack([xyz(p) for p in (*solid.first, *solid.last)])
            boxes.append((points.min(axis=0), points.max(axis=0)))
        elif isinstance(solid, Revolution | Cylinder):
            r = (
                solid.radius.si
                if isinstance(solid, Cylinder)
                else max(radius.si for radius, z in solid.profile)
            )
            a, b = xyz(solid.start), xyz(solid.end)
            boxes.append((np.minimum(a, b) - r, np.maximum(a, b) + r))
        else:
            raise ValueError("unsupported structural profile")
    low, high = np.stack(boxes).transpose(1, 0, 2)
    clashes = []
    for joint in tower.connections:
        bored = {(h.bolt, h.part) for h in joint.holes}
        for key in joint.bolts:
            (bolt,) = (s for s in tower.components[key].shapes if isinstance(s, Bolt))
            a, b = xyz(bolt.start), xyz(bolt.end)
            near = np.flatnonzero(
                np.all(low <= np.maximum(a, b), axis=1) & np.all(high >= np.minimum(a, b), axis=1)
            )
            for index in near:
                name, shape = solids[index]
                if (key, name) in bored:
                    continue
                for lo, hi in intervals(shape, bolt):
                    depth = min(hi, bolt.grip.si) - max(lo, 0.0)
                    if depth > 1e-7:
                        clashes.append(
                            Conflict(joint=joint.mark, bolt=key, part=name, depth=u.m(depth))
                        )
    return tuple(clashes)
