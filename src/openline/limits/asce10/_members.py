"""Member checks on installed axes and unsupported panels."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Literal

from openline import units as u
from openline.materials import Material, Steel
from openline.mechanical.results import Forces, MemberResult, Response
from openline.records import Missing, Record
from openline.structures import Tower
from openline.structures._spatial import xyz
from openline.structures.members import Behavior
from openline.structures.schedule import Piece
from openline.structures.sections import EqualAngle, Pipe, Rectangle, UnequalAngle

from .._validation import fraction, positive
from ..results import Check
from ._equations import angle_stress, compression, net_area, tension
from ._panel import Bending, Cut, Panel, end_cuts


def _deduction(bores: list[tuple[float, float, float]]) -> float:
    """Maximum net width lost to a chain on the developed flats, in metres.

    Each bore is (transverse gauge, longitudinal station, nominal diameter).
    A path may skip holes or change direction along the load axis, but
    must advance across the section. Retain the worst prefix at each hole.
    """
    paths: list[tuple[float, float, float]] = []
    for gauge, station, diameter in sorted(bores):
        loss = diameter + max(
            (
                max(0.0, prior - (station - x) ** 2 / (4 * (gauge - y)))
                for y, x, prior in paths
                if gauge - y > 1e-7
            ),
            default=0.0,
        )
        paths.append((gauge, station, loss))
    return max((loss for _, _, loss in paths), default=0.0)


class AngleShear(Record):
    """Section 3.15.2 load plane on a single-angle beam."""

    leg: Literal["y", "z"]
    """First leg in Fig. 3-7, in the installed member axes."""
    offset: u.Length
    """Distance from the shear center to the load plane on this leg."""

    def __post_init__(self) -> None:
        if (
            self.leg not in ("y", "z")
            or not isinstance(self.offset, u.Length)
            or not 0 <= self.offset.si < math.inf
        ):
            raise ValueError("specify the first leg and nonnegative shear-center offset")

    def stresses(
        self, section: EqualAngle | UnequalAngle, forces: Forces
    ) -> tuple[u.Stress, u.Stress]:
        """Combined direct and torsional stress magnitudes on the first and second legs."""
        width, depth = (
            (section.leg, section.leg)
            if isinstance(section, EqualAngle)
            else (section.width, section.depth)
        )
        t = section.thickness.si
        b1, b2 = width.si - t / 2, depth.si - t / 2
        v1, v2 = abs(forces.shear_y.si), abs(forces.shear_z.si)
        if self.leg == "z":
            b1, b2 = b2, b1
            v1, v2 = v2, v1
        torsion = v2 * self.offset.si * t / section.torsion.si
        return u.Stress(1.5 * v1 / (b1 * t) + torsion), u.Stress(1.5 * v2 / (b2 * t) + torsion)


class Member(Record):
    """Design decisions for a scheduled member. Geometry and grade come from the schedule."""

    mark: str
    net: u.Area | None = None
    """Critical design net area including deductions for holes and unequal leg effects."""
    one_leg: bool | None = None
    """Whether the angle is connected by one leg."""
    role: Literal["leg", "brace", "redundant", "draw"] | None = None
    """Use brace for ordinary non-leg members and draw for tension-only draw detailing."""
    slenderness: float | None = None
    """Governing L/r for legs and drawn ties, KL/r for other compression members."""
    effective: tuple[float, float] | None = None
    """K factors about major and minor axes. Derive KL/r and Euler lengths from installed braces."""
    flat_width: u.Length | None = None
    """Largest flat width to the fillet or bend of a single angle."""
    bending: Bending | None = None
    shear: u.Force | AngleShear | None = None
    """Project resultant limit or the load plane for a single angle."""
    torsion: u.Moment | None = None
    """Project limit on torque."""

    def __post_init__(self) -> None:
        if not self.mark.strip() or self.role not in (None, "leg", "brace", "redundant", "draw"):
            raise ValueError("specify a member and a valid compression category")
        if self.one_leg is not None and type(self.one_leg) is not bool:
            raise ValueError("specify whether connected by one leg")
        if self.effective is not None:
            if (
                len(self.effective) != 2
                or self.slenderness is not None
                or (self.bending and self.bending.lengths)
            ):
                raise ValueError("use K factors or prescribed slenderness and lengths")
            for k in self.effective:
                fraction(k)
        positive(u.Area, self.net)
        positive(u.Length, self.flat_width)
        if not isinstance(self.shear, AngleShear):
            positive(u.Force, self.shear)
        positive(u.Moment, self.torsion)
        if self.slenderness is not None:
            fraction(self.slenderness)

    def validate(self, piece: Piece) -> None:
        """Reject design data inconsistent with the installed section."""
        section = piece.section
        if self.role == "draw" and piece.behavior is not Behavior.TENSION_ONLY:
            raise ValueError("draw detailing requires tension-only behavior")
        if self.net is not None and self.net > section.area:
            raise ValueError(f"{self.mark} net area exceeds gross area")
        if isinstance(section, (EqualAngle, UnequalAngle)):
            width = (
                section.leg
                if isinstance(section, EqualAngle)
                else max(section.width, section.depth)
            )
            if self.flat_width and self.flat_width > width - section.thickness:
                raise ValueError(f"{self.mark} flat width exceeds the available length")
        elif self.one_leg or self.flat_width is not None or isinstance(self.shear, AngleShear):
            raise ValueError(f"{self.mark} is not an angle")


class Angles(Record):
    """Project limits for equal angles, with a minimum net-section deduction."""

    bending: u.Stress
    shear: u.Stress
    holes: tuple[u.Length, ...]
    effective: tuple[float, float] = (1.0, 1.0)
    cm: tuple[float, float] = (1.0, 1.0)
    direct: bool = False

    def __post_init__(self) -> None:
        positive(u.Stress, self.bending, self.shear)
        positive(u.Length, *self.holes)

    def members(self, tower: Tower[Any]) -> tuple[Member, ...]:
        """Use drilled sections and the least connected terminal of each angle."""
        # Project drilled cuts onto the member axis. A transverse net
        # section is charged every nominal bore it intersects.
        bores: dict[str, list[tuple[float, float, float]]] = defaultdict(list)
        events: dict[str, list[tuple[float, float]]] = defaultdict(list)
        ends: dict[str, dict[str, int | None]] = defaultdict(dict)
        for joint in tower.connections:
            for member in joint.members:
                if member.at != "through":
                    ends[member.member][member.at] = member.legs
            for h in joint.holes:
                if h.part in tower.pieces:
                    piece = tower.pieces[h.part]
                    axis = piece._placement[0][0]
                    a, b = sorted(
                        float((xyz(q) - xyz(piece.start)) @ axis) for q in (h.start, h.end)
                    )
                    d = h.diameter.si
                    # Unfold the two leg midplanes about the heel. Across the
                    # heel the gauge is the sum of the back gauges less t.
                    axes, shift, reversed_z = piece._placement
                    mid = (xyz(h.start) + xyz(h.end)) / 2 - xyz(piece.start) - shift
                    y, z = axes[1:] @ mid
                    gauge = float(y + z if reversed_z else y - z)
                    bores[h.part].append((gauge, (a + b) / 2, d))
                    events[h.part].extend(((a - d / 2, d), (b + d / 2, -d)))
        design = []
        for p in tower.pieces.values():
            section = p.section
            if not isinstance(section, EqualAngle):
                raise ValueError(f"{p.mark} is not an equal angle")
            loss = max(_deduction(bores[p.mark]), sum(hole.si for hole in self.holes))
            active = 0.0
            for _, change in sorted(events[p.mark]):
                active += change
                loss = max(loss, active)
            t = section.thickness
            flat = section.leg - t
            major, minor = section.moduli
            legs = (ends[p.mark].get("start"), ends[p.mark].get("end"))
            design.append(
                Member(
                    mark=p.mark,
                    one_leg=True if 1 in legs else None if None in legs else False,
                    role="leg" if p.role == "chord" else "brace",
                    effective=self.effective,
                    flat_width=flat,
                    net=net_area(
                        section.area, thickness=t, holes=(u.m(loss),) if loss else (), punched=False
                    ),
                    bending=Bending(
                        direct=self.direct,
                        cm=self.cm,
                        moments=(
                            u.n_m(major.si * self.bending.si),
                            u.n_m(minor.si * self.bending.si),
                        ),
                    ),
                    shear=u.n(self.shear.si * flat.si * t.si),
                    torsion=u.n_m(self.shear.si * section.torsion.si / t.si),
                )
            )
        return tuple(design)


def assess(
    response: Response, result: MemberResult, grade: type[Material], basis: Member
) -> list[Check]:
    piece = response.structure.pieces[result.mark]
    section = piece.section
    angle = 0.0
    if basis.bending is not None:
        angle = section.principal.angle.si
        if piece.inertia.yz != section.inertia.yz:
            angle = -angle
    panel = Panel(case=response.case.name, result=result, angle=angle)
    row = panel.row
    if not issubclass(grade, Steel):
        return [
            row("Steel member", "1", reason="Material is outside the steel rules", applicable=False)
        ]
    ends = end_cuts(result)
    pull = max(ends, key=lambda p: p.forces.axial.si)
    push = min(ends, key=lambda p: p.forces.axial.si)
    shear = max(ends, key=lambda p: math.hypot(p.forces.shear_y.si, p.forces.shear_z.si))
    twist = max(ends, key=lambda p: abs(p.forces.torsion.si))
    rows: list[Check] = []
    if not isinstance(basis.shear, AngleShear) and (
        shear.forces.shear_y.si or shear.forces.shear_z.si
    ):
        value = u.n(math.hypot(shear.forces.shear_y.si, shear.forces.shear_z.si))
        rows.append(
            row(
                "Shear",
                "Specified resultant limit",
                value,
                basis.shear,
                cut=shear,
                reason=None if basis.shear else "Supply applicable shear resistance",
            )
        )
    if twist.forces.torsion.si:
        rows.append(
            row(
                "Torsion",
                "Specified torque limit",
                abs(twist.forces.torsion),
                basis.torsion,
                cut=twist,
                reason=None if basis.torsion else "Supply applicable torsion resistance",
            )
        )
    is_angle = isinstance(section, (EqualAngle, UnequalAngle))
    ratio = None
    if isinstance(section, (EqualAngle, UnequalAngle)):
        rows.append(row("Minimum thickness", "3.3", u.mm(3), section.thickness))
        if basis.flat_width is not None:
            ratio = basis.flat_width.si / section.thickness.si
            rows.append(row("Flat width to thickness", "3.7.1", ratio, 25.0))
    elif isinstance(section, Pipe):
        rows.append(row("Minimum thickness", "3.3", u.mm(3), section.thickness))
    elif isinstance(section, Rectangle):
        rows.append(row("Minimum thickness", "3.3", u.mm(3), min(section.width, section.depth)))
    if piece.behavior is Behavior.TENSION_ONLY:
        if basis.role != "draw" or basis.slenderness is None:
            rows.append(
                row(
                    "Tension-only slenderness",
                    "3.4",
                    reason="Confirm draw detailing and specify L/r",
                )
            )
        else:
            rows.append(
                row("Minimum draw slenderness", "3.4", 300.0, basis.slenderness, strict=True)
            )
            rows.append(row("Maximum draw slenderness", "3.4", basis.slenderness, 500.0))
    elif push.forces.axial.si < 0:
        if basis.slenderness is None or basis.role is None:
            rows.append(
                row("Slenderness", "3.4", reason="Specify compression category and slenderness")
            )
        else:
            allowable = {"leg": 150.0, "brace": 200.0, "redundant": 250.0}[basis.role]
            rows.append(
                row(
                    "Slenderness",
                    "3.4",
                    basis.slenderness,
                    allowable,
                    inputs=(("Category", basis.role),),
                )
            )
    try:
        fy = grade.yield_strength
    except Missing as exc:
        return [*rows, row("Yield strength", "3", reason=str(exc))]
    if isinstance(basis.shear, AngleShear) and isinstance(section, (EqualAngle, UnequalAngle)):
        plane = basis.shear
        for i, clause in enumerate(("3.15-4", "3.15-5")):

            def shear_stress(p: Cut, index: int = i) -> float:
                return plane.stresses(section, p.forces)[index].si

            cut = max(ends, key=shear_stress)
            rows.append(
                row(
                    f"Angle shear, leg {i + 1}",
                    clause,
                    plane.stresses(section, cut.forces)[i],
                    fy * 0.58,
                    cut=cut,
                    inputs=(("First leg", plane.leg), ("Load offset", plane.offset)),
                )
            )
    t_limit = None
    if pull.forces.axial.si > 0:
        if basis.net is None or (is_angle and basis.one_leg is None):
            rows.append(
                row(
                    "Tension",
                    "3.10",
                    pull.forces.axial,
                    cut=pull,
                    reason="Specify critical net area and angle attachment",
                )
            )
        else:
            t_limit = tension(basis.net, yield_strength=fy, one_leg=bool(basis.one_leg))
            rows.append(
                row(
                    "Tension",
                    "3.10",
                    pull.forces.axial,
                    t_limit,
                    cut=pull,
                    inputs=(
                        ("Net area", basis.net),
                        ("Yield stress", fy),
                        ("One leg", str(bool(basis.one_leg))),
                    ),
                )
            )
    c_limit = None
    if push.forces.axial.si < 0:
        if basis.slenderness is None or (is_angle and (ratio is None or ratio > 25)):
            rows.append(
                row(
                    "Compression",
                    "3.6",
                    -push.forces.axial,
                    cut=push,
                    reason="Specify effective slenderness and a valid flat width for an angle",
                )
            )
        else:
            stress = angle_stress(ratio, yield_strength=fy, modulus=grade.modulus) if ratio else fy
            c_limit = compression(
                section.area,
                modulus=grade.modulus,
                yield_strength=stress,
                slenderness=basis.slenderness,
            )
            rows.append(
                row(
                    "Compression",
                    "3.6",
                    -push.forces.axial,
                    c_limit,
                    cut=push,
                    inputs=(
                        ("Area", section.area),
                        ("Modulus", grade.modulus),
                        ("Slenderness", basis.slenderness),
                        ("Column curve stress", stress),
                    ),
                )
            )
    bending = any(
        f.moment_y.si or f.moment_z.si
        for s in result.segments
        for x in s.stations
        for f in (s.at(x),)
    )
    if bending:
        bend = basis.bending
        if bend is None:
            return [
                *rows,
                row(
                    "Bending and axial force",
                    "3.12–3.14",
                    reason="Establish the principal bending resistances",
                ),
            ]
        if bend.moments:
            moments = bend.moments
        else:
            if is_angle and (
                ratio is None
                or ratio > 25
                or angle_stress(ratio, yield_strength=fy, modulus=grade.modulus) != fy
            ):
                return [
                    *rows,
                    row(
                        "Effective section",
                        "3.14.1",
                        reason="Establish effective section moment resistances",
                    ),
                ]
            s_major, s_minor = section.moduli
            moments = (u.n_m(s_major.si * fy.si), u.n_m(s_minor.si * fy.si))
        if t_limit or not c_limit:
            rows.append(panel.interaction(moments, t_limit))
        if c_limit:
            rows.extend(
                panel.compression(push, c_limit, moments, bend, piece, grade, response.order > 1)
            )
        if (pull.forces.axial.si > 0 and not t_limit) or (push.forces.axial.si < 0 and not c_limit):
            rows.append(
                row(
                    "Bending and axial force",
                    "3.12–3.13",
                    reason="Complete the applicable axial resistance",
                )
            )
    return rows
