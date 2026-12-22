"""Locate member stations and compile joint motion into local element motion."""

import math
from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import numpy as np
from scipy import sparse  # type: ignore[import-untyped]

from openline import units as u
from openline.materials import Material
from openline.records import Missing
from openline.structures import Tower
from openline.structures._spatial import Array, unit, xyz
from openline.structures.connections import Attachment, Connection, Incidence, Release
from openline.structures.members import Behavior
from openline.structures.schedule import Piece

from . import elements


@dataclass
class Station:
    joint: Connection
    incidence: Incidence
    distance: float
    offset: Array

    @property
    def releases(self) -> tuple[bool | u.RotationalStiffness, ...]:
        attachment = self.incidence.attachment
        if isinstance(attachment, Release):
            return attachment.x, attachment.y, attachment.z
        return (attachment is Attachment.PINNED,) * 3


@dataclass
class Interior:
    """A subdivision with no physical joint or attachment."""

    distance: float


@dataclass
class Element:
    piece: Piece
    start: Station | Interior
    end: Station | Interior
    axes: Array
    material: type[Material]
    k: Array
    g: Array
    ea: float

    @property
    def length(self) -> float:
        return self.end.distance - self.start.distance

    @property
    def flexural(self) -> bool:
        return self.piece.behavior is Behavior.FLEXURAL


@dataclass
class Model:
    tower: Tower[Any]
    joints: dict[str, int]
    members: list[Element]
    transform: Any
    free: Any
    springs: Array
    fixed: list[bool]
    divisions: int


def issues(tower: Tower[Any]) -> list[str]:
    """Report missing engineering data once per category with affected marks."""
    from .._connectivity import connectivity

    if not tower.pieces:
        return ["no scheduled members"]
    problems = []
    if len(tower.schedules) != len(tower.parts):
        problems.append("some parts have no scheduled members")
    graph = connectivity(tower)
    if graph.unconnected:
        problems.append("members without connections: " + ", ".join(graph.unconnected))
    if graph.open_ends:
        problems.append(
            f"{len(graph.open_ends)} open ends, starting with "
            f"{graph.open_ends[0].member} {graph.open_ends[0].at}"
        )
    if graph.unattached:
        problems.append("joints without a path to members: " + ", ".join(graph.unattached))
    if not any(j.restraint or j.springs for j in tower.connections):
        problems.append("no foundation restraints or springs")
    if count := sum(p.behavior is None for p in tower.pieces.values()):
        problems.append(f"{count} members need structural behavior")
    if count := sum(i.attachment is None for j in tower.connections for i in j.members):
        problems.append(f"{count} attachments need joint behavior")
    inconsistent = []
    for p in tower.pieces.values():
        try:
            _ = p._placement
        except Missing:
            inconsistent.append(p.mark)
    if inconsistent:
        problems.append(
            f"{len(inconsistent)} installed profiles disagree with the section, "
            f"starting with {inconsistent[0]}"
        )
    for schedule in tower.schedules:
        material = schedule.material
        try:
            if not (isinstance(material.modulus, u.Stress) and 0 < material.modulus.si < math.inf):
                raise ValueError(f"invalid elastic modulus for {material.name}")
            if any(p.behavior is Behavior.FLEXURAL for p in schedule.pieces):
                _ = material.shear_modulus()
        except Missing as error:
            problems.append(str(error))
    if problems:
        # Assembly will be skipped. Still report offsets on the parts of the
        # frame with known attachments, using the same station as the solver.
        offsets = 0
        for joint in tower.connections:
            for incidence in joint.members:
                piece = tower.pieces[incidence.member]
                if incidence.member in inconsistent or incidence.attachment is None:
                    if not incidence.rigid_offset and joint.offset(piece).si > 1e-9:
                        offsets += 1
                    continue
                try:
                    _station(piece, joint, incidence)
                except Missing as error:
                    problems.append(str(error))
        if offsets:
            problems.append(f"working points needing explicit offsets: {offsets}")
    return list(dict.fromkeys(problems))


def _station(piece: Piece, joint: Connection, i: Incidence) -> Station:
    length = piece.working_length.si
    x = unit(xyz(piece.end) - xyz(piece.start))
    span = xyz(joint.point) - xyz(piece.start)
    if i.at == "through":
        distance = i.station.si if i.station is not None else float(x @ span)
        if not 0 < distance < length:
            raise ValueError(f"{joint.mark} must be inside {piece.mark}")
    else:
        distance = 0.0 if i.at == "start" else length
    offset = xyz(piece.centroid(u.m(distance))) - xyz(joint.point)
    if np.linalg.norm(offset) < 1e-9:
        offset[:] = 0
    elif not i.rigid_offset or (i.at == "through" and i.station is None):
        raise Missing(f"{joint.mark} on {piece.mark} needs an explicit rigid offset and station")
    return Station(joint, i, distance, offset)


def _arm(r: Array) -> Array:
    """Map joint rotation to translation at an eccentric station."""
    a, b, c = r
    return np.array([[0, c, -b], [-c, 0, a], [b, -a, 0]])


def compile_model(tower: Tower[Any], divisions: int = 1) -> Model:
    """Use one station per incidence, shared by both segments of a through member."""
    if type(divisions) is not int or divisions < 1:
        raise ValueError("divisions must be a positive integer")
    joints = {j.mark: 6 * n for n, j in enumerate(tower.connections)}
    ends: dict[str, list[Station]] = defaultdict(list)
    fixed: list[bool] = []
    springs: list[float] = []
    directions: dict[str, list[Array]] = defaultdict(list)
    for joint in tower.connections:
        if not joint.members:
            raise Missing(f"{joint.mark} needs a structural attachment")
        fixed.extend(joint.restraint.directions if joint.restraint else [False] * 6)
        spring = (
            [k.si if k else 0.0 for k in joint.springs.directions] if joint.springs else [0.0] * 6
        )
        springs.extend(spring)
        directions[joint.mark].extend(np.eye(3)[i] for i in range(3) if spring[3 + i])
        for incidence in joint.members:
            piece = tower.pieces[incidence.member]
            if (
                piece.behavior is not Behavior.FLEXURAL
                and incidence.attachment is not Attachment.PINNED
            ):
                raise ValueError(f"axial member {piece.mark} requires pinned attachments")
            ends[piece.mark].append(_station(piece, joint, incidence))
    # Each released rotation is a relative member rotation. Its spring stores
    # energy directly in that coordinate. Free rotations never receive a penalty.
    members: list[Element] = []
    rows: list[int] = []
    cols: list[int] = []
    values: list[float] = []
    for schedule in tower.schedules:
        material = schedule.material
        for p in schedule.pieces:
            axes = p._placement[0]
            stations = sorted(ends[p.mark], key=lambda s: s.distance)
            flex = p.behavior is Behavior.FLEXURAL
            # A member released in torsion everywhere has no twist demand.
            spin = all(s.releases[0] is True for s in stations)
            maps = []
            for station in stations:
                mark = station.joint.mark
                j0 = joints[mark]
                arm = _arm(station.offset)
                directions[mark].extend(arm)
                block = np.zeros((6, 6))
                block[:3, :3] = axes
                block[:3, 3:] = axes @ arm
                extra = []
                if flex:
                    for axis, k in enumerate(station.releases):
                        if axis == 0 and spin:
                            continue
                        if k is not True:
                            directions[mark].append(axes[axis])
                            block[3 + axis, 3:] = axes[axis]
                        if k is not False:
                            extra.append((3 + axis, len(springs)))
                            springs.append(0.0 if k is True else k.si)
                            fixed.append(False)
                entries = [
                    (int(a), j0 + int(b), float(block[a, b]))
                    for a, b in zip(*np.nonzero(block), strict=True)
                ]
                maps.append(entries + [(a, b, 1.0) for a, b in extra])
            for n, (s, t) in enumerate(pairwise(stations)):
                length = t.distance - s.distance
                if length <= 1e-9:
                    raise ValueError(
                        f"duplicate station on {p.mark} at {s.joint.mark} and {t.joint.mark}"
                    )
                count = divisions if flex else 1
                stiffness, g = elements.matrices(p, material, length / count, flex)
                left: Station | Interior = s
                left_map = maps[n]
                for i in range(1, count + 1):
                    right: Station | Interior
                    if i == count:
                        right, right_map = t, maps[n + 1]
                    else:
                        right = Interior(s.distance + length * i / count)
                        right_map = []
                        for axis in range(6):
                            if spin and axis == 3:
                                continue
                            right_map.append((axis, len(springs), 1.0))
                            springs.append(0.0)
                            fixed.append(False)
                    for side, entries in enumerate((left_map, right_map)):
                        for row, col, value in entries:
                            rows.append(len(members) * 12 + side * 6 + row)
                            cols.append(col)
                            values.append(value)
                    members.append(
                        Element(
                            p,
                            left,
                            right,
                            axes,
                            material,
                            stiffness,
                            g,
                            p.section.area.si * material.modulus.si,
                        )
                    )
                    left, left_map = right, right_map
    transform = sparse.csr_matrix((values, (rows, cols)), shape=(12 * len(members), len(springs)))
    # Only rotations used by an attachment or spring exist at a joint.
    # Retain all three translations even if one has no stiffness (a mechanism).
    rows, cols, values = [], [], []
    nfree = 0
    for mark, j0 in joints.items():
        for j in range(j0, j0 + 3):
            if not fixed[j]:
                rows.append(j)
                cols.append(nfree)
                values.append(1.0)
                nfree += 1
        a = np.array(directions[mark]).reshape(-1, 3)
        a[:, fixed[j0 + 3 : j0 + 6]] = 0.0
        if len(a):
            _, singular, v = np.linalg.svd(a, full_matrices=False)
            for direction in v[singular > 1e-12]:
                for i, x in enumerate(direction):
                    if x:
                        rows.append(j0 + 3 + i)
                        cols.append(nfree)
                        values.append(float(x))
                nfree += 1
    for j in range(6 * len(joints), len(springs)):
        rows.append(j)
        cols.append(nfree)
        values.append(1.0)
        nfree += 1
    free = sparse.csr_matrix((values, (rows, cols)), shape=(len(springs), nfree))
    return Model(tower, joints, members, transform, free, np.array(springs), fixed, divisions)
