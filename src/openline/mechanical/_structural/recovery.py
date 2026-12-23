"""Recover physical marks, joint reactions and actions on either side of each cut."""

from collections import defaultdict

import numpy as np

from openline import units as u
from openline.structures._spatial import Array, xyz
from openline.structures.geometry import Point

from .._loading import Loading
from ..loads import Combination, Distributed, Load, LoadCase, Movement
from ..results import (
    ConnectionResult,
    Curve,
    Forces,
    MemberResult,
    Mode,
    PointForce,
    Response,
    Segment,
    Transfer,
)
from . import ground, shared
from .model import Element, Interior, Model
from .solve import Solution


def _load(mark: str, f: Array) -> Load:
    return Load(
        joint=mark,
        across=u.n(f[0]),
        along=u.n(f[1]),
        up=u.n(f[2]),
        moment_across=u.n_m(f[3]),
        moment_along=u.n_m(f[4]),
        moment_up=u.n_m(f[5]),
    )


def _motions(model: Model, d: Array) -> tuple[Movement, ...]:
    return tuple(
        Movement(
            joint=mark,
            across=u.m(d[j]),
            along=u.m(d[j + 1]),
            up=u.m(d[j + 2]),
            rotation_across=u.Angle(d[j + 3]),
            rotation_along=u.Angle(d[j + 4]),
            rotation_up=u.Angle(d[j + 5]),
        )
        for mark, j in model.joints.items()
    )


def _cut(f: Array) -> Forces:
    return Forces(
        axial=u.n(f[0]),
        shear_y=u.n(f[1]),
        shear_z=u.n(f[2]),
        torsion=u.n_m(f[3]),
        moment_y=u.n_m(f[4]),
        moment_z=u.n_m(f[5]),
    )


def _curve(e: Element, d: Array, q: Array) -> tuple[Point, ...]:
    """Cubic Hermite interpolation, including the fixed-end uniform-load deflection."""
    h = e.length
    t = np.linspace(0.0, 1.0, 9 if e.flexural else 2)
    a, b = t[:, None], 1 - t[:, None]
    offsets = b * d[:3] + a * d[6:9]
    if e.flexural:
        slopes = np.array([[d[5], -d[4]], [d[11], -d[10]]])
        offsets[:, 1:] = (
            b * b * (1 + 2 * a) * d[1:3]
            + a * a * (1 + 2 * b) * d[7:9]
            + h * a * b * (b * slopes[0] - a * slopes[1])
        )
        i = e.piece.inertia
        inertia = np.array([[i.z.si, i.yz.si], [i.yz.si, i.y.si]])
        offsets[:, 1:] += (
            (a * b * h * h) ** 2 * np.linalg.solve(inertia, q[1:]) / (24 * e.material.modulus.si)
        )
        offsets[:, 0] += t * (1 - t) * h * h * q[0] / (2 * e.ea)
    coords = (
        xyz(e.piece.centroid(u.m(0))) + (e.start.distance + a * h) * e.axes[0] + offsets @ e.axes
    )
    return tuple(Point(u.m(x), u.m(y), u.m(z)) for x, y, z in coords)


def _slopes(d: Array, h: float) -> tuple[tuple[float, float, float], ...]:
    """Cubic transverse motion relative to the first station, in local y and z."""

    def cubic(change: float, first: float, last: float) -> tuple[float, float, float]:
        return (h * first, 3 * change - h * (2 * first + last), -2 * change + h * (first + last))

    return (cubic(d[7] - d[1], d[5], d[11]), cubic(d[8] - d[2], -d[4], -d[10]))


def _members(
    model: Model, solution: Solution, order: int, selected: tuple[str, ...] | None = None
) -> tuple[MemberResult, ...]:
    groups: dict[str, list[Segment]] = defaultdict(list)
    motions = (model.transform @ solution.displacement).reshape(-1, 12)
    for e, d, f, q, n in zip(
        model.members, motions, solution.actions, solution.line, solution.normal, strict=True
    ):
        if selected is not None and e.piece.mark not in selected:
            continue
        if not e.flexural:
            # The bar's section moves with its chord. Project only for global transfers.
            f = np.zeros(12)
            f[0], f[6] = -n, n
        groups[e.piece.mark].append(
            Segment(
                member=e.piece.mark,
                start=u.m(e.start.distance),
                end=u.m(e.end.distance),
                first=_cut(-f[:6]),
                last=_cut(f[6:]),
                distributed=(u.n_per_m(q[0]), u.n_per_m(q[1]), u.n_per_m(q[2])),
                points=_curve(e, d, q if order == 1 else np.zeros(3)),
                _second_order=_slopes(d, e.length) if order == 2 and e.flexural else (),
            )
        )
    return tuple(MemberResult(mark=mark, segments=tuple(group)) for mark, group in groups.items())


def mode(model: Model, d: Array, frequency: u.Frequency | None = None) -> Mode:
    """Normalize the deformation, preserving relative translations and rotations."""
    scaled = d / np.max(np.abs(d))
    motions = (model.transform @ scaled).reshape(-1, 12)
    curves = tuple(
        Curve(
            member=e.piece.mark,
            start=u.m(e.start.distance),
            end=u.m(e.end.distance),
            points=_curve(e, motion, np.zeros(3)),
        )
        for e, motion in zip(model.members, motions, strict=True)
    )
    return Mode(
        structure=model.tower,
        displacements=_motions(model, scaled),
        curves=curves,
        frequency=frequency,
    )


def recover(
    model: Model, case: LoadCase | Combination, order: int, solution: Solution, loading: Loading
) -> Response:
    totals: dict[tuple[str, str], Array] = defaultdict(lambda: np.zeros(7))
    for e, actions, n in zip(model.members, solution.actions, solution.normal, strict=True):
        for station, f in zip((e.start, e.end), actions.reshape(2, 6), strict=True):
            if isinstance(station, Interior):
                continue
            # A through attachment transfers the *sum* of the two end actions.
            total = totals[station.joint.mark, e.piece.mark]
            force = e.axes.T @ f[:3]
            total[:3] += force
            total[3:6] += e.axes.T @ f[3:] + np.cross(station.offset, force)
            total[6] += f[0] if e.flexural else (-n if station is e.start else n)
    shared.distribute(model, solution.reaction, totals)
    support_forces = shared.collect(model, solution.reaction)
    connections = []
    reactions = []
    for joint in model.tower.connections:
        mark = joint.mark
        transfers = []
        for incidence in joint.members:
            f = totals[mark, incidence.member]
            transfers.append(
                Transfer(
                    member=incidence.member,
                    load=_load(mark, f),
                    axial=u.n(-f[6] if incidence.at == "start" else f[6]),
                )
            )
        connections.append(ConnectionResult(mark=mark, transfers=tuple(transfers)))
        if joint.restraint or joint.springs:
            j = model.joints[mark]
            reactions.append(_load(mark, support_forces[j : j + 6]))
    return Response(
        structure=model.tower,
        case=case,
        order=order,
        divisions=model.divisions,
        displacements=_motions(model, solution.displacement),
        reactions=tuple(reactions),
        members=_members(model, solution, order),
        connections=tuple(connections),
        history=solution.history,
        bearings=ground.results(model, solution.displacement),
        supports=solution.supports,
        loads=tuple(
            _load(mark, solution.joint[j : j + 6])
            for mark, j in model.joints.items()
            if np.any(solution.joint[j : j + 6])
        ),
        distributed=tuple(
            Distributed(member=mark, across=u.n_per_m(x), along=u.n_per_m(y), up=u.n_per_m(z))
            for mark, (x, y, z) in loading.line.items()
            if x or y or z
        ),
        concentrated=tuple(
            PointForce(member=mark, station=u.m(x), across=u.n(f[0]), along=u.n(f[1]), up=u.n(f[2]))
            for mark, points in loading.concentrated.items()
            for x, f in points.items()
            if np.any(f)
        ),
    )
