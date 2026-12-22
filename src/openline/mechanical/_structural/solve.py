"""Sparse equilibrium in active joint and release coordinates."""

from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy import linalg, sparse  # type: ignore[import-untyped]
from scipy.sparse import linalg as sla  # type: ignore[import-untyped]

from openline.structures._spatial import Array
from openline.structures.members import Behavior

from .._loading import Loading
from .elements import AXIAL, equivalent
from .model import Model


class Instability(ValueError):
    """A mechanism, singular stiffness, or loss of elastic stability."""


class Nonconvergence(ArithmeticError):
    """The requested equilibrium has not been reached."""


@dataclass
class Solution:
    displacement: Array
    reaction: Array
    actions: Array
    line: Array
    residual: float


def assemble(model: Model, blocks: Array) -> Any:
    """Congruence transformation, including offsets and relative spring rotations."""
    b = model.transform
    n = len(blocks)
    diagonal = sparse.bsr_array((blocks, np.arange(n), np.arange(n + 1)), shape=(12 * n, 12 * n))
    return (b.T @ diagonal @ b).tocsc()


def elastic(model: Model) -> Any:
    blocks = np.array([m.k + (m.ea / m.length) * np.outer(AXIAL, AXIAL) for m in model.members])
    return assemble(model, blocks) + sparse.diags(model.springs)


def _scaled(model: Model, k: Any) -> tuple[Any, Any]:
    a = model.free.T @ k @ model.free
    d = a.diagonal()
    scale = sparse.diags(1 / np.sqrt(np.where(d > 0, d, 1.0)))
    return (scale @ a @ scale).tocsc(), model.free @ scale


def mechanisms(model: Model) -> list[Array]:
    """Nullspace of the diagonally scaled stiffness after exact constraints."""
    k, projection = _scaled(model, elastic(model))
    n = k.shape[0]
    if not n:
        return []
    if n <= 1200:
        values, vectors = linalg.eigh(k.toarray(), subset_by_value=(-np.inf, 1e-11))
    else:
        # Expand the search until the null space is bracketed by a positive mode.
        count = min(16, n - 1)
        while True:
            values, vectors = sla.eigsh(k, k=count, sigma=-1e-9, which="LM")
            if max(values) > 1e-11 or count == n - 1:
                break
            count = min(n - 1, count * 2)
    return [projection @ v for v in vectors[:, values <= 1e-11].T]


def _increment(model: Model, k: Any, residual: Array) -> Array:
    a, p = _scaled(model, k)
    if not a.shape[0]:
        return np.zeros_like(residual)
    try:
        lu = sla.splu(
            a,
            permc_spec="MMD_AT_PLUS_A",
            diag_pivot_thresh=0.0,
            options={"SymmetricMode": True, "Equil": False},
        )
    except RuntimeError as exc:
        raise Instability("singular stiffness, inspect mechanical.readiness") from exc
    pivots = lu.U.diagonal()
    if np.min(np.abs(pivots)) < 1e-11:
        raise Instability("mechanism or ill-conditioned stiffness, inspect mechanical.readiness")
    if np.any(pivots <= 0) or not np.array_equal(lu.perm_c, lu.perm_r):
        raise Instability("loss of positive tangent stiffness")
    return np.asarray(p @ lu.solve(p.T @ residual), dtype=float)


def solve(model: Model, loading: Loading, order: int, steps: int) -> Solution:
    """Stationary elastic energy with optional mean second-order extension.

    Each interval has constant axial strain. The quadratic change of length
    is half the integral of squared transverse slopes. Differentiate twice
    for the consistent internal force and tangent.
    """
    if type(order) is not int or order not in (1, 2):
        raise ValueError("use first or second order")
    if type(steps) is not int or steps < 1:
        raise ValueError("steps must be a positive integer")
    members = model.members
    prescribed = np.zeros_like(model.springs)
    applied = np.zeros_like(prescribed)
    for mark, j in model.joints.items():
        prescribed[j : j + 6] = loading.movement[mark]
        applied[j : j + 6] = loading.joint[mark]
    line = np.array([e.axes @ loading.line[e.piece.mark] for e in members])
    local = np.array(
        [equivalent(q, e.length, e.flexural) for e, q in zip(members, line, strict=True)]
    )
    applied += model.transform.T @ local.ravel()
    imposed = np.array([loading.strain[e.piece.mark] * e.length for e in members])
    axial = np.array([e.ea / e.length for e in members])
    bending = np.array([e.k for e in members])
    geometric = np.array([e.g for e in members]) if order == 2 else np.zeros_like(bending)
    tension = np.array([e.piece.behavior is Behavior.TENSION_ONLY for e in members])
    compression = np.array([e.piece.behavior is Behavior.COMPRESSION_ONLY for e in members])
    nonlinear = order == 2 or tension.any() or compression.any()
    displacement = np.zeros_like(prescribed)
    if not nonlinear:
        steps = 1
    for step in range(1, steps + 1):
        factor = step / steps
        displacement[model.fixed] = factor * prescribed[model.fixed]
        for iteration in range(60):
            motion = (model.transform @ displacement).reshape(-1, 12)
            slope = np.einsum("ijk,ik->ij", geometric, motion)
            extension = (
                motion @ AXIAL - factor * imposed + 0.5 * np.einsum("ij,ij->i", motion, slope)
            )
            engaged = ~((tension & (extension < 0)) | (compression & (extension > 0)))
            normal = axial * extension * engaged
            gradient = slope + AXIAL
            actions = np.einsum("ijk,ik->ij", bending, motion) + normal[:, None] * gradient
            internal = model.transform.T @ actions.ravel()
            residual = factor * applied - internal - model.springs * displacement
            free = model.free.T @ residual
            norm = float(np.max(np.abs(free), initial=0))
            scale = max(
                1.0,
                float(np.max(np.abs(factor * applied))),
                float(np.max(np.abs(internal))),
                float(np.max(np.abs(actions))),
            )
            error = norm / scale
            if iteration and error <= 1e-8:
                # A moment on an unused joint rotation is inconsistent with the
                # specified releases, even though it projects to zero in the solve.
                if np.max(np.abs(residual[~np.array(model.fixed)]), initial=0) > 1e-8 * scale:
                    raise Instability("unbalanced action on an unrestrained rotation")
                if not nonlinear:
                    break
            tangent = (
                bending
                + normal[:, None, None] * geometric
                + (engaged * axial)[:, None, None] * np.einsum("ij,ik->ijk", gradient, gradient)
            )
            k = assemble(model, tangent) + sparse.diags(model.springs)
            increment = _increment(model, k, residual)
            if iteration and error <= 1e-8:
                break
            displacement += increment
            if not np.all(np.isfinite(displacement)):
                raise Nonconvergence("nonfinite structural displacement")
        else:
            raise Nonconvergence(
                f"equilibrium residual {error:.3g} at load step {step} after 60 iterations"
            )
    # Project uniform bar gravity onto panel points. Flexural intervals
    # retain the actual distributed load for cut recovery.
    for i, e in enumerate(members):
        if e.flexural:
            actions[i] -= local[i]
        else:
            line[i] = 0
    return Solution(displacement, internal - applied, actions, line, error)
