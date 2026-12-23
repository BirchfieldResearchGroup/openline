"""Proposed sizes in millimetres, keyed to drawing marks and joint incidences."""

import json
from collections.abc import Mapping
from dataclasses import replace
from enum import Enum
from importlib.resources import files

import numpy as np

from openline import units as u
from openline.structures._spatial import unit, xyz
from openline.structures.connections import Connection
from openline.structures.geometry import Point
from openline.structures.schedule import Component, Piece, Prism, Revolution, Schedule
from openline.structures.sections import EqualAngle, Pipe

from .equipment import FrameSteel

table = files("openline.catalog.structures") / "_data" / "patagotitan" / "design.json"


class Detail(Enum):
    FOOT = "footing"
    ELBOW = "elbow plates"
    SPLICE = "leg splice"
    BOND = "leg bond"
    CLIP = "crossing"
    FORK = "fork head plate"


def details() -> dict[str, Detail]:
    """Resolve shop and analysis details from one schedule of joint marks."""
    groups = json.loads(table.read_text(encoding="utf8"))["details"]
    result = {mark: Detail(kind) for kind, marks in groups.items() for mark in marks}
    if len(result) != sum(map(len, groups.values())):
        raise ValueError("duplicate connection detail")
    return result


def _angle(piece: Piece, section: EqualAngle) -> Piece:
    """Keep both heel cuts and the two leg directions, including oblique cuts."""
    old = piece.section
    solid = piece.solid
    assert isinstance(old, EqualAngle)
    assert isinstance(solid, Prism)
    corners = np.array([(y.si, z.si) for y, z in section.corners])

    def face(points: tuple[Point, ...]) -> tuple[Point, ...]:
        h, a, b = xyz(points[0]), xyz(points[1]), xyz(points[-1])
        legs = np.array([a - h, b - h]) / old.leg.si
        return tuple(Point(u.m(x), u.m(y), u.m(z)) for x, y, z in h + corners @ legs)

    return replace(piece, section=section, solid=Prism(face(solid.first), face(solid.last)))


def angles(schedules: Mapping[str, Schedule]) -> dict[str, Schedule]:
    rows = json.loads(table.read_text(encoding="utf8"))["angles"]
    stock = {mark: EqualAngle(u.mm(b), u.mm(t)) for b, t, marks in rows for mark in marks}

    def resize(p: Piece) -> Piece:
        return _angle(p, stock.pop(p.mark)) if p.mark in stock else p

    result = {k: replace(s, pieces=tuple(map(resize, s.pieces))) for k, s in schedules.items()}
    if stock:
        raise ValueError(f"unknown angle marks {sorted(stock)}")
    return result


def _tube(
    joint: Connection, piece: Piece, section: Pipe, station: u.Length, offset: u.Length
) -> Component:
    """Locate the tube from the midpoint of the two angle toes.

    Measure the station from the working start. A signed offset along the
    line puts the tube on the gusset beside the angle in a crowded joint.
    """
    solid = piece.solid
    assert isinstance(solid, Prism)
    a = xyz(piece.start)
    axis = unit(xyz(piece.end) - a)
    midpoint = (xyz(solid.first[1]) + xyz(solid.first[-1])) / 2
    origin = midpoint - axis * ((midpoint - a) @ axis)
    length = u.mm(150 if piece.cut < u.mm(410) else 200)

    def point(distance: u.Length) -> Point:
        x, y, z = origin + distance.si * axis
        return Point(u.m(x), u.m(y) + offset, u.m(z))

    r = section.diameter / 2
    bore = r - section.thickness
    shape = Revolution(
        point(station - length / 2),
        point(station + length / 2),
        profile=((bore, u.m(0)), (r, u.m(0)), (r, length), (bore, length)),
    )
    return Component(
        mark=f"tube-{joint.mark}-{piece.mark}",
        group="Reinforcement",
        area=u.m2(section.diameter.si * length.si),
        name="gusset tube" if offset.si else "sleeve",
        shapes=(shape,),
        material=FrameSteel,
    )


def reinforce(
    joints: tuple[Connection, ...], pieces: Mapping[str, Piece]
) -> tuple[tuple[Connection, ...], tuple[Component, ...]]:
    """Assign each tube to one member and carry its loads at the rigid joint."""
    rows = json.loads(table.read_text(encoding="utf8"))["reinforcement"]
    stock = {
        (joint, mark): (Pipe(u.mm(d), u.mm(t)), u.mm(x), u.mm(y))
        for d, t, locations in rows
        for joint, mark, x, y in locations
    }
    result = []
    parts = []
    for j in joints:
        ends = []
        marks = list(j.parts)
        for i in j.members:
            position = stock.pop((j.mark, i.member), None)
            if position is not None:
                tube = _tube(j, pieces[i.member], *position)
                parts.append(tube)
                marks.append(tube.mark)
                i = replace(i, reinforcement=tube.mark)
            ends.append(i)
        result.append(
            replace(j, parts=tuple(marks), members=tuple(ends)) if len(marks) > len(j.parts) else j
        )
    if stock:
        raise ValueError(f"unknown reinforcement positions {sorted(stock)}")
    return tuple(result), tuple(parts)
