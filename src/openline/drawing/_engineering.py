"""Engineering sheets built from physical cuts, simultaneous reactions and framing."""

from collections.abc import Callable
from html import escape
from itertools import pairwise
from typing import Any

import numpy as np

from openline import units as u
from openline.mechanical import connectivity
from openline.mechanical.results import Buckling, Envelope, Response
from openline.structures import Tower
from openline.structures._spatial import Array, xyz

from ._annotations import _AMBER, _INK, _MUTED, _TEAL, _number, _rule, _text, _trace
from ._sheet import Drawing, sheet
from ._structural import centerlines


def member(response: Response, mark: str) -> Drawing:
    """Signed local actions along one member. Each row has its own vertical scale."""
    result = response.member(mark)
    length = result.segments[-1].end.si
    case = response.case.name
    paths = [
        _text(40, 23, f"{case}   /   Order {response.order}", bold=True),
        _text(1155, 23, f"Local axes   /   Length {length:.3f} m", align="end"),
        _text(40, 65, "ACTION", color=_MUTED, size=15),
        _text(925, 65, "LOW", color=_MUTED, size=15, align="end"),
        _text(1145, 65, "HIGH", color=_MUTED, size=15, align="end"),
        _rule(40, 78, 1115),
    ]
    components = (
        ("Axial", "axial"),
        ("Shear y", "shear_y"),
        ("Shear z", "shear_z"),
        ("Torsion", "torsion"),
        ("Bending y", "moment_y"),
        ("Bending z", "moment_z"),
    )
    for j in range(5):
        x = 186.0 + 144 * j
        paths.extend(
            [
                _text(x, 65, f"{length * j / 4:.3g} m", align="middle", color=_MUTED, size=15),
                _rule(x, 78, 0, 660, "#e2eaee"),
            ]
        )
    # Insert stationary points exactly. Never interpolate across a load jump.
    samples = []
    for segment in result.segments:
        span = segment.end.si - segment.start.si
        stations = sorted(
            {*segment.stations, *(u.m(segment.start.si + span * i / 48) for i in range(1, 48))}
        )
        samples.append([(x.si, segment.at(x)) for x in stations])
    for j, (label, name) in enumerate(components):
        cy = 133 + j * 110
        unit = "kN" if j < 3 else "kN m"
        lines = [[(x, getattr(f, name).si / 1000) for x, f in line] for line in samples]
        points = [p for line in lines for p in line]
        lo = min(points, key=lambda p: p[1])
        hi = max(points, key=lambda p: p[1])
        scale = 39 / max(abs(lo[1]), abs(hi[1]), 1e-8)
        paths.extend(
            [
                _rule(40, cy + 55, 1115),
                _rule(186, cy, 576, 0, "#8ea7b4"),
                _text(40, cy - 3, label, bold=True),
                _text(40, cy + 19, unit, size=15, color=_MUTED),
            ]
        )
        last = None
        for line in lines:
            pts = [(186 + 576 * x / length, cy - scale * v) for x, v in line]
            if last and abs(last[1] - pts[0][1]) > 0.05:
                paths.append(_trace([last, pts[0]], _INK, "Station jump", 1.5))
            for (x, y), (a, b) in pairwise(pts):
                # Split each sign crossing to keep the fill on the correct side.
                mid = [(x, y)]
                if (y - cy) * (b - cy) < 0:
                    mid.append((x + (a - x) * (cy - y) / (b - y), cy))
                mid.append((a, b))
                for (x1, y1), (x2, y2) in pairwise(mid):
                    ink = _TEAL if y1 + y2 <= 2 * cy else _AMBER
                    paths.append(
                        f'<path d="M{x1:.2f},{cy}V{y1:.2f}L{x2:.2f},{y2:.2f}V{cy}Z" '
                        f'fill="{ink}" fill-opacity=".14"/>'
                    )
            paths.append(_trace(pts, _INK, label))
            last = pts[-1]
        constant = abs(hi[1] - lo[1]) < 1e-8
        for tx, (station, value) in ((925, lo), (1145, hi)):
            ink = _MUTED if abs(value) < 1e-8 else (_TEAL if value > 0 else _AMBER)
            paths.extend(
                [
                    _text(tx, cy - 1, _number(value), color=ink, size=21, bold=True, align="end"),
                    _text(
                        tx,
                        cy + 22,
                        "uniform" if constant else f"at {station:.3f} m",
                        color=_MUTED,
                        size=15,
                        align="end",
                    ),
                ]
            )
            if not constant and abs(value) >= 1e-8:
                paths.append(
                    f'<circle cx="{186 + 576 * station / length}" cy="{cy - scale * value}" '
                    f'r="4" fill="{ink}" stroke="white"/>'
                )
    paths.append(
        _text(
            40,
            777,
            "Positive in teal, negative in orange. Each row is scaled separately. "
            "Station increases from the start of the member.",
            size=16,
            color=_MUTED,
        )
    )
    return sheet(
        f"{response.structure.name} / {mark}",
        "Member actions",
        1200,
        804,
        "".join(paths),
        f"Signed actions for {mark} under {case}",
    )


def foundation(envelope: Envelope, joint: str) -> Drawing:
    """Concurrent actions on one foundation. Directions are the negatives of the reactions."""
    first = envelope.responses[0]
    rows = []
    for r in envelope.responses:
        f = r.foundation(joint)
        rows.append(
            (
                r.case.name,
                tuple(
                    q.si / 1000
                    for q in (f.across, f.along, f.up, f.moment_across, f.moment_along, f.moment_up)
                ),
            )
        )
    maximum = max(1e-12, *(abs(q[2]) for _, q in rows))
    height = 260 + 74 * len(rows)
    paths = [
        _text(40, 25, "Structure on foundation", size=21, bold=True),
        _text(1160, 25, f"Order {first.order}   /   Positive up means uplift", align="end"),
        _text(40, 78, "CASE", color=_MUTED, size=15),
        _text(294, 78, "VERTICAL", color=_MUTED, size=15),
        _text(647, 66, "FORCE   /   kN", color=_MUTED, size=15, align="middle"),
        _text(1015, 66, "MOMENT   /   kN m", color=_MUTED, size=15, align="middle"),
        _rule(40, 114, 1120),
        _rule(380, 114, 0, 74 * len(rows)),
    ]
    for i in range(6):
        paths.append(_text(565 + 119 * i, 98, ("Across", "Along", "Up")[i % 3], align="end"))
    for j, (name, q) in enumerate(rows):
        y = 151 + 74 * j
        tone = _AMBER if q[2] > 0 else _TEAL
        width = 87 * abs(q[2]) / maximum
        label = name if len(name) <= 22 else f"{name[:19]}..."
        paths.extend(
            [
                _text(40, y + 6, label, bold=True),
                _rule(40, y + 37, 1120),
                f'<rect x="{380 - width if q[2] < 0 else 380}" y="{y - 9}" '
                f'width="{width}" height="18" fill="{tone}"><title>{escape(name)}</title></rect>',
            ]
        )
        for i, value in enumerate(q):
            paths.append(
                _text(
                    565 + i * 119,
                    y + 6,
                    _number(value),
                    align="end",
                    bold=i == 2,
                    color=tone if i == 2 else _INK,
                    size=18,
                )
            )
    paths.extend(
        [
            _text(
                40,
                height - 90,
                "Downward bearing in teal, uplift in orange. "
                "Bars use a common scale. Moments are about the joint datum.",
                color=_MUTED,
            ),
            _text(
                40,
                height - 49,
                "Each row is one simultaneous set of actions. "
                "Use the complete row for a foundation check.",
                bold=True,
            ),
        ]
    )
    return sheet(
        f"{first.structure.name} / {joint}",
        "Foundation actions",
        1200,
        height,
        "".join(paths),
        "Six components on the foundation for each load case.",
    )


def _projection(
    points: Array, axis: int, x: float, width: float
) -> Callable[[Array], tuple[float, float]]:
    extents = points[:, [axis, 2]]
    mid = (extents.max(axis=0) + extents.min(axis=0)) / 2
    scale = 1 / max(*(np.ptp(extents, axis=0) / [width, 550]), 1e-12)

    def project(p: Array) -> tuple[float, float]:
        return float(x + (p[axis] - mid[0]) * scale), float(379 - (p[2] - mid[1]) * scale)

    return project


def buckling(result: Buckling, *, mode: int = 1) -> Drawing:
    """First positive mode is 1. Shape amplitude is arbitrary and shared by both views."""
    if type(mode) is not int or not 1 <= mode <= len(result.factors):
        raise ValueError("select an available positive buckling mode, starting at 1")
    shape = result.modes[mode - 1]
    response = result.response
    factor = result.factors[mode - 1]
    original = centerlines(shape, 0)
    unit = centerlines(shape, 1)
    span = float(np.max(np.ptp(np.vstack(list(original.values())), axis=0)))
    peak = max(float(np.max(np.linalg.norm(unit[k] - v, axis=1))) for k, v in original.items())
    if peak < 1e-12:
        raise ValueError("a purely rotational mode has no centerline to draw")
    moved = centerlines(shape, 0.09 * span / peak)
    all_points = np.vstack([*original.values(), *moved.values()])
    tone = _AMBER if factor < 1 else _TEAL
    paths = [
        _text(40, 25, response.case.name, size=20, bold=True),
        _text(
            1160,
            25,
            f"Mode {mode}   /   Divisions per interval   {response.divisions}",
            align="end",
        ),
        _rule(40, 52, 1120),
        _rule(835, 75, 0, 601),
    ]
    for axis, mid, width, title in ((0, 281, 474, "ACROSS"), (1, 685, 235, "ALONG")):
        project = _projection(all_points, axis, mid, width)
        paths.append(_text(mid, 84, title, color=_MUTED, align="middle", size=15))
        for group, color, weight in ((original, "#b4c5ce", 1.3), (moved, _TEAL, 1.5)):
            for mark, line in group.items():
                paths.append(_trace([project(p) for p in line], color, mark, weight))
    paths.extend(
        [
            _text(870, 105, "ELASTIC FACTOR", color=_MUTED, size=16),
            _text(868, 165, f"{factor:.5g}", color=tone, size=50, bold=True),
            _text(
                870,
                205,
                "Below reference load" if factor < 1 else "At or above reference",
                color=tone,
                bold=True,
                size=19,
            ),
            _text(870, 256, "Linearized buckling under"),
            _text(870, 281, "proportional loading."),
            _text(
                870,
                316,
                f"Fixed {result.preload.case.name[:22]}"
                if result.preload
                else "Check strength separately.",
            ),
            _rule(870, 353, 290),
            _text(870, 398, "MODE", color=_MUTED, size=15),
            _text(1155, 398, "FACTOR", align="end", color=_MUTED, size=15),
        ]
    )
    start = max(0, mode - 5)
    for n, value in enumerate(result.factors[start : start + 5], start):
        y = 442 + (n - start) * 45
        paths.extend(
            [
                _text(870, y, str(n + 1), bold=n + 1 == mode),
                _text(
                    1155,
                    y,
                    f"{value:.6g}",
                    align="end",
                    bold=n + 1 == mode,
                    color=_AMBER if value < 1 else _INK,
                ),
            ]
        )
    paths.extend(
        [
            _rule(40, 694, 1120),
            _text(
                40,
                735,
                "Gray shows the undeformed axes. "
                "Teal shows the mode at arbitrary amplitude. Either sign is equivalent.",
                color=_MUTED,
            ),
        ]
    )
    return sheet(
        response.structure.name,
        "Elastic buckling",
        1200,
        765,
        "".join(paths),
        f"Mode {mode} under {response.case.name}, factor {factor:g}",
    )


def gaps(tower: Tower[Any]) -> Drawing:
    """Locate open ends and joints without a path to steel before analysis."""
    graph = connectivity(tower)
    lines = {k: [xyz(p.start), xyz(p.end)] for k, p in tower.pieces.items()}
    joints = {j.mark: xyz(j.point) for j in tower.connections}
    points = np.vstack([*lines.values(), *joints.values()])
    paths = [
        _text(40, 24, "Working lines and documented attachments", size=20, bold=True),
        _text(1160, 24, "Geometry only", align="end", color=_MUTED),
        _rule(40, 52, 1120),
        _rule(835, 75, 0, 601),
    ]
    for axis, mid, width, title in ((0, 280, 454, "ACROSS"), (1, 680, 240, "ALONG")):
        project = _projection(points, axis, mid, width)
        paths.append(_text(mid, 84, title, align="middle", color=_MUTED, size=15))
        for mark, line in lines.items():
            paths.append(_trace([project(x) for x in line], "#829eac", mark, 1.15))
        for end in graph.open_ends:
            x, y = project(lines[end.member][0 if end.at == "start" else 1])
            tag = escape(f"{end.member} {end.at}")
            paths.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4.3" fill="white" '
                f'stroke="{_AMBER}" stroke-width="2"><title>{tag}</title></circle>'
            )
        for mark in graph.unattached:
            x, y = project(joints[mark])
            paths.append(
                f'<rect x="{x - 5:.2f}" y="{y - 5:.2f}" width="10" height="10" '
                f'fill="{_TEAL}" stroke="white"><title>{escape(mark)}</title></rect>'
            )
    paths.extend([_text(870, 105, "CONNECTION REVIEW", color=_MUTED, size=15)])
    for j, (number, label, tone) in enumerate(
        (
            (len(graph.open_ends), "Open ends", _AMBER),
            (len(graph.unattached), "Joints without a steel path", _TEAL),
            (len(graph.unconnected), "Members with no joints", _INK),
        )
    ):
        y = 168 + 124 * j
        paths.extend(
            [
                _text(870, y, str(number), size=44, bold=True, color=tone),
                _text(870, y + 33, label, size=18),
                _rule(870, y + 56, 290),
            ]
        )
    paths.extend(
        [
            _text(870, 523, "Rings mark open ends.", color=_AMBER, bold=True),
            _text(870, 555, "Squares mark isolated joints.", color=_TEAL, bold=True),
            _text(870, 604, "Projected locations may overlap."),
            _text(870, 633, "Counts use physical marks."),
            _rule(40, 694, 1120),
            _text(
                40,
                735,
                "Confirm each connection against the steel detail. "
                "A crossing or a shared plate alone cannot establish stiffness.",
                color=_MUTED,
            ),
        ]
    )
    return sheet(tower.name, "Connection audit", 1200, 765, "".join(paths), "Framing connectivity")
