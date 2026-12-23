"""Equilibrium of a rigid gusset with equal three-direction fastener stiffness."""

import math
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import combinations, pairwise

import numpy as np

from openline.structures._spatial import Array, unit, xyz
from openline.structures.connections import Hole, Weld
from openline.structures.schedule import Cylinder, Prism, Revolution, Solid
from openline.structures.sections import Pipe


def _skew(v: Array) -> Array:
    x, y, z = v
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])


@dataclass(frozen=True)
class Pattern:
    """Map the datum wrench to individual forces and the unresisted weld wrench."""

    bolts: tuple[str, ...]
    forces: Array
    residual: Array


def pattern(origin: Array, centers: dict[str, Array]) -> Pattern:
    if not centers:
        return Pattern((), np.empty((0, 3, 6)), np.eye(6))
    # Solve relative to the centroid. A collinear group leaves torque
    # about its own line for the weld, without sacrificing force balance.
    points = np.array(list(centers.values()))
    center = points.mean(axis=0)
    rotation = np.stack([_skew(p - center) for p in points])
    inertia = np.einsum("nij,nkj->ik", rotation, rotation)
    moment = np.column_stack((_skew(origin - center), np.eye(3)))
    forces = np.eye(3, 6) / len(points) - rotation @ (np.linalg.pinv(inertia, rcond=1e-10) @ moment)
    remainder = moment - np.einsum("nij,njk->ik", rotation, forces)
    return Pattern(tuple(centers), forces, np.vstack((np.zeros((3, 6)), remainder)))


def weld_group(origin: Array, runs: tuple[Weld, ...]) -> Array:
    """Map a datum wrench to traction at both ends of every straight seam.

    Integrate the rigid group's second moments exactly. The elastic traction
    varies linearly along a run, so its magnitude peaks at an endpoint.
    """
    first = np.stack([xyz(line.start) for line in runs])
    last = np.stack([xyz(line.end) for line in runs])
    delta = last - first
    mid = (first + last) / 2
    area = np.linalg.norm(delta, axis=1) * np.array([line.throat.si for line in runs])
    center = np.average(mid, axis=0, weights=area)
    r = mid - center
    covariance = r.T @ (area[:, None] * r) + delta.T @ (area[:, None] * delta) / 12
    inertia = np.eye(3) * np.trace(covariance) - covariance
    if np.linalg.matrix_rank(inertia) < 3:
        raise ValueError("a weld group needs separated or nonparallel runs")
    moment = np.column_stack((_skew(origin - center), np.eye(3)))
    arms = np.stack([_skew(q - center) for q in np.vstack((first, last))])
    stress: Array = np.eye(3, 6) / area.sum() - arms @ np.linalg.solve(inertia, moment)
    return stress


@dataclass(frozen=True)
class Row:
    """Straight rupture path in a pierced flat, in square metres."""

    bolts: tuple[str, ...]
    shear: float
    tension: float


def rows(holes: list[tuple[Hole, float, float]]) -> Iterator[Row]:
    """Screen straight rows of parallel bores on one layer.

    Count one shear plane through the clear pitches. At the two free
    boundaries credit only the shortest local ligaments. Check every
    contiguous run, including partial rows, in either loading direction.
    """
    if len(holes) < 2:
        return
    x = np.stack([(xyz(h.start) + xyz(h.end)) / 2 for h, _, _ in holes])
    n = unit(np.stack([xyz(h.end) - xyz(h.start) for h, _, _ in holes]))
    for a, b in combinations(range(len(holes)), 2):
        if abs(n[a] @ n[b]) < 1 - 1e-8:
            continue
        line = x[b] - x[a]
        if abs(line @ n[a]) > 1e-7 or np.linalg.norm(line) < 1e-8:
            continue
        direction = unit(line)
        station = (x - x[a]) @ direction
        distance = np.linalg.norm(x - x[a] - station[:, None] * direction, axis=1)
        indices = np.flatnonzero(
            (distance < 1e-7)
            & (np.abs(n @ n[a]) > 1 - 1e-8)
            & (station >= -1e-8)
            & (station <= station[b] + 1e-8)
        )
        run = indices[np.argsort(station[indices])]
        if run[0] != a or run[-1] != b:
            continue
        group = [holes[k] for k in run]
        clear = sum(
            max(
                0.0,
                station[j] - station[i] - (holes[i][0].diameter.si + holes[j][0].diameter.si) / 2,
            )
            for i, j in pairwise(run)
        )
        end = min(group[0][1], group[-1][1])
        thickness = min(t for _, _, t in group)
        yield Row(
            tuple(h.bolt for h, _, _ in group if h.bolt), (clear + end) * thickness, end * thickness
        )


def _distance(p: Array, a: Array, b: Array) -> float:
    d = b - a
    t = min(1.0, max(0.0, float((p - a) @ d / (d @ d))))
    return float(np.linalg.norm(p - a - t * d))


def _edge(shape: Prism, p: Array) -> tuple[float, Array]:
    """Distance to the perimeter of the pierced face and bore obliquity normal."""
    a = [xyz(q) for q in shape.first]
    b = [xyz(q) for q in shape.last]
    faces = [a, b, *([a[i - 1], a[i], b[i], b[i - 1]] for i in range(len(a)))]
    best = math.inf
    for face in faces:
        n = unit(np.cross(face[1] - face[0], face[-1] - face[0]))
        if abs((p - face[0]) @ n) > 1e-7:
            continue
        gap = min(_distance(p, x, y) for x, y in pairwise([*face, face[0]]))
        if gap < best:
            best = gap
            normal = n
    return best, normal if math.isfinite(best) else np.zeros(3)


def ligament(h: Hole, shape: Solid, other: tuple[Hole, ...]) -> tuple[float, float]:
    """Minimum clear ligament and projected bearing thickness in metres."""
    a, b = xyz(h.start), xyz(h.end)
    x = unit(b - a)
    thickness = float(np.linalg.norm(b - a))
    radius = h.diameter.si / 2
    if isinstance(shape, Prism):
        gaps = []
        for p in (a, b):
            distance, normal = _edge(shape, p)
            cosine = abs(float(normal @ x))
            if cosine < 1e-8:
                return 0.0, 0.0
            gaps.append(distance - radius / cosine)
            thickness = min(thickness, abs(float((b - a) @ normal)))
        clear = min(gaps)
    elif isinstance(shape, Cylinder):
        axis = unit(xyz(shape.end) - xyz(shape.start))
        offsets = [p - xyz(shape.start) for p in (a, b)]
        clear = (
            shape.radius.si
            - radius
            - max(float(np.linalg.norm(p - axis * (p @ axis))) for p in offsets)
        )
    elif isinstance(shape, Revolution) and isinstance(shape.section, Pipe):
        axis = unit(xyz(shape.end) - xyz(shape.start))
        clear = min(float((p - xyz(shape.start)) @ axis) for p in (a, b)) - radius
        clear = min(clear, min(float((xyz(shape.end) - p) @ axis) for p in (a, b)) - radius)
        thickness = min(thickness, shape.section.thickness.si)
    else:
        return 0.0, 0.0
    for neighbor in other:
        if h.bolt == neighbor.bolt:
            continue
        lo, hi = xyz(neighbor.start), xyz(neighbor.end)
        gap = min(
            _distance(a, lo, hi), _distance(b, lo, hi), _distance(lo, a, b), _distance(hi, a, b)
        )
        clear = min(clear, (gap - radius - neighbor.diameter.si / 2) / 2)
    return max(0.0, clear), thickness
