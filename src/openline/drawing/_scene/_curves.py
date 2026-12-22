"""Shared coordinates, section frames and chord-controlled catenary sampling."""

import math
from itertools import pairwise

import numpy as np
import numpy.typing as npt

from openline import mechanical
from openline.geometry import SpanWire
from openline.structures.geometry import Point
from openline.structures.schedule import Tube
from openline.units import m

type Array = npt.NDArray[np.float64]


def xyz(p: Point) -> Array:
    return np.array((p.across.si, p.along.si, p.height.si), dtype=np.float64)


def unit(v: Array) -> Array:
    size = np.linalg.norm(v, axis=-1, keepdims=True)
    if np.any(size == 0):
        raise ValueError("degenerate direction")
    return v / size


def basis(axis: Array) -> Array:
    """A right-handed basis with its third column along the given unit vector."""
    first = unit(np.cross(np.eye(3)[np.argmin(np.abs(axis))], axis))
    return np.column_stack((first, np.cross(axis, first), axis))


def frames(path: Array, closed: bool) -> tuple[Array, Array]:
    """Parallel transport along the centerline and spread any loop twist over arc length."""
    edges = np.diff(np.vstack((path, path[0])) if closed else path, axis=0)
    directions = unit(edges)
    if closed:
        tangent = unit(directions + np.roll(directions, 1, axis=0))
    else:
        tangent = unit(
            np.vstack((directions[0], directions)) + np.vstack((directions, directions[-1]))
        )
    # Rodrigues' shortest-arc rotation from each tangent to the next.
    t = np.vstack((tangent, tangent[0])) if closed else tangent
    dot = np.sum(t[:-1] * t[1:], axis=1)
    if np.any(dot <= -1 + 1e-12):
        raise ValueError("a tube cannot reverse direction at a station")
    u = np.empty_like(t)
    u[0] = basis(t[0])[:, 0]
    for i, cosine in enumerate(dot):
        # The transported vector stays perpendicular to the new tangent.
        u[i + 1] = u[i] - (u[i] @ t[i + 1]) / (1 + cosine) * (t[i] + t[i + 1])
    if closed:
        twist = math.atan2(np.cross(u[-1], u[0]) @ t[0], u[-1] @ u[0])
        distance = np.cumsum(np.linalg.norm(edges, axis=1))
        angles = (np.r_[0, distance[:-1]] * (twist / distance[-1]))[:, None]
        u = np.cos(angles) * u[:-1] + np.sin(angles) * np.cross(tangent, u[:-1])
    return tangent, unit(u)


def wire_path(wire: SpanWire, shape: Tube, error: float) -> Array:
    """Limit linear interpolation error to max(abs(y'')) * step**2 / 8.

    Keep all existing knots including exact accessory locations. Evaluate any new
    stations on the same analytic catenary used for mechanical calculations.
    """
    c = wire.tension.si / mechanical.weight(wire.conductor).si
    curvature = math.cosh(wire.span.si / (2 * c)) / c
    step = math.sqrt(8 * error / curvature)
    if step < wire.span.si / 1_000_000:
        raise ValueError("scene tolerance requires more than one million wire intervals")
    result = [xyz(shape.path[0])]
    for a, b in pairwise(shape.path):
        length = (b.along - a.along).si
        count = max(1, math.ceil(length / step))
        start = (a.along - wire.start.along).si
        result.extend(xyz(wire.at(m(start + length * i / count))) for i in range(1, count))
        result.append(xyz(b))
    return np.asarray(result)
