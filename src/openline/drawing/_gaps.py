"""Show the connectivity of a structure drawing."""

from collections.abc import Callable
from html import escape
from typing import Any

import numpy as np

from openline.structures import Structure, connectivity
from openline.structures.spatial import Array, xyz

from ._sheet import Drawing, sheet

_INK = "#18384b"
_TEAL = "#00746d"
_AMBER = "#b4491e"
_RULE = "#c7d6dd"
_MUTED = "#476578"


def _text(
    x: float,
    y: float,
    label: str,
    *,
    color: str = _INK,
    size: int = 17,
    align: str = "start",
    bold: bool = False,
) -> str:
    weight = "bold" if bold else "normal"
    return (
        f'<text x="{x:g}" y="{y:g}" text-anchor="{align}" '
        f'style="fill:{color};font-size:{size}px;font-weight:{weight}">'
        f"{escape(label)}</text>"
    )


def _rule(x: float, y: float, w: float, h: float = 0, color: str = _RULE) -> str:
    return f'<path d="M{x:g},{y:g}l{w:g},{h:g}" stroke="{color}"/>'


def _trace(points: list[tuple[float, float]], color: str, title: str, width: float = 2) -> str:
    path = "L".join(f"{x:.3f},{y:.3f}" for x, y in points)
    return (
        f'<path d="M{path}" fill="none" stroke="{color}" '
        f'stroke-width="{width:g}" stroke-linejoin="round">'
        f"<title>{escape(title)}</title></path>"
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


def gaps(structure: Structure[Any]) -> Drawing:
    """Locate open ends and joints without a path to a member."""
    graph = connectivity(structure)
    lines = {k: [xyz(p.start), xyz(p.end)] for k, p in structure.working_lines.items()}
    joints = {j.mark: xyz(j.point) for j in structure.connections}
    points = np.vstack([*lines.values(), *joints.values()])
    paths = [
        _text(40, 24, "Working lines and connections", size=20, bold=True),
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
            (len(graph.unattached), "Joints without a member path", _TEAL),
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
                "Crossing lines alone do not indicate a joint.",
                color=_MUTED,
            ),
        ]
    )
    return sheet(
        structure.name, "Connection audit", 1200, 765, "".join(paths), "Framing connectivity"
    )
