"""Coordinates and local section frames shared by structural geometry and quantities."""

import math

import numpy as np
import numpy.typing as npt

from openline.structures.geometry import Point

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


def prism_frame(points: Array) -> tuple[Array, Array]:
    """Use the first edge and extrusion to recognize the same profile in any orientation."""
    local = points - points[0]
    x = unit(local[1])
    y = unit(np.cross(local[-1], x))
    rotation = np.column_stack((x, y, np.cross(x, y)))
    return local @ rotation, rotation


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


def section_axes(path: Array, radii: Array, closed: bool) -> tuple[Array, Array]:
    """Oriented radius vectors of the circular sections used by the ruled solid."""
    tangent, first = frames(path, closed)
    return first * radii[:, None], np.cross(tangent, first) * radii[:, None]
