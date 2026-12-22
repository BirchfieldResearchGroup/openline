"""Trace the joints of scheduled steel without inferring connections at crossings."""

from collections import defaultdict
from typing import Any

from openline.records import Missing, Record
from openline.structures import Tower
from openline.structures.connections import Incidence

from ._loading import resolve
from .loads import Combination, LoadCase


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
    """Loaded joint or member marks lacking a restraint along a force direction."""


def connectivity(tower: Tower[Any], case: LoadCase | Combination | None = None) -> Connectivity:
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
        restrained: dict[int, set[int]] = defaultdict(set)
        for joint in joints.values():
            fixed = joint.restraint.directions if joint.restraint else ()
            springs = joint.springs.directions if joint.springs else ()
            if joint.springs:
                for bearing in joint.springs.bearings:
                    restrained[group[joint.mark]].update(k for k, v in enumerate(bearing.axis) if v)
            for directions in (fixed, springs):
                restrained[group[joint.mark]].update(
                    i for i, value in enumerate(directions[:3]) if value
                )
        applied = resolve(tower, case)
        spans = applied.spans.evaluate({}, tangent=False)[0] if applied.spans is not None else {}
        for member, points in applied.concentrated.items():
            if any(
                value and k not in restrained[group[member]]
                for v in points.values()
                for k, value in enumerate(v)
            ):
                unrestrained[member] = None
        for loads in (applied.joint, applied.line, spans):
            for mark, values in loads.items():
                if any(
                    force and i not in restrained[group[mark]] for i, force in enumerate(values[:3])
                ):
                    unrestrained[mark] = None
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
