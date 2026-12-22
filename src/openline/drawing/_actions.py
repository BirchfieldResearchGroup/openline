"""Joint transfers, wire positions and comparisons across meshes."""

import math
from collections.abc import Iterable

import numpy as np

from openline.mechanical.results import Response
from openline.structures._spatial import xyz

from ._annotations import _AMBER, _INK, _MUTED, _TEAL, _number, _rule, _text, _trace
from ._sheet import Drawing, sheet


def connection(response: Response, mark: str) -> Drawing:
    """All concurrent transfers from one joint to the members meeting there."""
    joint = response.connection(mark)
    height = 205 + 55 * len(joint.transfers)
    paths = [
        _text(40, 25, response.case.name, bold=True, size=21),
        _text(1160, 25, "Joint on member   /   Structure axes", align="end", color=_MUTED),
        _rule(40, 53, 1120),
        _text(40, 92, "Member", bold=True),
        _text(275, 92, "Axial kN", align="end", bold=True),
    ]
    for i, key in enumerate(("Fx", "Fy", "Fz", "Mx", "My", "Mz")):
        paths.append(
            _text(424 + i * 147, 92, f"{key} kN" + (" m" if i >= 3 else ""), align="end", bold=True)
        )
    for j, t in enumerate(joint.transfers):
        y = 145 + 55 * j
        f = t.load
        paths.extend(
            [
                _rule(40, y - 35, 1120),
                _text(40, y, t.member, bold=True),
                _text(
                    275,
                    y,
                    _number(t.axial.si / 1000),
                    align="end",
                    color=_TEAL if t.axial.si >= 0 else _AMBER,
                ),
            ]
        )
        for i, value in enumerate(
            (
                f.across.si,
                f.along.si,
                f.up.si,
                f.moment_across.si,
                f.moment_along.si,
                f.moment_up.si,
            )
        ):
            paths.append(_text(424 + i * 147, y, _number(value / 1000), align="end"))
    paths.extend(
        [
            _rule(40, height - 78, 1120),
            _text(
                40,
                height - 39,
                "Axial is local. X across, Y along, Z up. All moments act about the joint datum.",
                color=_MUTED,
            ),
        ]
    )
    return sheet(
        f"{response.structure.name} / {mark}",
        "Connection actions",
        1200,
        height,
        "".join(paths),
        "Simultaneous actions in member and structure axes.",
    )


def swing(response: Response) -> Drawing:
    """Installed and displaced bundle centers, mounting points and string tension."""
    if not response.supports:
        raise ValueError("the case needs a wire support")
    paths = [
        _text(40, 25, response.case.name, bold=True, size=21),
        _text(
            1160,
            25,
            "Gray installed center, teal loaded center, orange slack leg",
            align="end",
            color=_MUTED,
        ),
    ]
    for i, state in enumerate(response.supports):
        top = 55 + i * 325
        paths.extend(
            [
                _rule(40, top, 1120),
                _text(40, top + 48, " / ".join(state.support.joints), bold=True, size=20),
                _text(
                    40,
                    top + 97,
                    f"Swing   {math.degrees(state.swing.si):.4g} degrees",
                    bold=True,
                    color=_TEAL,
                ),
            ]
        )
        for j, force in enumerate(state.tensions):
            paths.append(
                _text(
                    40,
                    top + 140 + 32 * j,
                    f"Leg {j + 1}   {_number(force.si / 1000)} kN",
                    color=_TEAL if force.si else _AMBER,
                )
            )
        original, center = xyz(state.installed), xyz(state.position)
        paths.extend(
            [
                _text(40, top + 232, "Across / Along / Up in mm", color=_MUTED),
                _text(40, top + 265, " / ".join(_number(v * 1000) for v in center - original)),
            ]
        )
        if state.stays:
            peak = max(abs(s.axial.si) for s in state.stays)
            paths.append(
                _text(40, top + 300, f"Peak stay   {_number(peak / 1000)} kN", color=_MUTED)
            )
        points = np.array(
            [
                original,
                center,
                *map(xyz, state.pins),
                *map(xyz, state.mounts),
                *(xyz(s.anchor) for s in state.stays),
            ]
        )
        scale = 1 / max(float(np.max(np.ptp(points, axis=0) / [325, 325, 215])), 1e-8)
        relative = (points - (points.max(axis=0) + points.min(axis=0)) / 2) * scale
        for axis, label in enumerate(("Across", "Along")):
            middle = 575 + axis * 390
            paths.append(_text(middle, top + 37, label, align="middle", color=_MUTED))
            view = [(float(middle + p[axis]), float(top + 178 - p[2])) for p in relative]
            start, end = view[:2]
            pins = view[2 : 2 + len(state.pins)]
            first = 2 + len(state.pins)
            mounts = view[first : first + len(state.mounts)]
            for anchor, stay in zip(view[first + len(mounts) :], state.stays, strict=True):
                paths.append(
                    _trace(
                        [anchor, end],
                        _MUTED,
                        f"{stay.mark}   {_number(stay.axial.si / 1000)} kN",
                        2,
                    )
                )
            for k, tension in enumerate(state.tensions):
                paths.extend(
                    [
                        _trace(
                            [mounts[k], pins[k]], _TEAL if tension.si else _AMBER, f"Leg {k + 1}", 3
                        ),
                        _trace([pins[k], end], _INK, "Seat", 2),
                    ]
                )
            for x, y in mounts:
                paths.append(
                    f'<rect x="{x - 5:g}" y="{y - 5:g}" width="10" height="10" fill="{_INK}"/>'
                )
            for (x, y), color, size in ((start, _MUTED, 9), (end, _TEAL, 6)):
                paths.append(f'<circle cx="{x:g}" cy="{y:g}" r="{size}" fill="{color}"/>')
    return sheet(
        response.structure.name,
        "Wire support equilibrium",
        1200,
        75 + 325 * len(response.supports),
        "".join(paths),
        "Two elevations with the same scale per support. Movement across, along and up.",
    )


def convergence(responses: Iterable[Response], *, joint: str) -> Drawing:
    """Compare translations of the same joint as flexural intervals are refined."""
    series = sorted(responses, key=lambda r: r.divisions)
    if len({r.divisions for r in series}) != len(series) or len(series) < 2:
        raise ValueError("use at least two distinct meshes")
    first = series[0]
    if any(
        r.structure != first.structure or r.case != first.case or r.order != first.order
        for r in series
    ):
        raise ValueError("keep the structure, case and order fixed")
    paths = [
        _text(40, 25, first.case.name, bold=True, size=21),
        _text(1160, 25, f"Order {first.order}   /   Translation in mm", align="end", color=_MUTED),
    ]
    motions = 1000 * np.array(
        [[d.across.si, d.along.si, d.up.si] for d in (r.displacement(joint) for r in series)]
    )
    header = ("Divisions", "Across", "Along", "Up", "Change mm", "Residual")
    for k, text in enumerate(header):
        paths.append(_text(165 + k * 195, 91, text, bold=True, align="end"))
    for i, r in enumerate(series):
        y = 143 + i * 54
        paths.append(_rule(40, y - 33, 1120))
        change = float(np.linalg.norm(motions[i] - motions[i - 1])) if i else None
        values = [
            str(r.divisions),
            *(f"{x:.7g}" for x in motions[i]),
            f"{change:.5g}" if change is not None else "",
            f"{r.residual:.3g}",
        ]
        for k, value in enumerate(values):
            paths.append(
                _text(165 + k * 195, y, value, color=_TEAL if k == 4 else _INK, align="end")
            )
    height = 202 + 54 * len(series)
    paths.append(
        _text(
            40,
            height - 30,
            "Change is from the previous mesh. Residual measures equilibrium on each mesh.",
            color=_MUTED,
        )
    )
    return sheet(
        f"{first.structure.name} / {joint}",
        "Mesh convergence",
        1200,
        height,
        "".join(paths),
        "Joint translation and difference from the preceding mesh.",
    )
