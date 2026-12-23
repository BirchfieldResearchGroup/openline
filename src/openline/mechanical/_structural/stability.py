"""Free vibration and elastic bifurcation in the same constrained coordinates."""

import math
from dataclasses import replace
from typing import Any

import numpy as np
from scipy import linalg, sparse  # type: ignore[import-untyped]
from scipy.sparse import linalg as sla  # type: ignore[import-untyped]

from openline import units as u
from openline.structures._spatial import Array
from openline.structures.foundations import SoilCurve
from openline.structures.members import Behavior

from .._errors import Instability
from .._loading import omitted, resolve
from .._mass import masses
from .._span.wire import spans
from ..loads import Combination, SpanLoad
from ..results import Buckling, Mode, Response
from .elements import mass
from .model import Model, locate
from .recovery import mode
from .solve import _load_tangent, _positive, assemble, elastic


def _stress(model: Model, response: Response) -> Any:
    """Initial stress field at the converged first-order equilibrium."""
    if response.structure != model.tower or response.divisions != model.divisions:
        raise ValueError("preload must have the same structure and mesh")
    if response.order != 1:
        raise ValueError("elastic stability needs a first-order reference state")
    blocks = []
    for e in model.members:
        member = response.member(e.piece.mark)
        start = member.at(u.m(e.start.distance)).axial.si
        end = member.at(u.m(e.end.distance), side="before").axial.si
        blocks.append(e.g * (start + end) / 2)
    return assemble(model, np.array(blocks))


def _supports(model: Model, state: Response) -> Any:
    """Keep the support tangent fixed while varying the initial member stress."""
    loading = resolve(model.tower, state.case)
    if loading.spans is None:
        raise ValueError("missing support equilibrium for the reference state")
    motions = {v.joint: np.array([v.across.si, v.along.si, v.up.si]) for v in state.displacements}
    _, blocks, _ = loading.spans.evaluate(motions, tangent=True)
    return _load_tangent(model, blocks)


def _eigen(
    model: Model,
    other: Any,
    count: int,
    preload: Response | None,
    reference: Response | None = None,
) -> list[tuple[float, Array, float]]:
    """Solve A v = mu K v, including massless coordinates without inverting A."""
    if type(count) is not int or count < 1:
        raise ValueError("specify a positive number of modes")
    if any(
        e.piece.behavior in (Behavior.TENSION_ONLY, Behavior.COMPRESSION_ONLY)
        for e in model.members
    ):
        raise ValueError("eigenanalysis requires bilateral members")
    if any(isinstance(b.stiffness, SoilCurve) for _, _, b in model.bearings):
        raise ValueError("eigenanalysis requires linear bearing stiffness")
    p = model.free
    a = p.T @ other @ p
    k = p.T @ elastic(model) @ p
    if preload is not None:
        k += p.T @ _stress(model, preload) @ p
    states = [r for r in (preload, reference) if r and r.supports]
    if len(states) > 1:
        raise ValueError("combine span actions into one reference equilibrium")
    coupled = bool(states)
    if coupled:
        k -= p.T @ _supports(model, states[0]) @ p
    n = k.shape[0]
    if not n:
        raise ValueError("no free coordinates")
    try:
        if coupled:
            # Follower forces can give a nonsymmetric tangent. A Hermitian
            # solver would quietly discard one triangle of this operator.
            d = k.diagonal()
            scale = sparse.diags(1 / np.sqrt(np.where(d > 0, d, 1)))
            _positive((scale @ ((k + k.T) * 0.5) @ scale).tocsc())
            if n <= 800 or count >= n - 1:
                values, vectors = linalg.eig(a.toarray(), k.toarray())
            else:
                factor = sla.splu(k.tocsc())
                op = sla.LinearOperator(k.shape, matvec=lambda v: factor.solve(a @ v), dtype=float)
                values, vectors = sla.eigs(op, k=count, which="LR")
            order = np.argsort(values.real)[-count:]
            values, vectors = values[order], vectors[:, order]
            if np.any(np.abs(values.imag) > 1e-7 * np.maximum(np.abs(values.real), 1e-16)):
                raise Instability("complex coupled modes require a dynamic stability analysis")
            values, vectors = values.real, vectors.real
        elif n <= 800 or count >= n - 1:
            values, vectors = linalg.eigh(
                a.toarray(), k.toarray(), subset_by_index=(max(0, n - count), n - 1)
            )
        else:
            # The generalized sparse solve requires a positive definite metric.
            d = k.diagonal()
            scale = sparse.diags(1 / np.sqrt(np.where(d > 0, d, 1)))
            _positive((scale @ k @ scale).tocsc())
            values, vectors = sla.eigsh(a, k=count, M=k, which="LA")
    except (np.linalg.LinAlgError, RuntimeError) as exc:
        raise Instability("eigenanalysis needs stable elastic stiffness") from exc
    threshold = max(abs(values)) * 1e-12
    pairs = []
    for value, vec in zip(values[::-1], vectors[:, ::-1].T, strict=True):
        if value <= threshold:
            continue
        left, right = a @ vec, value * (k @ vec)
        error = np.linalg.norm(left - right) / (np.linalg.norm(left) + np.linalg.norm(right))
        if not math.isfinite(error) or error > 1e-5:
            raise Instability(f"eigenpair relative residual {error:.3g}")
        pairs.append((1 / float(value), p @ vec, float(error)))
    return pairs


def mass_matrix(model: Model, preload: Response | None) -> Any:
    members, joints, points, suspended = masses(
        model.tower, omitted(model.tower, preload.case) if preload else frozenset()
    )
    if preload:
        case = preload.case
        cases = case.cases if isinstance(case, Combination) else ((1.0, case),)
        for factor, group in cases:
            for action in group.loads:
                if factor and isinstance(action, SpanLoad):
                    for wire in spans(action, 1.0):
                        suspended[wire.support, None] -= wire.fittings[2] / u.GRAVITY
    # Tower modes use the equipment masses lumped at the supporting pins.
    for (support, leg), amount in suspended.items():
        pins = support.joints if leg is None else (support.joints[leg],)
        for pin in pins:
            joints[pin] += amount / len(pins)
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
    for i, t, total in locate(model, points):
        shape = np.array([1.0 - t, t])
        point_mass = total * np.outer(shape, shape)
        for j in range(3):
            dofs = [j, j + 6]
            blocks[i][np.ix_(dofs, dofs)] += point_mass
    lumped = np.zeros_like(model.springs)
    for mark, total in joints.items():
        i = model.joints[mark]
        lumped[i : i + 3] = total
    return assemble(model, blocks) + sparse.diags(lumped)


def vibration(model: Model, count: int, preload: Response | None) -> tuple[Mode, ...]:
    m = mass_matrix(model, preload)
    shapes = []
    for value, v, error in _eigen(model, m, count, preload):
        momentum = m @ v
        participating = (model.translations.T @ momentum) ** 2 / (v @ momentum)
        shapes.append(
            replace(
                mode(model, v, u.hz(math.sqrt(value) / math.tau)),
                residual=error,
                preload=preload,
                effective_mass=(
                    u.kg(participating[0]),
                    u.kg(participating[1]),
                    u.kg(participating[2]),
                ),
            )
        )
    return tuple(shapes)


def critical(model: Model, response: Response, count: int, preload: Response | None) -> Buckling:
    pairs = _eigen(model, -_stress(model, response), count, preload, response)
    return Buckling(
        response=response,
        preload=preload,
        factors=tuple(x for x, _, _ in pairs),
        modes=tuple(
            replace(mode(model, v), residual=error, preload=preload) for _, v, error in pairs
        ),
    )
