"""Mass ownership and joint assignments used by gravity and vibration."""

from collections import defaultdict
from typing import Any

from openline.structures import Tower
from openline.structures.schedule import AtJoint, OnMember

from ._errors import Unresolved
from ._takeoff import takeoff
from .results import Issue

type Points = dict[str, dict[float, float]]


def placements(tower: Tower[Any]) -> dict[str, AtJoint | OnMember]:
    """Locate each component once using its explicit station or unique joint."""

    attached: dict[str, list[str]] = defaultdict(list)
    for joint in tower.connections:
        for mark in (*joint.parts, *joint.bolts):
            attached[mark].append(joint.mark)
    locations: dict[str, AtJoint | OnMember] = {}
    for mark, item in tower.components.items():
        if item.attachment is not None:
            locations[mark] = item.attachment
        elif len(attached[mark]) == 1:
            locations[mark] = AtJoint(attached[mark][0])
    return locations


def masses(tower: Tower[Any]) -> tuple[dict[str, float], dict[str, float], Points]:
    """Member masses and each concentrated mass at its physical station."""
    locations = placements(tower)
    members = {}
    points: Points = {}
    joints: dict[str, float] = defaultdict(float)
    quantities = takeoff(tower)
    issues = []
    for item in quantities.items:
        if item.mass is None:
            issues.append(Issue(mark=item.mark, reason="a mass"))
        elif item.mark in tower.pieces:
            members[item.mark] = item.mass.si
        else:
            attachment = locations.get(item.mark)
            if isinstance(attachment, OnMember):
                stations = points.setdefault(attachment.member, {})
                x = attachment.station.si
                stations[x] = stations.get(x, 0.0) + item.mass.si
            elif isinstance(attachment, AtJoint):
                joints[attachment.joint] += item.mass.si
            else:
                issues.append(Issue(mark=item.mark, reason="a unique mass attachment"))
    if issues:
        raise Unresolved(issues)
    return members, joints, points
