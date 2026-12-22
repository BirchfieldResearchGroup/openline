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
from openline.structures._spatial import Array, xyz
from openline.structures.connections import Attachment, Connection, Incidence, Release
from openline.structures.foundations import Bearing
from openline.structures.members import Behavior
from openline.structures.schedule import OnMember, Piece

from ..results import Issue
from . import elements, shared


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
    rotations: list[bool]
    divisions: int
    bearings: list[tuple[int, Array, Bearing]]
    translations: Array
    ties: tuple[shared.Tie, ...]


def inspect_model(tower: Tower[Any]) -> tuple[list[Issue], dict[str, list[Station]]]:
    """Report every affected physical mark, even when assembly must be skipped."""
    from .._connectivity import connectivity

    if not tower.pieces:
        return [Issue(reason="no scheduled members")], {}
    problems = []
    ends: dict[str, list[Station]] = defaultdict(list)
    if len(tower.schedules) != len(tower.parts):
        problems.append(Issue(reason="some parts have no scheduled members"))
    graph = connectivity(tower)
    problems.extend(
        Issue(reason="an end connection", mark=i.member, at=i.at) for i in graph.open_ends
    )
    problems.extend(
        Issue(reason="a path to scheduled members", joint=mark) for mark in graph.unattached
    )
    if not any(j.restraint or j.springs for j in tower.connections):
        problems.append(Issue(reason="no foundation restraints or springs"))

    inconsistent: set[str] = set()
    for p in tower.pieces.values():
        if p.behavior is None:
            problems.append(Issue(reason="member behavior", mark=p.mark))
        try:
            _ = p._placement
        except Missing:
            inconsistent.add(p.mark)
            problems.append(Issue(reason="a section matching the installed profile", mark=p.mark))

    for joint in tower.connections:
        for i in joint.members:
            piece = tower.pieces[i.member]
            if i.attachment is None:
                problems.append(
                    Issue(reason="attachment behavior", mark=i.member, joint=joint.mark, at=i.at)
                )
            if i.member in inconsistent:
                # Only the working line is known until the section is resolved.
                offset = joint.offset(piece)
                if not i.rigid_offset and offset.si > 1e-9:
                    problems.append(
                        Issue(
                            reason="working point offset treatment",
                            mark=i.member,
                            joint=joint.mark,
                            at=i.at,
                            offset=offset,
                        )
                    )
            else:
                station = _station(piece, joint, i)
                if isinstance(station, Issue):
                    problems.append(station)
                elif i.attachment is None:
                    continue
                elif (
                    piece.behavior not in (None, Behavior.FLEXURAL)
                    and i.attachment is not Attachment.PINNED
                ):
                    problems.append(
                        Issue(
                            reason="a pinned axial attachment",
                            mark=i.member,
                            joint=joint.mark,
                            at=i.at,
                        )
                    )
                else:
                    ends[i.member].append(station)

    for schedule in tower.schedules:
        material = schedule.material
        try:
            if not (isinstance(material.modulus, u.Stress) and 0 < material.modulus.si < math.inf):
                raise ValueError(f"invalid elastic modulus for {material.name}")
            if any(p.behavior is Behavior.FLEXURAL for p in schedule.pieces):
                _ = material.shear_modulus()
        except Missing as error:
            problems.append(Issue(reason=str(error)))
    return list(dict.fromkeys(problems)), ends


def _station(piece: Piece, joint: Connection, i: Incidence) -> Station | Issue:
    try:
        distance = joint.station(piece).si
    except ValueError:
        return Issue(mark=piece.mark, joint=joint.mark, at=i.at, reason="an interior station")
    offset = xyz(piece.centroid(u.m(distance))) - xyz(joint.point)
    if np.linalg.norm(offset) < 1e-9:
        offset[:] = 0
    elif not i.rigid_offset or (i.at == "through" and i.station is None):
        return Issue(
            reason="an explicit rigid offset and station"
            if i.at == "through"
            else "an explicit rigid offset",
            joint=joint.mark,
            mark=piece.mark,
            at=i.at,
            offset=u.m(float(np.linalg.norm(offset))),
        )
    return Station(joint, i, distance, offset)


def _sections(
    tower: Tower[Any], ends: dict[str, list[Station]]
) -> tuple[dict[str, list[Station]], tuple[shared.Tie, ...]]:
    """Only explicitly rigid through attachments may share a flexural section."""
    pairs = []
    groups: dict[str, list[Station]] = defaultdict(list)
    for mark, places in ends.items():
        group = groups[mark]
        for item in sorted(places, key=lambda s: s.distance):
            if group and item.distance - group[-1].distance <= 1e-9:
                first = group[-1]
                if tower.pieces[mark].behavior is not Behavior.FLEXURAL or any(
                    s.incidence.attachment is not Attachment.RIGID or s.incidence.at != "through"
                    for s in (first, item)
                ):
                    raise Missing(f"duplicate station on {mark} requires rigid through attachments")
                pairs.append((first.joint, item.joint, mark))
            else:
                group.append(item)
    return groups, shared.ties(pairs)


def compile_model(tower: Tower[Any], ends: dict[str, list[Station]], divisions: int) -> Model:
    """Use one station per incidence, shared by both segments of a through member."""
    if type(divisions) is not int or divisions < 1:
        raise ValueError("divisions must be a positive integer")
    stations_by_piece, links = _sections(tower, ends)
    children = {link.child for link in links}
    joints = {j.mark: 6 * n for n, j in enumerate(tower.connections)}
    rotations = [False, False, False, True, True, True] * len(joints)
    fixed: list[bool] = []
    springs: list[float] = []
    bearings = []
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
        if joint.springs:
            for bearing in joint.springs.bearings:
                arm = xyz(bearing.point) - xyz(joint.point)
                moment = np.cross(arm, bearing.axis)
                directions[joint.mark].append(moment)
                bearings.append((joints[joint.mark], np.r_[bearing.axis, moment], bearing))
    # Each released rotation is a relative member rotation. Its spring stores
    # energy directly in that coordinate. Free rotations never receive a penalty.
    members: list[Element] = []
    rows: list[int] = []
    cols: list[int] = []
    values: list[float] = []
    translations = {index: np.eye(3) for index in joints.values()}
    pickups: dict[str, set[float]] = defaultdict(set)
    for component in tower.components.values():
        for at in component.anchors:
            if isinstance(at, OnMember):
                pickups[at.member].add(at.station.si)
    for schedule in tower.schedules:
        material = schedule.material
        for p in schedule.pieces:
            axes = p._placement[0]
            stations = stations_by_piece[p.mark]
            flex = p.behavior is Behavior.FLEXURAL
            # A member released in torsion everywhere has no twist demand.
            spin = all(s.releases[0] is True for s in stations)
            maps = []
            for station in stations:
                mark = station.joint.mark
                j0 = joints[mark]
                arm = shared.arm(station.offset)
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
                            rotations.append(True)
                entries = [
                    (int(a), j0 + int(b), float(block[a, b]))
                    for a, b in zip(*np.nonzero(block), strict=True)
                ]
                maps.append(entries + [(a, b, 1.0) for a, b in extra])
            for n, (s, t) in enumerate(pairwise(stations)):
                length = t.distance - s.distance
                count = divisions if flex else 1
                # A flexural member is continuous through each equipment load.
                # A bar transfers loads to the adjoining panel points instead.
                cuts = [s.distance + length * i / count for i in range(1, count)]
                if flex:
                    for x in sorted(pickups[p.mark]):
                        if s.distance + 1e-9 < x < t.distance - 1e-9 and all(
                            abs(y - x) > 1e-9 for y in cuts
                        ):
                            cuts.append(x)
                left: Station | Interior = s
                left_map = maps[n]
                for x in [*sorted(cuts), t.distance]:
                    stiffness, g = elements.matrices(p, material, x - left.distance, flex)
                    right: Station | Interior
                    if x == t.distance:
                        right, right_map = t, maps[n + 1]
                    else:
                        right = Interior(x)
                        translations[len(springs)] = axes
                        right_map = []
                        for axis in range(6):
                            if spin and axis == 3:
                                continue
                            right_map.append((axis, len(springs), 1.0))
                            springs.append(0.0)
                            fixed.append(False)
                            rotations.append(axis >= 3)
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
    for link in links:
        directions[link.parent].extend(np.eye(3))
    for mark, j0 in joints.items():
        if mark in children:
            continue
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
    influence = np.zeros((len(springs), 3))
    for index, block in translations.items():
        influence[index : index + 3] = block
    return Model(
        tower,
        joints,
        members,
        transform,
        shared.expand(links, joints, free),
        np.array(springs),
        fixed,
        rotations,
        divisions,
        bearings,
        influence,
        links,
    )


def locate[T](model: Model, points: dict[str, dict[float, T]]) -> list[tuple[int, float, T]]:
    """Element index, fractional position and attached quantity. Each station occurs once."""
    by_member: dict[str, list[int]] = defaultdict(list)
    for i, e in enumerate(model.members):
        by_member[e.piece.mark].append(i)
    answer = []
    for mark, loads in points.items():
        indices = by_member[mark]
        ends = [model.members[i].end.distance for i in indices]
        for x, total in loads.items():
            i = indices[min(int(np.searchsorted(ends, x)), len(ends) - 1)]
            e = model.members[i]
            if abs(x - e.end.distance) <= 1e-9:
                t = 1.0
            elif abs(x - e.start.distance) <= 1e-9:
                t = 0.0
            elif not e.flexural and e.start.distance < x < e.end.distance:
                t = (x - e.start.distance) / e.length
            else:
                raise ValueError(f"missing attachment station on {mark}")
            answer.append((i, t, total))
    return answer
