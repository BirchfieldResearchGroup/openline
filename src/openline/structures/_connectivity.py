"""Trace the joints of scheduled steel without inferring connections at crossings."""

from collections import defaultdict
from typing import Any

from openline.records import Missing, Record
from openline.structures.connections import Incidence
from openline.structures.design import Structure

__all__ = ["Connectivity", "connectivity"]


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


def connectivity(structure: Structure[Any]) -> Connectivity:
    """Follow the structure's documented connections.

    A through member links its joints without assigning either end. Sharing a
    plate can link two joints. Crossing lines alone do not connect pieces.
    """
    axes = structure.working_lines
    if not axes:
        raise Missing("connectivity needs scheduled pieces or spatial truss bars")
    adjacent: dict[str, set[str]] = defaultdict(set)
    assigned: set[tuple[str, str]] = set()
    joints = {j.mark: j for j in structure.connections}
    for joint in joints.values():
        assigned.update((i.member, i.at) for i in joint.members)
        for mark in (*(i.member for i in joint.members), *joint.parts):
            adjacent[joint.mark].add(mark)
            adjacent[mark].add(joint.mark)

    # The inventory guarantees disjoint piece, part and connection marks.
    group: dict[str, int] = {}
    groups: list[tuple[str, ...]] = []
    order = {mark: i for i, mark in enumerate(axes)}
    for mark in (*axes, *joints):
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

    return Connectivity(
        groups=tuple(g for g in groups if g),
        unconnected=tuple(mark for mark in axes if mark not in adjacent),
        open_ends=tuple(
            end
            for mark in axes
            for end in (Incidence(mark, "start"), Incidence(mark, "end"))
            if (end.member, end.at) not in assigned
        ),
        unattached=tuple(mark for mark in joints if not groups[group[mark]]),
    )
