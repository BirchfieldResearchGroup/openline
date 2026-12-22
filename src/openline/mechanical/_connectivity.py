"""Trace the joints of scheduled steel without inferring connections at crossings."""

import math
from collections import defaultdict
from typing import Any

from openline.records import Missing, Record
from openline.structures import Tower
from openline.structures.connections import Incidence, Restraint
from openline.units import Force, n

_ZERO = n(0)


class Load(Record):
    """Force applied at one marked connection."""

    joint: str
    """Connection mark."""
    across: Force = _ZERO
    """Signed force across the line."""
    along: Force = _ZERO
    """Signed force along the line."""
    up: Force = _ZERO
    """Vertical force, positive upward."""

    def __post_init__(self) -> None:
        if not self.joint.strip():
            raise ValueError("a load needs a joint mark")
        if not all(
            isinstance(f, Force) and math.isfinite(f.si) for f in (self.across, self.along, self.up)
        ):
            raise ValueError("load components must be finite forces")


class LoadCase(Record):
    """Joint forces acting together on a structure."""

    name: str
    """Case name."""
    loads: tuple[Load, ...]
    """Applied forces in the structure's coordinate system."""

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.loads:
            raise ValueError("a load case needs a name and applied forces")


class Connectivity(Record):
    """How the drawing joins the scheduled pieces."""

    groups: tuple[tuple[str, ...], ...]
    """Piece marks linked by joints and shared parts, in schedule order."""
    unconnected: tuple[str, ...]
    """Pieces appearing in no joint, each also a group of one."""
    open_ends: tuple[Incidence, ...]
    """Working ends with no explicit start or end assignment."""
    unattached: tuple[str, ...]
    """Joint marks with no path to a scheduled piece."""
    unrestrained: tuple[str, ...]
    """Loaded joints lacking a path to a recorded restraint in a loaded direction."""


def connectivity(tower: Tower[Any], case: LoadCase | None = None) -> Connectivity:
    """Follow the tower's documented connections.

    A through member links its joints without assigning either end. Sharing a
    plate can link two joints. With a load case, trace each applied force to
    restraints in its directions. This checks connectivity only. Equilibrium,
    stability and capacity require a structural analysis.
    """
    if not tower.pieces:
        raise Missing("connectivity needs scheduled pieces")
    adjacent: dict[str, set[str]] = defaultdict(set)
    assigned: set[tuple[str, str]] = set()
    joints = {j.mark: j for j in tower.connections}
    for joint in joints.values():
        assigned.update((i.member, i.at) for i in joint.members)
        for mark in (*(i.member for i in joint.members), *joint.parts):
            adjacent[joint.mark].add(mark)
            adjacent[mark].add(joint.mark)

    # The inventory guarantees disjoint piece, part and connection marks.
    group: dict[str, int] = {}
    groups: list[tuple[str, ...]] = []
    order = {mark: i for i, mark in enumerate(tower.pieces)}
    for mark in (*tower.pieces, *joints):
        if mark in group:
            continue
        number = len(groups)
        members: list[str] = []
        pending = [mark]
        while pending:
            current = pending.pop()
            if current in group:
                continue
            group[current] = number
            if current in order:
                members.append(current)
            pending.extend(adjacent.get(current, ()))
        groups.append(tuple(sorted(members, key=order.__getitem__)))

    unrestrained: dict[str, None] = {}
    if case is not None:
        fixed: dict[int, list[Restraint]] = defaultdict(list)
        for joint in joints.values():
            if joint.restraint:
                fixed[group[joint.mark]].append(joint.restraint)
        for load in case.loads:
            if load.joint not in joints:
                raise ValueError(f"{case.name} loads an unknown joint {load.joint}")
            supports = fixed[group[load.joint]]
            if (
                (load.across.si and not any(s.across for s in supports))
                or (load.along.si and not any(s.along for s in supports))
                or (load.up.si and not any(s.up for s in supports))
            ):
                unrestrained[load.joint] = None
    return Connectivity(
        groups=tuple(g for g in groups if g),
        unconnected=tuple(mark for mark in tower.pieces if mark not in adjacent),
        open_ends=tuple(
            end
            for mark in tower.pieces
            for end in (Incidence(mark, "start"), Incidence(mark, "end"))
            if (end.member, end.at) not in assigned
        ),
        unattached=tuple(mark for mark in joints if not groups[group[mark]]),
        unrestrained=tuple(unrestrained),
    )
