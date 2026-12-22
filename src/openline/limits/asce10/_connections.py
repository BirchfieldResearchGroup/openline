"""Checks on one known load path through a drilled member and an equal-bolt group."""

from __future__ import annotations

import math
from typing import Literal

import numpy as np

from openline import units as u
from openline.materials import Material
from openline.mechanical.results import Response, Transfer
from openline.records import Missing, Record
from openline.structures._spatial import Array, unit, xyz
from openline.structures.connections import Connection as Joint
from openline.structures.geometry import Point
from openline.structures.schedule import Bolt
from openline.structures.sections import EqualAngle, UnequalAngle

from .._validation import positive
from ..results import Check, Inputs, Value
from ._equations import bearing, block_shear, bolt_interaction, bolt_stress_area


class Fastener(Record):
    """Identical bolts, one shear plane. Read strength from the bolt material."""

    shear: u.Force | None = None
    """Specified shear strength at the checked section, e.g. ASTM A394."""
    shear_area: u.Area | None = None
    """Effective shear area only for bolts without a specified ASTM shear strength."""
    pitch: u.Length | None = None
    """Thread pitch for tensile stress area."""
    proof: u.Stress | None = None
    """Proof-load stress. Omit only if there is no specified proof stress."""
    prying: u.Force | None = None
    """Additional tension per bolt. Enter zero if prying has been ruled out."""

    def __post_init__(self) -> None:
        if (self.shear is None) == (self.shear_area is None):
            raise ValueError("give specified shear strength or the effective shear area")
        positive(u.Force, self.shear)
        positive(u.Area, self.shear_area)
        positive(u.Length, self.pitch)
        positive(u.Stress, self.proof)
        if self.prying is not None and (
            not isinstance(self.prying, u.Force) or not 0 <= self.prying.si < math.inf
        ):
            raise ValueError("specify nonnegative prying force")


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
    fastener: Fastener | None = None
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


class _Group(Record):
    bolts: tuple[str, ...]
    diameter: u.Length
    thickness: u.Length
    strength: u.Stress | None
    axis: Array
    offsets: Array
    normal: float
    shear: Array
    torque: float
    opening_moment: bool


def _group(response: Response, joint: Joint, t: Transfer) -> _Group:
    groups = [g for g in joint.bolt_groups if t.member in g.members]
    if len(groups) != 1:
        raise Missing("Identify a single complete bolt group for this transfer")
    group = groups[0]
    if len(group.members) + len(group.parts) != 2:
        raise Missing("Establish the load split between connected parts")
    axes: list[Array] = []
    centers: list[Array] = []
    diameters: set[u.Length] = set()
    thicknesses: list[float] = []
    materials: set[type[Material] | None] = set()
    for mark in group.bolts:
        component = response.structure.components[mark]
        bolts = [b for b in component.shapes if isinstance(b, Bolt)]
        holes = [h for h in joint.holes if h.bolt == mark and h.part == t.member]
        if len(bolts) != 1 or len(holes) != 1 or not holes[0].fits(bolts[0]):
            raise Missing(f"Need one shank and matching drilled member hole for {mark}")
        bolt, hole = bolts[0], holes[0]
        axes.append(unit(xyz(bolt.end) - xyz(bolt.start)))
        centers.append((xyz(hole.start) + xyz(hole.end)) / 2)
        diameters.add(bolt.diameter)
        materials.add(component.material)
        thicknesses.append(hole.start.distance(hole.end))
    axis = axes[0]
    if (
        len(materials) != 1
        or len(diameters) != 1
        or not np.allclose(np.abs(np.array(axes) @ axis), 1.0, rtol=0, atol=1e-12)
        or not np.allclose(thicknesses, thicknesses[0], rtol=0, atol=1e-9)
    ):
        raise Missing("Establish stiffness sharing for dissimilar or nonparallel bolts")
    center = np.mean(centers, axis=0)
    offsets = np.array(centers) - center
    if not np.allclose(offsets @ axis, 0.0, atol=1e-9):
        raise Missing("Need a planar bolt pattern")
    load = t.load
    force = np.array([load.across.si, load.along.si, load.up.si])
    applied = np.array([load.moment_across.si, load.moment_along.si, load.moment_up.si])
    moment = applied + np.cross(xyz(joint.point) - center, force)
    torque = float(moment @ axis)
    if np.sum(offsets**2) == 0 and abs(torque) > 1e-8:
        raise Missing("A single bolt cannot transfer in-plane torque by shear")
    normal = float(force @ axis)
    material = materials.pop()
    try:
        fu = material.ultimate_strength if material else None
    except Missing:
        fu = None
    return _Group(
        bolts=group.bolts,
        diameter=diameters.pop(),
        thickness=u.m(thicknesses[0]),
        strength=fu,
        offsets=offsets,
        normal=normal,
        shear=(force - normal * axis) / len(group.bolts),
        torque=torque,
        opening_moment=bool(np.linalg.norm(moment - torque * axis) > 1e-8),
        axis=axis,
    )


def assess(
    response: Response,
    joint: Joint,
    t: Transfer,
    grade: type[Material],
    detail: Connection | TransferLimit | None,
    redundant: bool,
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
    if detail is None:
        return [row("Attachment", "4", reason=f"Specify {t.member} connection design data")]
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
    fastener = detail.fastener
    if fastener is None:
        return [*rows, row("Attachment", "4", reason="Specify fastening and load transfer")]
    try:
        group = _group(response, joint, t)
    except Missing as exc:
        return [*rows, row("Bolt group", "4.3", reason=str(exc))]
    d, thickness, fu = group.diameter, group.thickness, group.strength
    shear = fastener.shear
    if fastener.shear_area is not None:
        if fastener.shear_area.si > math.pi * d.si**2 / 4 * (1 + 1e-12):
            raise ValueError("effective shear area exceeds bolt area")
        if fu:
            shear = u.n(0.62 * fu.si * fastener.shear_area.si)
    normal = 0.0
    if group.opening_moment:
        rows.append(row("Bolt tension", "4.3.3", reason="Resolve out-of-plane moment and contact"))
    elif abs(group.normal) > 1e-8:
        if detail.opening is None:
            rows.append(
                row("Bolt tension", "4.3.3", reason="Indicate which direction opens the joint")
            )
        else:
            normal = group.normal * (1 if detail.opening == "forward" else -1) / len(group.bolts)
            if normal < 0:
                rows.append(row("Contact", "4", reason="Check compression on the mating surfaces"))
    tension = None
    if normal > 0 or (fastener.prying and fastener.prying.si):
        if (
            fastener.prying is None
            or fastener.pitch is None
            or (fastener.proof is None and fu is None)
        ):
            rows.append(row("Bolt tension", "4.3.3", reason="Establish prying, pitch and strength"))
        else:
            stress = fastener.proof or (fu * 0.6 if fu is not None else None)
            assert stress is not None
            tension = u.n(stress.si * bolt_stress_area(d, pitch=fastener.pitch).si)
    unit_pull = u.n(max(0.0, normal)) + (fastener.prying or u.n(0))
    try:
        plate = grade.ultimate_strength
    except Missing as exc:
        rows.append(row("Member bearing and detailing", "4.4–4.5", reason=str(exc)))
        plate = None
    polar = float(np.sum(group.offsets**2))
    for i, mark in enumerate(group.bolts):
        arm = group.offsets[i]
        vector = group.shear
        if polar:
            vector = vector + np.cross(group.axis, arm) * (group.torque / polar)
        demand = u.n(float(np.linalg.norm(vector)))
        inputs: Inputs = (
            ("Bolt", mark),
            ("Diameter", d),
            ("Thickness", thickness),
            ("Across shear", u.n(float(vector[0]))),
            ("Along shear", u.n(float(vector[1]))),
            ("Vertical shear", u.n(float(vector[2]))),
        )
        rows.append(
            row(
                "Bolt shear",
                "4.3.2",
                demand,
                shear,
                inputs=inputs,
                reason=None if shear else "Specify bolt strength",
            )
        )
        if tension:
            rows.append(row("Bolt tension", "4.3.3", unit_pull, tension, inputs=inputs))
            if shear:
                ratio = bolt_interaction(
                    shear=demand, tension=unit_pull, shear_limit=shear, tension_limit=tension
                )
                rows.append(
                    row(
                        "Bolt shear and tension",
                        "4.3-2",
                        ratio,
                        1.0,
                        inputs=(
                            *inputs,
                            ("Shear resistance", shear),
                            ("Tension", unit_pull),
                            ("Tension resistance", tension),
                        ),
                    )
                )
        if not plate:
            continue
        resistance = bearing(d, thickness=thickness, plate=plate, bolt=fu) if fu else None
        rows.append(
            row(
                "Member bearing",
                "4.4",
                demand,
                resistance,
                inputs=inputs,
                reason=None if resistance else "Specify bolt ultimate strength",
            )
        )
        distance = u.m(1.2 * demand.si / (plate.si * thickness.si))
        end = d * 1.2 if redundant else max(d * 1.3, distance)
        rows.append(
            row(
                "Drilled end distance",
                "4.5.1",
                end,
                detail.end,
                inputs=inputs,
                reason=None if detail.end else "Specify available end distance",
            )
        )
        edge = end * 0.85 + (u.mm(1.5875) if detail.finish == "cut" else u.mm(0))
        rows.append(
            row(
                "Edge distance",
                "4.5.3",
                edge if detail.finish else None,
                detail.edge,
                inputs=inputs,
                reason=None
                if detail.finish and detail.edge
                else "Specify edge distance and finish",
            )
        )
        if len(group.bolts) > 1:
            spacing = min(
                float(np.linalg.norm(arm - other))
                for j, other in enumerate(group.offsets)
                if j != i
            )
            rows.append(
                row("Hole spacing", "4.5-5", distance + d * 0.6, u.m(spacing), inputs=inputs)
            )
    if any(g.parts and t.member in g.members for g in joint.bolt_groups):
        rows.append(
            row("Mating part", "4", reason="Check the connected plate or fitting separately")
        )
    return rows
