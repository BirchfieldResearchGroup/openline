"""Sparse equilibrium in active joint and release coordinates."""

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy import linalg, sparse  # type: ignore[import-untyped]
from scipy.sparse import linalg as sla  # type: ignore[import-untyped]

from openline import units as u
from openline.records import Missing
from openline.structures._spatial import Array
from openline.structures.members import Behavior

from .._errors import Instability, Nonconvergence
from .._loading import Loading
from ..results import Step, SupportResult
from . import shared
from .elements import AXIAL, equivalent
from .ground import ground
from .model import Model, locate


@dataclass
class Solution:
    displacement: Array
    reaction: Array
    actions: Array
    line: Array
    history: tuple[Step, ...]
    supports: tuple[SupportResult, ...]
    normal: Array
    joint: Array


def assemble(model: Model, blocks: Array) -> Any:
    """Congruence transformation, including offsets and relative spring rotations."""
    b = model.transform
    n = len(blocks)
    diagonal = sparse.bsr_array((blocks, np.arange(n), np.arange(n + 1)), shape=(12 * n, 12 * n))
    return (b.T @ diagonal @ b).tocsc()


def elastic(model: Model) -> Any:
    blocks = np.array([m.k + (m.ea / m.length) * np.outer(AXIAL, AXIAL) for m in model.members])
    return assemble(model, blocks) + ground(model, np.zeros_like(model.springs))[1]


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


def _positive(a: Any) -> Any:
    """Factor a symmetric tangent without pivoting and check its inertia."""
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
    return lu


def _increment(model: Model, k: Any, residual: Array) -> Array:
    a, p = _scaled(model, k)
    if not a.shape[0]:
        return np.zeros_like(residual)
    # Wind and tension derivatives can be nonsymmetric. Stability of the
    # symmetric part is a conservative work check, not a dynamic criterion.
    skew = a - a.T
    if skew.nnz and np.max(np.abs(skew.data)) > 1e-12:
        _positive(((a + a.T) * 0.5).tocsc())
        try:
            lu = sla.splu(a)
        except RuntimeError as exc:
            raise Instability("singular load-dependent tangent") from exc
    else:
        lu = _positive(a)
    return np.asarray(p @ lu.solve(p.T @ residual), dtype=float)


def validate(model: Model, loading: Loading, order: int) -> None:
    """Check the action against the actual kinematic subspace before iteration."""
    if type(order) is not int or order not in (1, 2):
        raise ValueError("use first or second order")
    for mark, load in loading.joint.items():
        if not np.any(load[3:]):
            continue
        if any(t.child == mark for t in model.ties):
            continue
        j = model.joints[mark] + 3
        # Free columns are orthonormal in the unfixed rotation subspace.
        moment = load[3:] * ~np.asarray(model.fixed[j : j + 3])
        directions = model.free[j : j + 3]
        lost = moment - directions @ (directions.T @ moment)
        if np.linalg.norm(lost) > 1e-10 * max(1.0, np.linalg.norm(moment)):
            raise Missing(f"{mark} has an applied couple about an unrestrained rotation")
    if order == 2 and model.divisions == 1:
        for element in model.members:
            if not element.flexural:
                continue
            q = loading.line[element.piece.mark]
            if np.linalg.norm(element.axes[1:] @ q) > 1e-12 * np.linalg.norm(q):
                raise Missing(
                    f"{element.piece.mark} needs at least two divisions under transverse "
                    "distributed load in second order. Refine until the response converges."
                )


def _chord(motion: Array, lengths: Array, imposed: Array) -> tuple[Array, Array, Array]:
    """Exact change in bar length and its derivatives, in the original local frame."""
    delta = motion[:, 6:9] - motion[:, :3]
    chord = delta.copy()
    chord[:, 0] += lengths
    current = np.linalg.norm(chord, axis=1)
    if np.any(current <= 1e-12 * lengths):
        raise Instability("collapsed bar chord")
    # Rationalize the length difference for nearly undeformed members.
    extension = (2 * lengths * delta[:, 0] + np.sum(delta * delta, axis=1)) / (lengths + current)
    axis = chord / current[:, None]
    gradient = np.zeros_like(motion)
    gradient[:, :3], gradient[:, 6:9] = -axis, axis
    curvature = (np.eye(3) - axis[:, :, None] * axis[:, None, :]) / current[:, None, None]
    hessian = np.zeros((len(lengths), 12, 12))
    hessian[:, :3, :3] = hessian[:, 6:9, 6:9] = curvature
    hessian[:, :3, 6:9] = hessian[:, 6:9, :3] = -curvature
    return extension - imposed, gradient, hessian


def _load_tangent(model: Model, derivative: dict[tuple[str, str], Array]) -> Any:
    """Assemble force derivatives in joint translations, including both pins."""
    rows: list[int] = []
    cols: list[int] = []
    blocks: list[float] = []
    for (a, b), block in derivative.items():
        rows.extend(model.joints[a] + np.repeat(np.arange(3), 3))
        cols.extend(model.joints[b] + np.tile(np.arange(3), 3))
        blocks.extend(block.ravel())
    return sparse.coo_matrix(
        (np.array(blocks), (rows, cols)), shape=(model.free.shape[0],) * 2
    ).tocsc()


def solve(model: Model, loading: Loading, order: int, steps: int) -> Solution:
    """Stationary elastic energy with optional mean second-order extension.

    Each interval has constant axial strain. The quadratic change of length
    is half the integral of squared transverse slopes. Differentiate twice
    for the consistent internal force and tangent.
    """
    validate(model, loading, order)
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
    nodal = local.copy()
    joint_load = applied.copy()
    for i, t, force in locate(model, loading.concentrated):
        local_force = members[i].axes @ force
        nodal[i, :3] += (1 - t) * local_force
        nodal[i, 6:9] += t * local_force
    applied += model.transform.T @ nodal.ravel()
    base_load = applied.copy()
    supports: tuple[SupportResult, ...] = ()
    imposed = np.array([loading.strain[e.piece.mark] * e.length for e in members])
    axial = np.array([e.ea / e.length for e in members])
    bending = np.array([e.k for e in members])
    geometric = np.array([e.g for e in members]) if order == 2 else np.zeros_like(bending)
    bars = np.array([not e.flexural and order == 2 for e in members])
    lengths = np.array([e.length for e in members])[bars]
    tension = np.array([e.piece.behavior is Behavior.TENSION_ONLY for e in members])
    compression = np.array([e.piece.behavior is Behavior.COMPRESSION_ONLY for e in members])
    nonlinear = (
        order == 2
        or tension.any()
        or compression.any()
        or loading.spans is not None
        or bool(model.bearings)
    )

    def relative(delta: Array) -> Array:
        # Rigid translation is in the null space of both element matrices.
        # Form the chord difference before accumulating each Newton update.
        # Otherwise stiffness proportional to 1/L³ amplifies cancellation of
        # nearly equal absolute translations on finely divided short members.
        change: Array = (model.transform @ delta).reshape(-1, 12)
        change[:, 6:9] -= change[:, :3]
        change[:, :3] = 0
        return change

    displacement = np.zeros_like(prescribed)
    motion = np.zeros((len(members), 12))
    if not nonlinear:
        steps = 1
    # Include joint, release and interior coordinates. Reactions are excluded
    # from the residual but still contribute to the characteristic load.
    rotations = np.asarray(model.rotations)
    free = ~np.asarray(model.fixed)
    translation = free & ~rotations
    rotation = free & rotations
    history: list[Step] = []
    targets = [step / steps for step in range(steps, 0, -1)]
    while targets:
        factor = targets.pop()
        initial = displacement.copy()
        unloaded = motion.copy()
        fixed_delta = np.zeros_like(displacement)
        fixed_delta[model.fixed] = factor * prescribed[model.fixed] - displacement[model.fixed]
        for tie in model.ties:
            i, j = model.joints[tie.parent], model.joints[tie.child]
            fixed_delta[j : j + 6] = tie.shift @ fixed_delta[i : i + 6]
        displacement += fixed_delta
        motion += relative(fixed_delta)
        previous_error = math.inf
        previous = displacement.copy()
        previous_motion = motion.copy()
        trials = 0
        for iteration in range(60):
            slope = np.einsum("ijk,ik->ij", geometric, motion)
            extension = (
                motion @ AXIAL - factor * imposed + 0.5 * np.einsum("ij,ij->i", motion, slope)
            )
            gradient = slope + AXIAL
            if bars.any():
                extension[bars], gradient[bars], geometric[bars] = _chord(
                    motion[bars], lengths, factor * imposed[bars]
                )
            engaged = ~((tension & (extension < 0)) | (compression & (extension > 0)))
            normal = axial * extension * engaged
            actions = np.einsum("ijk,ik->ij", bending, motion) + normal[:, None] * gradient
            internal = model.transform.T @ actions.ravel()
            if loading.spans is not None:
                motions = {key: displacement[j : j + 3] for key, j in model.joints.items()}
                additions, derivative, supports = loading.spans.evaluate(motions, tangent=True)
                applied = base_load.copy()
                for key, force in additions.items():
                    j = model.joints[key]
                    applied[j : j + 3] += force
            try:
                resistance, foundation = ground(model, displacement)
            except Missing:
                # The trial step can cross a steepening branch. Shorten the
                # trial without evaluating any force beyond a supplied curve.
                if iteration and trials < 6:
                    displacement = (previous + displacement) / 2
                    motion = (previous_motion + motion) / 2
                    trials += 1
                    continue
                raise
            residual = factor * applied - internal - resistance
            balance = shared.collect(model, residual)
            force_error = float(np.max(np.abs(balance[translation]), initial=0))
            moment_error = float(np.max(np.abs(balance[rotation]), initial=0))
            # Scale like quantities together. The floors are 1 N and 1 N m.
            current = np.maximum(np.abs(factor * applied), np.abs(internal))
            ends = np.abs(actions.reshape(-1, 6))
            force_scale = max(
                1.0, float(np.max(current[~rotations], initial=0)), float(ends[:, :3].max())
            )
            moment_scale = max(
                1.0, float(np.max(current[rotations], initial=0)), float(ends[:, 3:].max())
            )
            error = max(force_error / force_scale, moment_error / moment_scale)
            # Backtrack a growing residual along the latest Newton correction.
            if nonlinear and error > 1.2 * previous_error and trials < 6 and error > 1e-8:
                displacement = (previous + displacement) / 2
                motion = (previous_motion + motion) / 2
                trials += 1
                continue
            if iteration and error <= 1e-8 and not nonlinear:
                break
            tangent = (
                bending
                + normal[:, None, None] * geometric
                + (engaged * axial)[:, None, None] * np.einsum("ij,ik->ijk", gradient, gradient)
            )
            k = assemble(model, tangent) + foundation
            if loading.spans is not None and derivative:
                # Each end action contributes its full derivative with respect to
                # the translations of both pins, including crosswind terms.
                k -= factor * _load_tangent(model, derivative)
            increment = _increment(model, k, residual)
            if iteration and error <= 1e-8:
                break
            previous_error = error
            previous = displacement.copy()
            trials = 0
            previous_motion = motion.copy()
            motion += relative(increment)
            displacement += increment
            if not np.all(np.isfinite(displacement)):
                raise Nonconvergence("nonfinite structural displacement")
        else:
            last = history[-1].factor if history else 0.0
            if nonlinear and factor - last > 1 / (64 * steps):
                displacement = initial
                motion = unloaded
                targets.extend([factor, (last + factor) / 2])
                continue
            raise Nonconvergence(
                f"equilibrium residual {error:.3g} at load fraction {factor:g} after 60 iterations"
            )
        history.append(
            Step(
                factor=factor,
                iterations=iteration,
                residual=error,
                force_error=u.n(force_error),
                moment_error=u.n_m(moment_error),
            )
        )
    # Project uniform bar gravity onto panel points. Flexural intervals
    # retain the actual distributed load for cut recovery.
    for i, e in enumerate(members):
        if e.flexural:
            actions[i] -= local[i]
        else:
            line[i] = 0
    return Solution(
        displacement,
        internal - applied,
        actions,
        line,
        tuple(history),
        supports,
        normal,
        joint_load + (applied - base_load),
    )
