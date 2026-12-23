"""Resistance data and detailing checks on installed connections."""

from __future__ import annotations

import math
from typing import Literal

import numpy as np

from openline import units as u
from openline.materials import Material
from openline.mechanical.results import Response, Transfer
from openline.records import Missing, Record
from openline.structures._spatial import xyz
from openline.structures.connections import Connection as Joint
from openline.structures.geometry import Point
from openline.structures.schedule import Bolt
from openline.structures.sections import EqualAngle, UnequalAngle

from .._validation import positive
from ..results import Check, Inputs, Value
from ._equations import block_shear


class Fastener(Record):
    """Shear resistance or allowable stress on threads, and tensile proof limit."""

    shear: u.Force | u.Stress | None = None
    shear_area: u.Area | None = None
    """Effective area for a material-based shear check."""
    proof: u.Stress | None = None
    prying: u.Force | float | None = None
    """Added force per bolt or a multiplier on opening tension."""

    def __post_init__(self) -> None:
        if (self.shear is None) == (self.shear_area is None):
            raise ValueError("specify bolt shear or effective shear area")
        if isinstance(self.shear, u.Stress):
            positive(u.Stress, self.shear)
        else:
            positive(u.Force, self.shear)
        positive(u.Area, self.shear_area)
        positive(u.Stress, self.proof)
        if isinstance(self.prying, u.Force):
            if not 0 <= self.prying.si < math.inf:
                raise ValueError("specify nonnegative prying force")
        elif self.prying is not None and (
            isinstance(self.prying, bool) or not 1 <= self.prying < math.inf
        ):
            raise ValueError("specify a prying multiplier of at least one")


class Block(Record):
    """Critical net areas associated with one angle rupture path."""

    shear: u.Area
    tension: u.Area

    def __post_init__(self) -> None:
        positive(u.Area, self.shear, self.tension)


class TransferLimit(Record):
    """Project resistance for the complete attachment at the joint datum.

    Supply the pure resultant force and pure resultant moment intercepts
    for a linear interaction envelope. The envelope must cover every
    direction and the entire load path, including any eccentricity.
    This is a specified resistance, independent of the bolt design rules.
    """

    joint: str
    member: str
    force: u.Force
    moment: u.Moment
    points: tuple[Point, ...] = ()
    """Additional sections on the same load path, in structure coordinates.

    The same envelope must hold at the datum and at each section. For a
    straight unloaded segment the resultant moment is maximal at an end.
    """

    def __post_init__(self) -> None:
        if not self.joint.strip() or not self.member.strip():
            raise ValueError("specify joint and member marks")
        if self.force is None or self.moment is None:
            raise ValueError("a transfer limit needs both resistance intercepts")
        if not all(isinstance(p, Point) for p in self.points):
            raise ValueError("specify transfer points in structure coordinates")
        positive(u.Force, self.force)
        positive(u.Moment, self.moment)


class Connection(Record):
    """Design data for one member at a joint. Give minimum available distances."""

    joint: str
    member: str
    block: Block | Literal["inside"] | None = None
    """Use inside when the bolt centroid lies inside the angle centroid."""
    end: u.Length | None = None
    edge: u.Length | None = None
    finish: Literal["rolled", "cut"] | None = None
    opening: Literal["forward", "reverse"] | None = None
    """Direction that opens the joint relative to the first bolt's start-to-end axis."""

    def __post_init__(self) -> None:
        if not self.joint.strip() or not self.member.strip():
            raise ValueError("specify joint and member marks")
        positive(u.Length, self.end, self.edge)
        if self.finish not in (None, "rolled", "cut") or self.opening not in (
            None,
            "forward",
            "reverse",
        ):
            raise ValueError("invalid edge finish or opening direction")
        if self.block not in (None, "inside") and not isinstance(self.block, Block):
            raise ValueError("specify rupture areas or an inside centroid")


class Joints(Record):
    """Project limits for the installed connections. Grades and threads belong to the parts."""

    fastener: Fastener | None = None
    shear: u.Stress | None = None
    weld: u.Stress | None = None
    bending: u.Stress | None = None
    diameter_ratio: float | None = None
    fit: u.Length | None = None
    details: tuple[Connection | TransferLimit, ...] = ()
    """Local detailing rules and specified transfer limits by member and joint."""

    def __post_init__(self) -> None:
        positive(u.Stress, self.shear, self.weld, self.bending)
        positive(u.Length, self.fit)
        if self.diameter_ratio is not None and not 0 < self.diameter_ratio < math.inf:
            raise ValueError("specify a positive diameter ratio")


def assess(
    response: Response,
    joint: Joint,
    t: Transfer,
    grade: type[Material],
    detail: Connection | TransferLimit,
) -> list[Check]:
    def row(
        rule: str,
        clause: str,
        demand: Value | None = None,
        resistance: Value | None = None,
        *,
        reason: str | None = None,
        inputs: Inputs = (),
        applicable: bool = True,
    ) -> Check:
        return Check(
            kind="connection",
            mark=joint.mark,
            case=response.case.name,
            load=t.load,
            rule=rule,
            clause=clause,
            demand=demand,
            resistance=resistance,
            reason=reason,
            inputs=(("Member", t.member), *inputs),
            applicable=applicable,
        )

    if isinstance(detail, TransferLimit):
        action = t.load
        force = u.n(math.hypot(action.across.si, action.along.si, action.up.si))
        moment = u.n_m(
            math.hypot(action.moment_across.si, action.moment_along.si, action.moment_up.si)
        )
        sections: Inputs = ()
        if detail.points:
            f = np.array([action.across.si, action.along.si, action.up.si])
            couple = np.array(
                [action.moment_across.si, action.moment_along.si, action.moment_up.si]
            )
            origin = xyz(joint.point)
            values = tuple(
                u.n_m(float(np.linalg.norm(couple + np.cross(origin - xyz(p), f))))
                for p in detail.points
            )
            sections = (
                ("Datum moment", moment),
                *((f"Point {n} moment", m) for n, m in enumerate(values, 1)),
            )
            moment = max(moment, *values)
        return [
            row(
                "Force and moment",
                "Specified attachment envelope",
                force.si / detail.force.si + moment.si / detail.moment.si,
                1.0,
                inputs=(
                    ("Resultant force", force),
                    ("Force limit", detail.force),
                    ("Resultant moment", moment),
                    ("Moment limit", detail.moment),
                    *sections,
                ),
            )
        ]
    rows: list[Check] = []
    section = response.structure.pieces[t.member].section
    if t.axial.si > 0 and isinstance(section, (EqualAngle, UnequalAngle)):
        if detail.block == "inside":
            rows.append(
                row("Block shear", "3.10-1", reason="Bolt centroid inside", applicable=False)
            )
        elif detail.block is None:
            rows.append(row("Block shear", "3.10-1", reason="Check the centroid and rupture path"))
        else:
            block = detail.block
            try:
                capacity = block_shear(
                    shear=block.shear,
                    tension=block.tension,
                    yield_strength=grade.yield_strength,
                    ultimate_strength=grade.ultimate_strength,
                )
            except Missing as exc:
                rows.append(row("Block shear", "3.10-1", t.axial, reason=str(exc)))
            else:
                rows.append(
                    row(
                        "Block shear",
                        "3.10-1",
                        t.axial,
                        capacity,
                        inputs=(
                            ("Net shear area", block.shear),
                            ("Net tension area", block.tension),
                        ),
                    )
                )
    return rows


def distances(
    response: Response,
    joint: Joint,
    t: Transfer,
    grade: type[Material],
    detail: Connection,
    key: str,
    demand: u.Force,
    redundant: bool,
) -> list[Check]:
    """Evaluate local edge, end and spacing requirements at the actual drilled hole."""
    group = [h for h in joint.holes if h.part == t.member and h.bolt]
    hole = next(h for h in group if h.bolt == key)
    bolt = next(s for s in response.structure.components[key].shapes if isinstance(s, Bolt))
    d = bolt.diameter
    rows = []

    def check(
        rule: str, clause: str, required: u.Length | None, available: u.Length | None
    ) -> None:
        rows.append(
            Check(
                case=response.case.name,
                kind="connection",
                mark=joint.mark,
                rule=rule,
                clause=clause,
                demand=required,
                resistance=available,
                inputs=(("Member", t.member), ("Bolt", key)),
                load=t.load,
                reason="Specify edge finish, available distances and strength"
                if required is None or available is None
                else None,
            )
        )

    try:
        distance = u.m(
            1.2 * demand.si / (grade.ultimate_strength.si * hole.start.distance(hole.end))
        )
    except Missing:
        check("Drilled end distance", "4.5.1", None, detail.end)
        return rows
    end = d * 1.2 if redundant else max(d * 1.3, distance)
    check("Drilled end distance", "4.5.1", end, detail.end)
    edge = end * 0.85 + (u.mm(1.5875) if detail.finish == "cut" else u.mm(0))
    check("Edge distance", "4.5.3", edge if detail.finish else None, detail.edge)
    if len(group) > 1:
        center = (xyz(hole.start) + xyz(hole.end)) / 2
        spacing = min(
            float(np.linalg.norm(center - (xyz(h.start) + xyz(h.end)) / 2))
            for h in group
            if h is not hole
        )
        check("Hole spacing", "4.5-5", distance + d * 0.6, u.m(spacing))
    return rows
