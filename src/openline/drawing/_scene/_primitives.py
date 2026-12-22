"""Indexed triangle meshes in local coordinates, with hard edges on cut faces."""

import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from openline.structures._spatial import Array, basis, frames, unit

type Indices = npt.NDArray[np.int64]


@dataclass(frozen=True, slots=True)
class Mesh:
    points: Array
    normals: Array | None = None
    triangles: Indices | None = None


def sides(radius: float, tolerance: float) -> int:
    """Bound the sagitta without cancellation for small chord tolerances."""
    sine = math.sqrt(min(1.0, tolerance / (2 * radius)))
    if sine < math.sin(math.pi / (2 * 65536)):
        raise ValueError("scene tolerance requires more than 65536 sides per ring")
    return max(8, math.ceil(math.pi / (2 * math.asin(sine))))


def _cap(vertices: Array) -> Indices:
    """Clip ears in perimeter order, including the reentrant corner of an angle."""
    xy = vertices.tolist()
    order = list(range(len(xy)))
    faces: list[tuple[int, int, int]] = []

    def turn(a: int, b: int, c: int) -> float:
        x, y = xy[a]
        return float((xy[b][0] - x) * (xy[c][1] - y) - (xy[b][1] - y) * (xy[c][0] - x))

    while len(order) > 3:
        for i, b in enumerate(order):
            a, c = order[i - 1], order[(i + 1) % len(order)]
            if turn(a, b, c) <= 0:
                continue
            if any(
                turn(a, b, p) >= 0 and turn(b, c, p) >= 0 and turn(c, a, p) >= 0
                for p in order
                if p not in (a, b, c)
            ):
                continue
            faces.append((a, b, c))
            del order[i]
            break
        else:
            raise ValueError("cannot triangulate prism perimeter")
    if turn(*order) <= 0:
        raise ValueError("degenerate prism face")
    faces.append((order[0], order[1], order[2]))
    return np.asarray(faces, dtype=np.int64)


def prism(first: Array, axis: Array) -> Mesh:
    """Orient the end profiles outward. Each side has its own four sharp vertices."""
    count = len(first)
    normal = unit(np.cross(first, np.roll(first, -1, axis=0)).sum(axis=0))
    if normal @ axis < 0:
        first = first[::-1]
        normal = -normal
    if normal @ axis <= 0:
        raise ValueError("prism extrusion lies in its face")
    cap = _cap(first @ basis(normal)[:, :2])
    following = np.roll(first, -1, axis=0)
    walls = np.stack((first, following, following + axis, first + axis), axis=1)
    outward = unit(np.cross(following - first, axis))
    rim = np.broadcast_to(normal, first.shape)
    corners = np.arange(count, dtype=np.int64)[:, None, None] * 4 + 2 * count
    triangles = corners + np.array([[0, 1, 2], [0, 2, 3]])
    return Mesh(
        np.vstack((first, first + axis, walls.reshape(-1, 3))),
        np.vstack((-rim, rim, np.repeat(outward, 4, axis=0))),
        np.vstack((cap[:, ::-1], cap + count, triangles.reshape(-1, 3))),
    )


def revolve(profile: Array, count: int) -> Mesh:
    """Turn a meridian about local z, keeping the crease between successive flanks."""
    angles = np.arange(count) * (math.tau / count)
    radial = np.column_stack((np.cos(angles), np.sin(angles), np.zeros(count)))
    up = np.array([0.0, 0.0, 1.0])
    rings = profile[:, :1, None] * radial + profile[:, 1:, None] * up
    # Each flank has two rings of its own. At the axis, keep one triangle per sector.
    points = np.stack((rings[:-1], rings[1:]), axis=1)
    dr, dz = np.diff(profile, axis=0).T
    normals = unit(dz[:, None, None] * radial - dr[:, None, None] * up)
    a = np.arange(len(dr) * count, dtype=np.int64).reshape(-1, count)
    a += np.arange(len(dr), dtype=np.int64)[:, None] * count
    b = np.roll(a, -1, axis=1)
    first = np.stack((a, b, b + count), axis=2)[profile[:-1, 0] > 0]
    second = np.stack((a, b + count, a + count), axis=2)[profile[1:, 0] > 0]
    return Mesh(
        points.reshape(-1, 3),
        np.repeat(normals, 2, axis=0).reshape(-1, 3),
        np.concatenate((first, second)).reshape(-1, 3),
    )


def sweep(path: Array, radii: Array, count: int, closed: bool) -> Mesh:
    """Join corresponding rings, sharing the seam of a closed sweep."""
    tangent, u = frames(path, closed)
    v = np.cross(tangent, u)
    angles = np.arange(count) * (math.tau / count)
    cosine, sine = np.cos(angles)[:, None], np.sin(angles)[:, None]
    radial = u[:, None] * cosine + v[:, None] * sine
    rings = path[:, None] + radii[:, None, None] * radial
    normals = radial
    if np.any(radii != radii[0]):
        along = np.roll(rings, -1, axis=0) - np.roll(rings, 1, axis=0)
        if not closed:
            along[0], along[-1] = rings[1] - rings[0], rings[-1] - rings[-2]
        normals = unit(np.cross(v[:, None] * cosine - u[:, None] * sine, along))

    points = rings.reshape(-1, 3)
    normals = normals.reshape(-1, 3)
    row = np.arange(len(points), dtype=np.int64).reshape(-1, count)
    a = (row if closed else row[:-1]).ravel()
    b = np.roll(row if closed else row[:-1], -1, axis=1).ravel()
    c, d = (a + count) % len(points), (b + count) % len(points)
    faces = np.vstack((np.column_stack((a, b, d)), np.column_stack((a, d, c))))
    if not closed:
        # Duplicate rim vertices for the flat end normals.
        k = np.arange(1, count - 1, dtype=np.int64)
        cap = np.column_stack((np.zeros_like(k), k, k + 1)) + len(points)
        faces = np.vstack((faces, cap[:, ::-1], cap + count))
        points = np.vstack((points, rings[0], rings[-1]))
        normals = np.vstack((normals, np.repeat([-tangent[0], tangent[-1]], count, axis=0)))
    return Mesh(points, normals, faces)
