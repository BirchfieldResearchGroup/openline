"""Free vibration and elastic bifurcation in the same constrained coordinates."""

import math
from typing import Any

import numpy as np
from scipy import linalg, sparse  # type: ignore[import-untyped]
from scipy.sparse import linalg as sla  # type: ignore[import-untyped]

from openline import units as u
from openline.structures._spatial import Array
from openline.structures.members import Behavior

from .._loading import masses
from ..results import Buckling, Mode, Response
from .elements import mass
from .model import Model
from .recovery import mode
from .solve import Instability, assemble, elastic


def _eigen(model: Model, other: Any, count: int) -> list[tuple[float, Array]]:
    """Solve A v = mu K v, including massless coordinates without inverting A."""
    if type(count) is not int or count < 1:
        raise ValueError("specify a positive number of modes")
    if any(
        e.piece.behavior in (Behavior.TENSION_ONLY, Behavior.COMPRESSION_ONLY)
        for e in model.members
    ):
        raise ValueError("eigenanalysis requires bilateral members")
    p = model.free
    a = p.T @ other @ p
    k = p.T @ elastic(model) @ p
    n = k.shape[0]
    if not n:
        raise ValueError("no free coordinates")
    try:
        if n <= 800 or count >= n - 1:
            values, vectors = linalg.eigh(
                a.toarray(), k.toarray(), subset_by_index=(max(0, n - count), n - 1)
            )
        else:
            values, vectors = sla.eigsh(a, k=count, M=k, which="LA")
    except (np.linalg.LinAlgError, RuntimeError) as exc:
        raise Instability("eigenanalysis needs stable elastic stiffness") from exc
    threshold = max(abs(values)) * 1e-12
    return [
        (1 / float(v), p @ vec)
        for v, vec in zip(values[::-1], vectors[:, ::-1].T, strict=True)
        if v > threshold
    ]


def vibration(model: Model, count: int) -> tuple[Mode, ...]:
    members, joints = masses(model.tower)
    blocks = np.array(
        [
            mass(
                e.piece,
                e.length,
                members[e.piece.mark] * e.length / e.piece.working_length.si,
                e.flexural,
            )
            for e in model.members
        ]
    )
    lumped = np.zeros_like(model.springs)
    for mark, total in joints.items():
        i = model.joints[mark]
        lumped[i : i + 3] = total
    m = assemble(model, blocks) + sparse.diags(lumped)
    return tuple(
        mode(model, v, u.hz(math.sqrt(value) / math.tau)) for value, v in _eigen(model, m, count)
    )


def critical(model: Model, response: Response, count: int) -> Buckling:
    if response.order != 1:
        raise ValueError("elastic buckling needs a first-order reference state")
    blocks = []
    for e in model.members:
        member = response.member(e.piece.mark)
        start = member.at(u.m(e.start.distance)).axial.si
        end = member.at(u.m(e.end.distance), side="before").axial.si
        blocks.append(-e.g * (start + end) / 2)
    pairs = _eigen(model, assemble(model, np.array(blocks)), count)
    return Buckling(
        factors=tuple(x for x, _ in pairs), modes=tuple(mode(model, v) for _, v in pairs)
    )
