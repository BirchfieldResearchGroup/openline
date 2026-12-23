"""Tower response following a sudden change between two static load states."""

import math
from collections.abc import Iterator
from dataclasses import replace

import numpy as np
from scipy.sparse import linalg as sla  # type: ignore[import-untyped]

from openline import units as u
from openline.records import Record
from openline.structures.foundations import SoilCurve
from openline.structures.members import Behavior

from ._analysis import _model
from ._loading import resolve
from ._structural.recovery import _members, _motions
from ._structural.solve import elastic, solve
from ._structural.stability import _supports, mass_matrix
from .loads import Movement
from .results import MemberResult, Response


class Sample(Record):
    """Time after release, selected joint motions and elastic member actions."""

    time: u.Duration
    displacements: tuple[Movement, ...]
    members: tuple[MemberResult, ...]


def transient(
    before: Response,
    after: Response,
    *,
    step: u.Duration,
    steps: int,
    damping: float,
    frequency: u.Frequency,
    release: u.Duration | None = None,
    joints: tuple[str, ...] = (),
    members: tuple[str, ...] = (),
) -> Iterator[Sample]:
    """Release from rest and integrate the linearized first-order tower equations.

    Supply a release duration for a linear ramp between the equilibria.
    Omit it for an instantaneous change.
    The final wire and support tangent is held fixed. Damping is proportional
    to tower mass with the specified ratio at the given frequency. Wire inertia,
    fracture, contact changes and geometric nonlinearity are outside this model.
    Yields the initial position and every step, including the last.
    """
    if (
        before.structure != after.structure
        or before.divisions != after.divisions
        or before.order != 1
        or after.order != 1
    ):
        raise ValueError("use two first-order equilibria on the same structure and mesh")
    if (
        type(steps) is not int
        or steps < 1
        or not isinstance(step, u.Duration)
        or not 0 < step.si < math.inf
        or not 0 <= damping < 1
        or not isinstance(frequency, u.Frequency)
        or not 0 < frequency.si < math.inf
    ):
        raise ValueError("invalid duration, step count, damping or frequency")
    if release is not None and (
        not isinstance(release, u.Duration) or not 0 < release.si < math.inf
    ):
        raise ValueError("a release duration must be positive and finite")
    model = _model(after.structure, after.divisions)
    if (
        not (members or joints)
        or set(members) - model.tower.pieces.keys()
        or set(joints) - model.joints.keys()
    ):
        raise ValueError("select existing member or joint marks")
    if any(
        e.piece.behavior in (Behavior.TENSION_ONLY, Behavior.COMPRESSION_ONLY)
        for e in model.members
    ) or any(isinstance(b.stiffness, SoilCurve) for _, _, b in model.bearings):
        raise ValueError("transient response requires bilateral members and linear bearings")
    old, new = resolve(model.tower, before.case), resolve(model.tower, after.case)
    if old.omitted != new.omitted or any(
        not np.array_equal(old.movement[j], new.movement[j]) for j in model.joints
    ):
        raise ValueError("retain equipment and prescribed support motions during release")
    initial = solve(model, old, 1, len(before.history))
    final = solve(model, new, 1, len(after.history))
    p = model.free
    mass = mass_matrix(model, after)
    stiffness = elastic(model)
    if after.supports:
        stiffness -= _supports(model, after)
    dt = step.si
    # Implicit midpoint in momentum form. Massless rotations stay in the
    # stiffness solve and never require inversion of the mass matrix.
    m = p.T @ mass @ p
    k = p.T @ stiffness
    drag = 2 * damping * math.tau * frequency.si
    system = sla.splu(((2 + drag * dt) * m + 0.5 * dt**2 * (k @ p)).tocsc())
    origin = initial.displacement - final.displacement
    state = origin.copy()
    initial_force = k @ origin

    def remaining(time: float) -> float:
        return max(0.0, 1.0 - time / release.si) if release else 0.0

    def average(time: float) -> float:
        # Integrate the ramp exactly even when it ends within this time step.
        if release is None:
            return 0.0
        duration = min(dt, max(0.0, release.si - time))
        return duration / dt * (remaining(time) + remaining(time + duration)) / 2

    momentum = np.zeros(p.shape[1])
    for n in range(steps + 1):
        d = final.displacement + state
        result: tuple[MemberResult, ...] = ()
        if members:
            weight = remaining(n * dt)
            motion = (model.transform @ (state - weight * origin)).reshape(-1, 12)
            change = np.stack([e.k @ v for e, v in zip(model.members, motion, strict=True)])
            axial = np.array(
                [
                    e.ea / e.length * (v[6] - v[0])
                    for e, v in zip(model.members, motion, strict=True)
                ]
            )
            change[:, 0] -= axial
            change[:, 6] += axial
            solution = replace(
                final,
                displacement=d,
                actions=final.actions + weight * (initial.actions - final.actions) + change,
                line=final.line + weight * (initial.line - final.line),
                normal=final.normal + weight * (initial.normal - final.normal) + axial,
            )
            result = _members(model, solution, 1, members)
        yield Sample(
            time=step * n,
            displacements=tuple(x for x in _motions(model, d) if x.joint in joints),
            members=result,
        )
        if n < steps:
            applied = average(n * dt) * initial_force
            delta = system.solve(2 * dt * momentum + dt**2 * (applied - k @ state))
            momentum = 2 / dt * (m @ delta) - momentum
            state += p @ delta
