"""Environmental actions on a tower's steel and explicitly exposed components."""

import math
from typing import TYPE_CHECKING, Any

import numpy as np

from openline import units as u
from openline.records import Missing
from openline.structures import Tower
from openline.structures._spatial import Array, xyz
from openline.structures.schedule import AtJoint, OnMember, Piece, Prism
from openline.structures.sections import Circle, EqualAngle, UnequalAngle

from ._mass import Seat, placements
from .loads import Ice, Wind
from .results import Issue

if TYPE_CHECKING:
    from ._loading import Loading


def _scale(load: Ice | Wind, mark: str, z: float) -> float:
    return math.prod(e.factor for e in load.exposure if e._applies(mark, z))


def _coating(piece: Piece, t: float) -> float:
    """Area of a radial coating on the outside of the installed section."""
    if not t:
        return 0.0
    section = piece.section
    if isinstance(section, Circle):
        return math.pi * t * (section.diameter.si + t)
    points = np.array([(y.si, z.si) for y, z in section.corners])
    edges = np.roll(points, -1, axis=0) - points
    perimeter = float(np.linalg.norm(edges, axis=1).sum())
    if isinstance(section, EqualAngle | UnequalAngle):
        # Five quarter circles at outer corners. The two inward strips
        # overlap in one square at the heel.
        if t > min(np.linalg.norm(edges[2]), np.linalg.norm(edges[3])):
            raise Missing("ice thickness exceeds the clear leg of this angle")
        return perimeter * t + (5 * math.pi / 4 - 1) * t * t
    for a, b in zip(edges, np.roll(edges, -1, axis=0), strict=True):
        if a[0] * b[1] < a[1] * b[0]:
            raise Missing("ice section for a re-entrant profile")
    return perimeter * t + math.pi * t * t


def _drag(piece: Piece, flow: Array, t: float) -> Array:
    axis = piece._placement[0][0]
    normal: Array = flow - (flow @ axis) * axis
    ratio = float(np.linalg.norm(normal))
    if ratio < 1e-12:
        return np.zeros(3)
    if isinstance(piece.solid, Prism):
        width_axis = np.cross(axis, normal) / ratio
        width = float(np.ptp([xyz(x) @ width_axis for x in piece.solid.first]))
    else:
        width = 2 * piece.solid.profile[1][0].si
    return (width + 2 * t) * ratio * normal


def apply(
    tower: Tower[Any],
    target: "Loading",
    action: Wind | Ice,
    factor: float,
    ice: Ice | None,
    equipment: dict[Seat, Array],
) -> list[Issue]:
    """Apply the action once at the actual member or component load path."""
    issues: list[Issue] = []
    if isinstance(action, Wind):
        flow = np.array([math.sin(action.direction.si), math.cos(action.direction.si), 0.0])
        scale = factor * action.pressure.si * action.drag
        vector = scale * flow
        components = {mark: x.si for mark, x in action.areas}
        missing = "an exposed wind area"
    else:
        vector = np.array([0.0, 0.0, -factor * action.density.si * u.GRAVITY])
        components = {mark: x.si for mark, x in action.volumes}
        missing = "an ice volume"
    unknown = set(components) - tower.components.keys()
    for row in action.exposure:
        unknown.update(set(row.marks) - tower.components.keys() - tower.pieces.keys())
    if unknown:
        raise ValueError(f"unknown weather load marks {', '.join(sorted(unknown))}")
    for p in tower.pieces.values():
        z = (p.start.height.si + p.end.height.si) / 2
        t = ice.thickness.si * _scale(ice, p.mark, z) if ice else 0.0
        try:
            if isinstance(action, Wind):
                load = scale * _scale(action, p.mark, z) * _drag(p, flow, t)
            else:
                load = vector * _coating(p, t)
        except Missing as exc:
            issues.append(Issue(mark=p.mark, reason=str(exc)))
            continue
        target.line[p.mark] += load * p.cut.si / p.working_length.si

    joints = {j.mark: j.point.height.si for j in tower.connections}
    anchors = placements(tower)
    for mark in tower.components:
        if mark in target.omitted:
            continue
        if anchors.get(mark) == ():
            if components.get(mark):
                raise ValueError(f"{mark} receives its weather load from the span")
            continue
        if mark not in components:
            area = tower.components[mark].area
            if area is None:
                issues.append(Issue(mark=mark, reason=missing))
                continue
            if isinstance(action, Wind):
                components[mark] = area.si * (ice.area_factor if ice else 1.0)
            else:
                components[mark] = 2 * area.si * action.thickness.si
        if not components[mark]:
            continue
        if mark not in anchors:
            issues.append(Issue(mark=mark, reason="a unique weather load attachment"))
            continue
        for at, fraction in anchors[mark]:
            if isinstance(at, AtJoint):
                z = joints[at.joint]
                force = target.joint[at.joint][:3]
            elif isinstance(at, OnMember):
                z = tower.pieces[at.member].centroid(at.station).height.si
                stations = target.concentrated.setdefault(at.member, {})
                force = stations.setdefault(at.station.si, np.zeros(3))
            else:
                support, pin = at
                z = support.point.height.si if pin is None else joints[support.joints[pin]]
                force = equipment[at]
            force += fraction * vector * components[mark] * _scale(action, mark, z)
    return issues
