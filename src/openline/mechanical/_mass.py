"""Mass ownership and joint assignments used by gravity and vibration."""

from collections import defaultdict
from typing import Any

from openline.structures import Tower
from openline.structures.schedule import AtJoint, OnMember, OnSpan, OnSupport, Stay
from openline.structures.supports import Support

from ._errors import Unresolved
from ._takeoff import takeoff
from .results import Issue

type Points = dict[str, dict[float, float]]


# A named pin receives a direct load. None follows the moving wire seat.
type Seat = tuple[Support, int | None]
type Shares = tuple[tuple[AtJoint | OnMember | Seat, float], ...]


def placements(tower: Tower[Any], omitted: frozenset[str] = frozenset()) -> dict[str, Shares]:
    """Locate each component once using its explicit station or unique joint."""

    attached: dict[str, list[str]] = defaultdict(list)
    for joint in tower.connections:
        for mark in (*joint.parts, *joint.bolts):
            attached[mark].append(joint.mark)
    locations: dict[str, Shares] = {}
    for mark, item in tower.components.items():
        if mark in omitted:
            locations[mark] = ()
            continue
        at = item.attachment
        if anchors := item.anchors:
            locations[mark] = tuple((point, 1 / len(anchors)) for point in anchors)
        elif isinstance(at, Stay) and item.support is not None:
            locations[mark] = (
                (AtJoint(at.joint), 0.5),
                ((tower.supports[item.support], None), 0.5),
            )
        elif isinstance(at, OnSpan):
            locations[mark] = ()
        elif isinstance(at, OnSupport) and item.support is not None:
            support = tower.supports[item.support]
            shares: Shares = (((support, None), at.fraction),) if at.fraction else ()
            if at.leg is not None and at.fraction < 1:
                shares += (((support, at.leg), 1 - at.fraction),)
            locations[mark] = shares
        elif len(attached[mark]) == 1:
            locations[mark] = ((AtJoint(attached[mark][0]), 1.0),)
    return locations


def masses(
    tower: Tower[Any],
    omitted: frozenset[str] = frozenset(),
) -> tuple[dict[str, float], dict[str, float], Points, dict[Seat, float]]:
    """Member masses and each concentrated mass at its physical station."""
    locations = placements(tower, omitted)
    members = {}
    points: Points = {}
    joints: dict[str, float] = defaultdict(float)
    suspended: dict[Seat, float] = defaultdict(float)
    quantities = takeoff(tower)
    issues = []
    for item in quantities.items:
        if item.mark in omitted:
            continue
        if item.mass is None:
            issues.append(Issue(mark=item.mark, reason="a mass"))
        elif item.mark in tower.pieces:
            members[item.mark] = item.mass.si
        else:
            if item.mark not in locations:
                issues.append(Issue(mark=item.mark, reason="a unique mass attachment"))
                continue
            for at, fraction in locations[item.mark]:
                amount = item.mass.si * fraction
                if isinstance(at, OnMember):
                    stations = points.setdefault(at.member, {})
                    x = at.station.si
                    stations[x] = stations.get(x, 0.0) + amount
                elif isinstance(at, AtJoint):
                    joints[at.joint] += amount
                else:
                    suspended[at] += amount
    if issues:
        raise Unresolved(issues)
    return members, joints, points, suspended
