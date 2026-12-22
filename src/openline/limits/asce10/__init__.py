"""Member and connection checks according to ASCE/SEI 10-15."""

from openline.mechanical.results import Response, Study
from openline.records import Record

from .._validation import index
from ..results import Check, Checks, collect, responses
from . import _connections, _members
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
from ._members import AngleShear, Member
from ._panel import Bending

__all__ = [
    "AngleShear",
    "Basis",
    "Bending",
    "Block",
    "Connection",
    "Fastener",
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
    connections: tuple[Connection | TransferLimit, ...] = ()


def check(source: Response | Study, *, basis: Basis) -> Checks:
    """Evaluate supported member and attachment rules for every requested case.

    Use governing panel properties for each mark. A TransferLimit specifies a
    project check in place of the detailed bolt rules for that attachment.
    Missing inputs and unsupported load paths remain visible.
    """
    tower = source.structure
    members = index(basis.members, lambda b: b.mark, tower.pieces)
    stations: dict[str, list[float]] = {}
    for joint in tower.connections:
        for end in joint.members:
            if end.at == "through":
                stations.setdefault(end.member, []).append(
                    joint.station(tower.pieces[end.member]).si
                )
    for mark, b in members.items():
        b.validate(tower.pieces[mark])
        if any(not any(abs(x.si - s) <= 1e-9 for s in stations.get(mark, ())) for x in b.bracing):
            raise ValueError(f"{mark} needs a through connection at each bracing station")
    connections = index(
        basis.connections,
        lambda d: (d.joint, d.member),
        {(j.mark, i.member) for j in tower.connections for i in j.members},
    )
    grades = {p.mark: s.material for s in tower.schedules for p in s.pieces}
    joints = {j.mark: j for j in tower.connections}
    checks: list[Check] = []
    for response in responses(source):
        for result in response.members:
            m = members.get(result.mark, Member(mark=result.mark))
            checks.extend(_members.assess(response, result, grades[result.mark], m))
        for forces in response.connections:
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
