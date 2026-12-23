"""Physical design panels and point brace demands, independent of mesh density."""

import math
from collections import defaultdict
from dataclasses import replace
from itertools import pairwise
from typing import Any

import numpy as np

from openline import units as u
from openline.materials import Material
from openline.mechanical.loads import Load
from openline.mechanical.results import MemberResult, Response
from openline.structures import Tower
from openline.structures.connections import Brace

from ..results import Check
from ._members import Member, assess

type Supports = dict[float, list[tuple[str, Brace]]]


def restraints(tower: Tower[Any]) -> dict[str, Supports]:
    result: dict[str, Supports] = defaultdict(dict)
    for joint in tower.connections:
        for i in joint.members:
            if i.brace:
                x = round(joint.station(tower.pieces[i.member]).si, 9)
                result[i.member].setdefault(x, []).append((joint.mark, i.brace))
    return result


def panels(
    response: Response,
    result: MemberResult,
    grade: type[Material],
    basis: Member,
    supports: Supports,
    transfers: dict[tuple[str, str], Load],
    shear_limit: u.Stress | None,
) -> list[Check]:
    """Use the actual unbraced length on each side of every physical restraint."""
    if basis.effective is None:
        return assess(response, result, grade, basis)
    piece = response.structure.pieces[result.mark]
    end = piece.working_length.si
    axes = [
        [
            0.0,
            *(x for x, rows in sorted(supports.items()) if any(getattr(b, axis) for _, b in rows)),
            end,
        ]
        for axis in ("major", "minor")
    ]
    boundaries = sorted(set(axes[0]).union(axes[1]))
    checks = []
    for lo, hi in pairwise(boundaries):
        segments = tuple(s for s in result.segments if lo < (s.start.si + s.end.si) / 2 < hi)
        if (
            not segments
            or abs(segments[0].start.si - lo) > 1e-8
            or abs(segments[-1].end.si - hi) > 1e-8
        ):
            raise ValueError(f"brace does not coincide with a solved station on {result.mark}")
        lengths = [
            u.m(k * next(b - a for a, b in pairwise(points) if a <= lo and hi <= b))
            for k, points in zip(basis.effective, axes, strict=True)
        ]
        bending = (
            replace(basis.bending, lengths=(lengths[0], lengths[1])) if basis.bending else None
        )
        slenderness = max(x.si / r.si for x, r in zip(lengths, piece.section.radii, strict=True))
        design = replace(basis, effective=None, slenderness=slenderness, bending=bending)
        rows = assess(response, replace(result, segments=segments), grade, design)
        for row in rows:
            checks.append(
                replace(
                    row,
                    inputs=(
                        (
                            *row.inputs,
                            ("Panel start", u.m(lo)),
                            ("Panel end", u.m(hi)),
                            ("Major KL", lengths[0]),
                            ("Minor KL", lengths[1]),
                        )
                    ),
                )
            )
    # AISC 360-16 Appendix 6 point-brace screen, ASD (Omega = 2).
    # The supplied stiffness includes the supporting framing in series.
    for x, items in supports.items():
        for mark, brace in items:
            capacity = brace.force
            if brace.shear_area is not None and shear_limit is not None:
                capacity = u.n(brace.shear_area.si * shear_limit.si)
            push = 0.0
            for points, stiffness, axis in zip(
                axes, (brace.major, brace.minor), ("Major", "Minor"), strict=True
            ):
                if stiffness is None:
                    continue
                i = points.index(x)
                required = 0.0
                for left, right in pairwise(points[i - 1 : i + 2]):
                    demand = max(
                        max(0.0, -f.axial.si)
                        for s in result.segments
                        if left < (s.start.si + s.end.si) / 2 < right
                        for f in (s.first, s.last)
                    )
                    push = max(push, demand)
                    required = max(required, 16 * demand / (right - left))
                checks.append(
                    Check(
                        kind="connection",
                        mark=mark,
                        case=response.case.name,
                        rule=f"{axis} brace stiffness",
                        clause="Point restraint, A-6-4b",
                        demand=u.n_per_m(required),
                        resistance=stiffness,
                        inputs=(("Member", result.mark),),
                    )
                )
            force = transfers[mark, result.mark]
            _, y, z = piece._placement[0] @ np.array([force.across.si, force.along.si, force.up.si])
            angle = piece.section.principal.angle.si
            if piece.inertia.yz != piece.section.inertia.yz:
                angle = -angle
            c, s = math.cos(angle), math.sin(angle)
            # Restraint against bending about one axis takes shear normal to it.
            shear = math.hypot(
                c * z - s * y if brace.major else 0.0, c * y + s * z if brace.minor else 0.0
            )
            checks.append(
                Check(
                    kind="connection",
                    mark=mark,
                    case=response.case.name,
                    rule="Brace transfer",
                    clause="Solved transverse action",
                    demand=u.n(shear),
                    resistance=capacity,
                    reason="Specify brace shear resistance" if capacity is None else None,
                    load=force,
                    inputs=(("Member", result.mark),),
                )
            )
            checks.append(
                Check(
                    kind="connection",
                    mark=mark,
                    case=response.case.name,
                    rule="Brace strength",
                    clause="Point restraint, A-6-3",
                    demand=u.n(0.01 * push),
                    resistance=capacity,
                    reason="Specify brace shear resistance" if capacity is None else None,
                    inputs=(("Member", result.mark),),
                )
            )
    return checks
