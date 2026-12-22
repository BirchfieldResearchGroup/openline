"""Exact kinematics for rigid attachments on different faces of one section."""

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
from scipy import sparse  # type: ignore[import-untyped]

from openline.records import Missing
from openline.structures._spatial import Array, xyz
from openline.structures.connections import Connection

if TYPE_CHECKING:
    from .model import Model


def arm(r: Array) -> Array:
    """Map a small rotation to translation at a rigid offset."""
    a, b, c = r
    return np.array([[0, c, -b], [-c, 0, a], [b, -a, 0]])


@dataclass
class Tie:
    parent: str
    child: str
    member: str
    shift: Array


def ties(pairs: list[tuple[Connection, Connection, str]]) -> tuple[Tie, ...]:
    """Orient a tree of attachments from one free or supported datum."""
    edges: dict[str, list[tuple[str, str]]] = defaultdict(list)
    joints = {}
    for a, b, key in pairs:
        edges[a.mark].append((b.mark, key))
        edges[b.mark].append((a.mark, key))
        joints[a.mark], joints[b.mark] = a, b
    seen: set[str] = set()
    ordered = []
    for root in sorted(joints, key=lambda k: not (joints[k].restraint or joints[k].springs)):
        if root in seen:
            continue
        seen.add(root)
        queue = [(root, "")]
        for mark, prior in queue:
            for other, member in edges[mark]:
                if prior == other:
                    continue
                if other in seen:
                    raise Missing(f"indeterminate rigid load split at {other} on {member}")
                if joints[other].restraint or joints[other].springs:
                    raise Missing(f"use a single restraint datum for {root} and {other}")
                seen.add(other)
                queue.append((other, mark))
                shift = np.eye(6)
                shift[:3, 3:] = arm(xyz(joints[other].point) - xyz(joints[mark].point))
                ordered.append(Tie(mark, other, member, shift))
    return tuple(ordered)


def expand(links: tuple[Tie, ...], joints: dict[str, int], free: Any) -> Any:
    """Apply the rigid arm to each parent motion, including its rotation."""
    if not links:
        return free
    # Each child is omitted from the independent coordinates. Compose the
    # arm back to its root before scattering its six rows into the free map.
    parents: dict[int, tuple[int, Array]] = {}
    rows: list[int] = []
    cols: list[int] = []
    data: list[float] = []
    for link in links:
        i, j = joints[link.parent], joints[link.child]
        root, offset = parents.get(i, (i, np.eye(6)))
        shift = link.shift @ offset
        parents[j] = (root, shift)
        r, c = np.nonzero(shift)
        rows.extend(j + r)
        cols.extend(root + c)
        data.extend(shift[r, c])
    arms = sparse.csr_matrix((data, (rows, cols)), shape=(free.shape[0],) * 2)
    return free + arms @ free


def collect(model: "Model", values: Array) -> Array:
    """Transport joint actions to independent datums by virtual work."""
    if not model.ties:
        return values
    result = values.copy()
    for tie in reversed(model.ties):
        i, j = model.joints[tie.parent], model.joints[tie.child]
        result[i : i + 6] += tie.shift.T @ result[j : j + 6]
        result[j : j + 6] = 0
    return result


def distribute(model: "Model", imbalance: Array, totals: dict[tuple[str, str], Array]) -> None:
    """Resolve one physical transfer per face from its six equilibrium equations."""
    if not model.ties:
        return
    remaining = imbalance.copy()
    for tie in reversed(model.ties):
        i, j = model.joints[tie.parent], model.joints[tie.child]
        at_child = remaining[j : j + 6]
        at_parent = tie.shift.T @ at_child
        remaining[i : i + 6] += at_parent
        axial = model.tower.pieces[tie.member]._placement[0][0] @ at_child[:3]
        totals[tie.child, tie.member] -= np.r_[at_child, axial]
        totals[tie.parent, tie.member] += np.r_[at_parent, axial]
