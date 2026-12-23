"""Structural sheets and the shared deformed centerlines used in 3D."""

import math
from collections import defaultdict
from html import escape
from typing import Literal

import numpy as np

from openline.limits.results import Checks, Status
from openline.mechanical.results import Mode, Response
from openline.structures._spatial import Array, xyz

from ._annotations import _number, _rule, _text
from ._sheet import Drawing, sheet

_TENSION = 0x00776E
_COMPRESSION = 0xBE4A19
_UNKNOWN = 0x8D9EAA
_INK = 0x254E64
_PROJECTION = np.array([[0.8660254, -0.5, 0.0], [0.17101, 0.296198, -0.939693]])


def centerlines(result: Response | Mode, scale: float) -> dict[str, Array]:
    """Deform each physical member independently through its actual stations."""
    if not math.isfinite(scale) or scale < 0:
        raise ValueError("scale must be finite and nonnegative")
    lines: dict[str, list[Array]] = defaultdict(list)
    for segment in result.curves:
        piece = result.structure.pieces[segment.member]
        first = xyz(piece.centroid(segment.start))
        last = xyz(piece.centroid(segment.end))
        original = np.linspace(first, last, len(segment.points))
        displaced = np.array([xyz(p) for p in segment.points])
        path = original + scale * (displaced - original)
        lines[segment.member].append(path[1:] if lines[segment.member] else path)
    return {k: np.vstack(v) for k, v in lines.items()}


def colors(checks: Checks) -> dict[str, int]:
    """An exceeded limit stays visible even with other missing checks."""
    result = {}
    for mark in checks.structure.pieces:
        member = checks.member(mark)
        status = member.status
        if status is Status.FAIL:
            result[mark] = _COMPRESSION
        elif status is not Status.PASS:
            result[mark] = _UNKNOWN
        else:
            ratio = member.utilization or 0.0
            result[mark] = 0x5087B0 if ratio < 0.5 else _TENSION if ratio < 0.9 else 0xD68F00
    return result


def _path(points: Array, color: int, width: float, title: str) -> str:
    d = "L".join(f"{x:.2f},{y:.2f}" for x, y in points)
    return (
        f'<path d="M{d}" fill="none" stroke="#{color:06x}" stroke-width="{width:.2f}" '
        f'stroke-linejoin="round"><title>{escape(title)}</title></path>'
    )


def _view(
    result: Response | Mode,
    title: str,
    legend: str,
    *,
    scale: float = 0,
    palette: dict[str, int] | None = None,
    values: dict[str, float] | None = None,
    unit: str = "",
    arrows: Literal["applied", "reaction"] | None = None,
    description: str | None = None,
) -> Drawing:
    tower = result.structure
    lines = centerlines(result, scale)
    original = centerlines(result, 0) if scale else lines
    bounds = np.vstack([*lines.values(), *original.values()]) @ _PROJECTION.T
    middle = (bounds.min(axis=0) + bounds.max(axis=0)) / 2
    factor = 1 / max(*(np.ptp(bounds, axis=0) / [820, 680]), 1e-12)

    def project(points: Array) -> Array:
        return np.asarray(
            (points @ _PROJECTION.T - middle) * factor + np.array([550.0, 408.0]), dtype=float
        )

    case = description or (result.case.name if isinstance(result, Response) else "Normalized shape")
    paths = [
        f'<text x="40" y="15" font-size="18">{escape(case)}</text>',
        f'<text x="1060" y="15" text-anchor="end" font-size="16">{escape(legend)}</text>',
    ]
    if scale:
        paths.extend(
            _path(project(points), 0xCAD4D9, 1.0, mark) for mark, points in original.items()
        )
    largest = max(map(abs, values.values()), default=0.0) if values else 0.0
    if values:
        for x, caption, mark in (
            (40, "Minimum", min(values, key=values.__getitem__)),
            (560, "Maximum", max(values, key=values.__getitem__)),
        ):
            tone = palette[mark] if palette else _INK
            paths.append(
                f'<path d="M{x},807h26" stroke="#{tone:06x}" stroke-width="5"/>'
                f'<text x="{x + 39}" y="813" font-size="18">{caption}   '
                f"{escape(mark)}   {values[mark]:.4g} {unit}</text>"
            )
    for mark, points in lines.items():
        color = palette[mark] if palette else _INK
        width = 1.9
        label = mark
        if values:
            value = values[mark]
            label += f"  {value:.4g} {unit}"
            if largest:
                width = 1.0 + 4.0 * math.sqrt(abs(value) / largest)
        paths.append(_path(project(points), color, width, label))
    height = 850
    if arrows and isinstance(result, Response):
        joints = {j.mark: xyz(j.point) for j in tower.connections}
        # Compare actual forces. Each distributed load is shown by its
        # resultant at midspan, not by the finite-element equivalent couples.
        arrows_at: list[tuple[str, Array, Array, int]] = []
        at_joints = result.reactions if arrows == "reaction" else result.loads
        for r in at_joints:
            arrows_at.append(
                (
                    r.joint,
                    joints[r.joint],
                    np.array([r.across.si, r.along.si, r.up.si]),
                    _COMPRESSION,
                )
            )
        if arrows == "applied":
            for f in result.concentrated:
                piece = tower.pieces[f.member]
                arrows_at.append(
                    (
                        f.member,
                        xyz(piece.centroid(f.station)),
                        np.array([f.across.si, f.along.si, f.up.si]),
                        _COMPRESSION,
                    )
                )
            for q in result.distributed:
                piece = tower.pieces[q.member]
                arrows_at.append(
                    (
                        q.member,
                        xyz(piece.centroid(piece.working_length / 2)),
                        piece.working_length.si * np.array([q.across.si, q.along.si, q.up.si]),
                        _TENSION,
                    )
                )
        maximum = max((float(np.linalg.norm(f)) for _, _, f, _ in arrows_at), default=0.0)
        labels: list[tuple[float, float]] = []
        for mark, position, force, tone in arrows_at:
            tip = project(position)
            vector = _PROJECTION @ force
            size = np.linalg.norm(vector)
            if not size:
                continue
            direction = vector / size
            start = tip - 60 * vector / maximum
            side = 4 * np.array([-direction[1], direction[0]])
            base = tip - direction * min(10.0, float(size / maximum * 30))
            label = mark + "  " + ", ".join(f"{v / 1000:.4g}" for v in force) + " kN"
            paths.append(
                _path(np.array([start, tip, base + side, tip, base - side]), tone, 3.0, label)
            )
            if len(arrows_at) <= 20:
                label_x = float(start[0]) + (21 if direction[0] < 0 else -21)
                y = float(start[1]) - 10
                while any(abs(label_x - a) < 60 and abs(y - b) < 21 for a, b in labels):
                    y += 23
                labels.append((label_x, y))
                paths.append(
                    f'<text class="ol-label" x="{label_x:.1f}" y="{y:.1f}">{escape(mark)}</text>'
                )
        if 0 < len(arrows_at) <= 10:
            columns = (
                ("Mark", 40),
                ("Source", 210),
                ("Across kN", 620),
                ("Along kN", 830),
                ("Up kN", 1060),
            )
            for heading, x0 in columns:
                paths.append(
                    _text(x0, 838, heading, align="start" if x0 < 600 else "end", bold=True)
                )
            for index, (mark, _, force, tone) in enumerate(arrows_at):
                y = 882 + 41 * index
                origin = (
                    "Reaction"
                    if arrows == "reaction"
                    else "Distributed"
                    if tone == _TENSION
                    else "Point"
                )
                paths.extend(
                    [
                        _rule(40, y - 28, 1020),
                        _text(40, y, mark, bold=True),
                        _text(210, y, origin, color=f"#{tone:06x}"),
                    ]
                )
                for k, value in enumerate(force):
                    paths.append(_text(620 + 210 * k, y, _number(value / 1000), align="end"))
            height = 874 + 41 * len(arrows_at)
    return sheet(tower.name, title, 1100, height, "".join(paths), f"{case}. {legend}")


def deformed(response: Response, *, scale: float = 1.0) -> Drawing:
    """Displaced member axes against their original positions."""
    return _view(response, "Deformation", f"Displacements scaled by {scale:g}", scale=scale)


def mode(shape: Mode, *, scale: float = 1.0) -> Drawing:
    """A buckling, vibration or mechanism shape at arbitrary scale."""
    legend = f"{shape.frequency}" if shape.frequency else "Relative motion"
    return _view(shape, "Mode shape", legend, scale=scale)


def axial(response: Response) -> Drawing:
    """Color by sign and size by the largest absolute axial force on each member."""
    values = {m.mark: m.axial.si / 1e3 for m in response.members}
    palette = {
        k: (_TENSION if f > 0 else _COMPRESSION if f < 0 else _UNKNOWN) for k, f in values.items()
    }
    return _view(
        response,
        "Axial force",
        "Teal tension, orange compression, width by magnitude",
        palette=palette,
        values=values,
        unit="kN",
    )


def moment(response: Response, *, axis: Literal["y", "z"] = "z") -> Drawing:
    """Size each member by its largest bending moment along its length."""
    if axis not in ("y", "z"):
        raise ValueError("choose the local y or z axis")
    values = {
        m.mark: max(
            (s.peak(axis).si / 1000 for s in m.segments),
            key=abs,
        )
        for m in response.members
    }
    return _view(
        response,
        "Bending moment",
        f"Peak moment about local {axis}",
        values=values,
        unit="kN m",
    )


def loads(response: Response) -> Drawing:
    """Applied force vectors. Teal represents each distributed force at midspan."""
    return _view(
        response,
        "Applied forces",
        "Orange point forces, teal line resultants. Couples omitted.",
        arrows="applied",
    )


def reactions(response: Response) -> Drawing:
    """Foundation forces acting on the structure at a common scale."""
    return _view(response, "Reactions", "Foundation forces, arrows to scale", arrows="reaction")


def utilization(checks: Checks) -> Drawing:
    """Governing member utilization across the requested cases."""
    if not checks.responses:
        raise ValueError("need a solved case to draw utilization")
    failed = sum(c.kind == "member" for c in checks.failed)
    missing = sum(c.kind == "member" for c in checks.missing)
    return _view(
        checks.responses[0],
        "Member utilization",
        "Blue <50%, teal <90%, gold to limit, orange failed, gray unknown",
        palette=colors(checks),
        description=(f"{len(checks.responses)} cases, {failed} failed, {missing} missing"),
    )
