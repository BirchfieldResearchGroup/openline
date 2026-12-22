"""Member checks on installed axes and unsupported panels."""

from __future__ import annotations

import math
from typing import Literal

from openline import units as u
from openline.materials import Material, Steel
from openline.mechanical.results import Forces, MemberResult, Response
from openline.records import Missing, Record
from openline.structures.members import Behavior
from openline.structures.schedule import Piece
from openline.structures.sections import EqualAngle, Pipe, Rectangle, UnequalAngle

from .._validation import fraction, positive
from ..results import Check
from ._equations import angle_stress, compression, tension
from ._panel import Bending, Cut, Panel, end_cuts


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
    bracing: tuple[u.Length, ...] = ()
    """Intermediate brace stations included in the panel end moment check.
    Use governing slenderness and effective lengths for the whole mark."""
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
        if any(not isinstance(x, u.Length) or not 0 < x.si < math.inf for x in self.bracing):
            raise ValueError("specify positive finite bracing stations")
        if tuple(sorted(set(self.bracing))) != self.bracing:
            raise ValueError("bracing stations must be distinct and increasing")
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
        if self.bracing and self.bracing[-1] >= piece.working_length:
            raise ValueError("bracing stations must be interior")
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
    panel = Panel(case=response.case.name, result=result, angle=angle, bracing=basis.bracing)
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
