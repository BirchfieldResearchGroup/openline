"""Work-conjugate bearing displacements and restoring forces at joint datums."""

from bisect import bisect_right
from typing import Any

import numpy as np
from scipy import sparse  # type: ignore[import-untyped]

from openline import units as u
from openline.records import Missing
from openline.structures._spatial import Array
from openline.structures.foundations import Bearing, SoilCurve

from ..results import BearingResult
from .model import Model


def branch(curve: SoilCurve, x: float) -> tuple[float, float]:
    """Interpolate within measured bounds. At the origin start on the stiffer side."""
    p = curve.points
    if not p[0][0].si <= x <= p[-1][0].si:
        raise Missing(f"bearing displacement {x:g} m outside the supplied soil curve")
    k = bisect_right(p, x, key=lambda row: row[0].si)
    i = min(k, len(p) - 1)

    def slope(j: int) -> float:
        (x1, f1), (x2, f2) = p[j - 1], p[j]
        return (f2.si - f1.si) / (x2.si - x1.si)

    tangent = slope(i)
    if x == 0 and 1 < i < len(p) and p[i - 1][0].si == 0:
        return 0.0, max(slope(i - 1), tangent)
    return p[i - 1][1].si + tangent * (x - p[i - 1][0].si), tangent


def _law(bearing: Bearing, x: float) -> tuple[float, float]:
    k = bearing.stiffness
    return branch(k, x) if isinstance(k, SoilCurve) else (k.si * x, k.si)


def results(model: Model, motion: Array) -> tuple[BearingResult, ...]:
    """Recover signed point actions using the same law as the tangent."""
    marks = {j: mark for mark, j in model.joints.items()}
    states = []
    for j, row, bearing in model.bearings:
        x = float(row @ motion[j : j + 6])
        force, tangent = _law(bearing, x)
        states.append(
            BearingResult(
                joint=marks[j],
                bearing=bearing,
                displacement=u.m(x),
                force=u.n(force),
                tangent=u.n_per_m(tangent),
            )
        )
    return tuple(states)


def ground(model: Model, motion: Array) -> tuple[Array, Any]:
    """Direct springs, release springs and all rigid-footing bearings."""
    forces = model.springs * motion
    k = sparse.diags(model.springs, format="csc")
    if model.bearings:
        blocks: dict[int, Array] = {}
        for j, row, bearing in model.bearings:
            x = float(row @ motion[j : j + 6])
            f, t = _law(bearing, x)
            forces[j : j + 6] += row * f
            blocks.setdefault(j, np.zeros((6, 6)))
            blocks[j] += t * np.outer(row, row)
        r, c = np.indices((6, 6))
        indices = np.array(list(blocks))[:, None, None]
        k += sparse.coo_matrix(
            (
                np.stack(tuple(blocks.values())).ravel(),
                ((r + indices).ravel(), (c + indices).ravel()),
            ),
            shape=k.shape,
        ).tocsc()
    return forces, k
