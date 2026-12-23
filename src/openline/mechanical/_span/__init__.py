"""Condense adjacent wire and hardware equilibrium at each installed support."""

import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import numpy as np

from openline import units as u
from openline._installation import compatible
from openline.hardware import Mounting
from openline.records import Missing
from openline.structures import Tower
from openline.structures._spatial import Array, xyz
from openline.structures.geometry import Point, TransversePoint
from openline.structures.schedule import Stay
from openline.structures.supports import Hold, Support

from .._errors import Unresolved
from .._mass import Seat
from ..loads import Load, SpanLoad
from ..results import Issue, StayResult, SupportResult
from .suspension import State, Stays, Suspension
from .wire import Span, pulls, spans

__all__ = ["Spans", "assemble", "pulls"]


def _point(p: Point | TransversePoint) -> Array:
    if not isinstance(p, Point):
        raise Missing("three-dimensional support coordinates")
    return xyz(p)


def _position(row: Array) -> Point:
    return Point(u.m(row[0]), u.m(row[1]), u.m(row[2]))


@dataclass
class _Support:
    at: Support
    mounts: Array
    center: Array
    strings: Suspension
    wires: list[Span]
    equipment: Array
    upper: Array
    stays: tuple[tuple[str, Stay], ...] = ()
    anchors: Array | None = None

    def force(self, position: Array) -> Array:
        result = self.equipment.copy()
        for wire in self.wires:
            result += wire.force(position - self.center)
        return result

    def result(self, mounts: Array, state: State, links: Stays | None) -> SupportResult:
        swing = 0.0
        n = len(mounts)
        stays = []
        if links is not None:
            for i, (mark, link) in enumerate(self.stays):
                x, y, z = state.forces[n + i]
                change = float(np.linalg.norm(state.center - links.anchors[i]) - links.lengths[i])
                stays.append(
                    StayResult(
                        mark=mark,
                        extension=u.m(change),
                        axial=u.n(change * link.stiffness.si),
                        anchor=_position(links.anchors[i]),
                        reaction=Load(joint=link.joint, across=u.n(x), along=u.n(y), up=u.n(z)),
                    )
                )
        if self.strings.legs:
            # Arc between the installed and equilibrated directions from
            # the mount centroid to the bundle center. Translation cancels.
            a = self.center - self.mounts.mean(axis=0)
            b = state.center - mounts.mean(axis=0)
            swing = math.atan2(float(np.linalg.norm(np.cross(a, b))), float(a @ b))
        return SupportResult(
            support=self.at,
            mounts=tuple(_position(p) for p in mounts),
            installed=_position(self.center),
            position=_position(state.center),
            swing=u.Angle(swing),
            tensions=tuple(u.n(float(np.linalg.norm(row))) for row in state.forces[:n])
            if self.strings.legs
            else (),
            reactions=tuple(
                Load(joint=joint, across=u.n(f[0]), along=u.n(f[1]), up=u.n(f[2]))
                for joint, f in zip(self.at.joints, state.forces[:n] + self.upper, strict=True)
            ),
            stays=tuple(stays),
            pins=tuple(_position(pin) for pin in state.pins),
            pulls=tuple(wire.pull(state.center - self.center) for wire in self.wires),
        )


def _installed(
    tower: Tower[Any], at: Support, wires: list[Span], equipment: Array, upper: Array
) -> _Support:
    if not at.joints:
        raise Missing("explicit mounting joints")
    joints = {j.mark: j for j in tower.connections}
    mounts = np.array([_point(p) for p in at.mounts or (at.point,)])
    for mark, mount in zip(at.joints, mounts, strict=True):
        if mark not in joints or np.linalg.norm(xyz(joints[mark].point) - mount) > 1e-8:
            raise Missing(f"{mark} needs a coincident mounting joint")

    if at.hold in (Hold.CLAMP, Hold.PIN, Hold.POST):
        return _Support(at, mounts, mounts[0], Suspension(), wires, equipment, upper)

    phases = [s.phase for s in wires if s.phase is not None]
    hardware = phases[0] if phases else next((m for m in tower.mountings if m.at == at), None)
    string = hardware.insulator if hardware else None
    yoke = hardware.yoke if hardware else None
    if any(
        not compatible(
            Mounting(at=at, insulator=p.insulator, yoke=p.yoke),
            Mounting(at=at, insulator=string, yoke=yoke),
        )
        for p in phases
    ):
        raise Missing("compatible string and yoke on adjacent spans")
    if at.hold is Hold.STRAIN:
        if yoke is not None and yoke.strings != 1:
            raise Missing("individual mounting points for parallel strain strings")
        if len(wires) != 1 or string is None or string.design_length is None:
            raise Missing("one directed termination and a defined strain string length")
        wire = wires[0]
        length = string.design_length.si
        az = wire.action.bearing.si
        center = mounts[0] + wire.sign * length * np.array([math.sin(az), math.cos(az), 0.0])
        return _Support(
            at, mounts, center, Suspension((length,), strain=True), wires, equipment, upper
        )
    if not at.mounts:
        if string is None or string.design_length is None:
            raise Missing("suspension string length")
        legs: tuple[float, ...] = (string.design_length.si,)
    else:
        legs = tuple(x.si for x in at.legs)
    half = 0.0
    if at.seat:
        half = at.seat.spacing.si / 2
        drop = at.seat.rise.si
        center = _point(at.point)
    else:
        center = _point(at.end(string))
        drop = 0.0
        if yoke is not None:
            if yoke.drop is None:
                raise Missing("distance from yoke pin to bundle")
            drop = yoke.drop.si + max(up.si for _, up in yoke.bundle.offsets())
            center[2] -= drop
    stays = tuple(
        (m, c.attachment)
        for m, c in tower.components.items()
        if isinstance(c.attachment, Stay)
        and c.support is not None
        and tower.supports[c.support] == at
    )
    anchors = np.array([xyz(joints[stay.joint].point) for _, stay in stays]) if stays else None
    if anchors is not None and np.any(np.linalg.norm(center - anchors, axis=1) <= 1e-9):
        raise Missing("a stay needs distinct anchor and seat positions")
    return _Support(
        at, mounts, center, Suspension(legs, half, drop), wires, equipment, upper, stays, anchors
    )


@dataclass
class Spans:
    assemblies: tuple[_Support, ...]

    def evaluate(
        self, motions: dict[str, Array], *, tangent: bool
    ) -> tuple[dict[str, Array], dict[tuple[str, str], Array], tuple[SupportResult, ...]]:
        """Return current mount loads, condensed derivatives and physical results."""
        forces: dict[str, Array] = defaultdict(lambda: np.zeros(3))
        blocks: dict[tuple[str, str], Array] = defaultdict(lambda: np.zeros((3, 3)))
        results = []
        issues = []
        for support in self.assemblies:
            where = (*support.at.joints, *(link.joint for _, link in support.stays))
            n = len(support.mounts)
            shifts = np.array([motions.get(k, np.zeros(3))[:3] for k in where])
            mounts = support.mounts + shifts[:n]
            links = None
            if support.anchors is not None:
                lengths = np.linalg.norm(support.center - support.anchors, axis=1)
                links = Stays(
                    support.anchors + shifts[n:],
                    lengths,
                    np.array([s.stiffness.si for _, s in support.stays]),
                )
            try:
                state, jac = support.strings.solve(
                    mounts, support.force, support.center, tangent=tangent, stays=links
                )
            except Missing as exc:
                issues.append(Issue(support=support.at, reason=str(exc)))
                continue
            for i, row in enumerate(where):
                forces[row] += state.forces[i]
                if i < n:
                    forces[row] += support.upper[i]
                if jac is not None:
                    for j, column in enumerate(where):
                        blocks[row, column] += jac[i * 3 : i * 3 + 3, j * 3 : j * 3 + 3]
            results.append(support.result(mounts, state, links))
        if issues:
            raise Unresolved(issues)
        return forces, blocks, tuple(results)


def assemble(
    tower: Tower[Any],
    actions: list[tuple[float, SpanLoad]],
    equipment: dict[Seat, Array],
    joint: dict[str, Array],
) -> Spans | None:
    """Resolve each assembly once, after all case factors have been applied."""
    grouped: dict[Support, list[Span]] = defaultdict(list)
    for factor, action in actions:
        for wire in spans(action, factor):
            grouped[wire.support].append(wire)
    assemblies = []
    issues = []
    for support in dict.fromkeys((*grouped, *(s for s, _ in equipment))):
        try:
            load = equipment.get((support, None), np.zeros(3))
            upper = np.array(
                [equipment.get((support, i), np.zeros(3)) for i in range(len(support.joints))]
            )
            # A fitting entirely on a mount needs no suspended equilibrium
            # when neither a wire nor equipment pulls on the lower pins.
            if support not in grouped and (support, None) not in equipment:
                for mark, force in zip(support.joints, upper, strict=True):
                    joint[mark][:3] += force
                continue
            assemblies.append(_installed(tower, support, grouped[support], load, upper))
        except Missing as error:
            issues.append(Issue(support=support, reason=str(error)))
    if issues:
        raise Unresolved(issues)
    if not assemblies:
        return None
    result = Spans(tuple(assemblies))
    result.evaluate({}, tangent=False)
    return result
