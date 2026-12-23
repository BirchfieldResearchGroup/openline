"""Member and connection checks according to ASCE/SEI 10-15."""

from collections import defaultdict

from openline import units as u
from openline.mechanical.results import Response, Study
from openline.records import Record
from openline.structures.connections import Hole
from openline.structures.drilling import conflicts

from .._validation import index
from ..results import Check, Checks, collect, responses
from . import _bracing, _connections, _joints
from ._connections import Block, Connection, Fastener, TransferLimit
from ._equations import (
    angle_slenderness,
    angle_stress,
    bearing,
    block_shear,
    bolt_interaction,
    bolt_stress_area,
    compression,
    net_area,
    tension,
)
from ._joints import Joints
from ._members import Angles, AngleShear, Member
from ._panel import Bending

__all__ = [
    "AngleShear",
    "Angles",
    "Basis",
    "Bending",
    "Block",
    "Connection",
    "Fastener",
    "Joints",
    "Member",
    "TransferLimit",
    "angle_slenderness",
    "angle_stress",
    "bearing",
    "block_shear",
    "bolt_interaction",
    "bolt_stress_area",
    "check",
    "compression",
    "net_area",
    "tension",
]


class Basis(Record):
    """Decisions that depend on design intent, keyed by piece and joint marks."""

    members: tuple[Member, ...] = ()
    connections: Joints | tuple[Connection | TransferLimit, ...] = ()


def check(source: Response | Study, *, basis: Basis) -> Checks:
    """Evaluate supported member and attachment rules for every requested case.

    Use installed point braces and K factors to check each panel. A TransferLimit specifies a
    project check in place of the detailed bolt rules for that attachment.
    Missing inputs and unsupported load paths remain visible.
    """
    tower = source.structure
    members = index(basis.members, lambda b: b.mark, tower.pieces)
    supports = _bracing.restraints(tower)
    for mark, b in members.items():
        b.validate(tower.pieces[mark])
    connections = index(
        () if isinstance(basis.connections, Joints) else basis.connections,
        lambda d: (d.joint, d.member),
        {(j.mark, i.member) for j in tower.connections for i in j.members},
    )
    grades = {p.mark: s.material for s in tower.schedules for p in s.pieces}
    joints = {j.mark: j for j in tower.connections}
    # End ligaments can be limited by a hole from an adjacent joint.
    by_part: dict[str, list[Hole]] = defaultdict(list)
    for joint in tower.connections:
        for bore in joint.holes:
            by_part[bore.part].append(bore)
    drilled = {mark: tuple(holes) for mark, holes in by_part.items()}
    detailed = (
        {
            j.mark: _joints.Joint.build(tower, j, basis.connections, drilled)
            for j in tower.connections
        }
        if isinstance(basis.connections, Joints)
        else {}
    )
    clashes = conflicts(tower) if detailed else ()
    checks: list[Check] = []
    for response in responses(source):
        for c in clashes:
            checks.append(
                Check(
                    kind="connection",
                    mark=c.joint,
                    case=response.case.name,
                    rule="Undrilled intersection",
                    clause="Shank clearance",
                    demand=c.depth,
                    resistance=u.m(0),
                    inputs=(("Bolt", c.bolt), ("Part", c.part)),
                )
            )
        transfers = {(j.mark, t.member): t.load for j in response.connections for t in j.transfers}
        for result in response.members:
            m = members.get(result.mark, Member(mark=result.mark))
            checks.extend(
                _bracing.panels(
                    response,
                    result,
                    grades[result.mark],
                    m,
                    supports.get(result.mark, {}),
                    transfers,
                )
            )
        for forces in response.connections:
            if detailed:
                checks.extend(detailed[forces.mark].assess(response, forces))
                continue
            for t in forces.transfers:
                load = t.load
                if not any(
                    q.si
                    for q in (
                        load.across,
                        load.along,
                        load.up,
                        load.moment_across,
                        load.moment_along,
                        load.moment_up,
                    )
                ):
                    continue
                detail = connections.get((forces.mark, t.member))
                member = members.get(t.member)
                checks.extend(
                    _connections.assess(
                        response,
                        joints[forces.mark],
                        t,
                        grades[t.member],
                        detail,
                        member is not None and member.role == "redundant",
                    )
                )
    return collect(source, checks)
