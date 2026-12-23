"""Proposed connections supplementing the marked plates on the drawing."""

from collections.abc import Mapping
from dataclasses import replace
from itertools import chain

from openline.structures.connections import (
    Attachment,
    Brace,
    Connection,
    Incidence,
    Inventory,
    Release,
    Restraint,
)
from openline.structures.geometry import Point
from openline.structures.schedule import Cylinder, Piece
from openline.structures.supports import Support
from openline.units import kn, kn_m_per_rad, kn_per_m, m

from .steelwork import Detail, details

_FIXED = Restraint(
    across=True, along=True, up=True, rotation_across=True, rotation_along=True, rotation_up=True
)


def _start(mark: str) -> Incidence:
    return Incidence(mark, "start")


def _end(mark: str) -> Incidence:
    return Incidence(mark, "end")


def _through(piece: Piece, fraction: float) -> Incidence:
    return Incidence(piece.mark, "through", station=piece.working_length * fraction)


def _across(piece: Piece, x: float) -> Incidence:
    return _through(piece, (x - piece.start.across.si) / (piece.end.across - piece.start.across).si)


def _clips(joints: dict[str, Connection], pieces: Mapping[str, Piece]) -> None:
    """Connect both ends of the hip ties, leg ties and internal bridge struts."""

    def add(number: int, host: Incidence) -> None:
        j = joints[f"J{number:04}"]
        joints[j.mark] = replace(j, members=(*j.members, host))

    for face, braces in enumerate(((64, 132), (30, 140), (72, 98), (38, 106))):
        for level in range(3):
            for side, n in enumerate(braces):
                add(
                    29 + 6 * face + 2 * level + side, _through(pieces[f"BO{n:03}"], (level + 1) / 4)
                )
    for number, n in enumerate((2, 8, 4, 6) * 2, 57):
        leg = pieces[f"LE{n:03}"]
        z = joints[f"J{number:04}"].point.height
        add(
            number,
            _through(leg, (z - leg.start.height).si / (leg.end.height - leg.start.height).si),
        )
    for first, x in ((103, -6.226), (107, -7.574), (115, 6.226), (119, 7.574)):
        for number, n in enumerate((1, 4, 3, 2), first):
            add(number, _across(pieces[f"BR{n:03}"], x))


def _waist(joints: dict[str, Connection], pieces: Mapping[str, Piece]) -> None:
    # Side ties cross the corners at the leg heads. The inner forks bear
    # on the two horizontal diaphragms spanning between these corners.
    for number, first in ((93, 1), (96, 5)):
        j = joints[f"J{number:04}"]
        joints[j.mark] = replace(
            j, members=(*j.members, _start(f"FO{first:03}"), _start(f"FO{first + 8:03}"))
        )
    for number, leg, fork, tie, end in (
        (94, 2, 3, 25, _start),
        (97, 4, 7, 25, _end),
        (95, 6, 11, 27, _start),
        (98, 8, 15, 27, _end),
    ):
        j = joints[f"J{number:04}"]
        joints[j.mark] = replace(
            j,
            members=(
                *j.members,
                _end(f"LE{leg:03}"),
                _start(f"FO{fork:03}"),
                end(f"BO{tie:03}"),
                end(f"BO{tie + 1:03}"),
            ),
        )
    for i in range(1, 9):
        lower = pieces[f"FO{2 * i - 1:03}"]
        mark = f"E{i}"
        joints[mark] = Connection(
            mark=mark,
            name="fork elbow",
            point=lower.end,
            members=(_end(lower.mark), _start(f"FO{2 * i:03}")),
        )


def _bridge(
    joints: dict[str, Connection], pieces: Mapping[str, Piece], supports: tuple[Support, ...]
) -> None:
    # Each hanger diaphragm joins the two soffit chords. Two of these
    # diaphragms also splice the wing chords to the center span.
    for number, pin in enumerate(chain.from_iterable(s.mounts for s in supports[2:]), 123):
        assert isinstance(pin, Point)
        j = joints[f"J{number:04}"]
        members: tuple[Incidence, ...]
        if number in (124, 127):
            end = _start if number == 124 else _end
            wing = 9 if number == 124 else 5
            members = (
                end("BR001"),
                end("BR003"),
                _start(f"BR{wing:03}"),
                _start(f"BR{wing + 2:03}"),
            )
        else:
            first = {123: 9, 125: 1, 126: 1, 128: 5}[number]
            members = tuple(_across(pieces[f"BR{n:03}"], pin.across.si) for n in (first, first + 2))
        joints[j.mark] = replace(j, point=pin, members=members)
    for side, first in ((1, 9), (2, 5)):
        for k in (2, 4):
            chord = pieces[f"BR{first + k - 1:03}"]
            end = _start if side == 1 else _end
            mark = f"B{side}-{k}"
            joints[mark] = Connection(
                mark=mark,
                name="top chord splice",
                point=chord.start,
                members=(end(f"BR{k:03}"), _start(chord.mark)),
            )
        tip = pieces[f"BR{first:03}"].end
        mark = f"T{side}"
        joints[mark] = Connection(
            mark=mark,
            name="bridge tip",
            point=replace(tip, along=m(0)),
            members=tuple(_end(f"BR{n:03}") for n in range(first, first + 4)),
            parts=(f"tip-plate-{side}",),
        )
        peak = supports[side - 1]
        assert isinstance(peak.point, Point)
        mark = peak.joints[0]
        joints[mark] = Connection(
            mark=mark,
            name="shield peak",
            point=peak.point,
            members=tuple(_end(f"PE{n:03}") for n in range(4 * side - 3, 4 * side + 1)),
            parts=(f"peak-cap-{side}",),
        )
    for i, n in enumerate((2, 4, 10, 12, 2, 4, 6, 8), 1):
        foot = pieces[f"PE{i:03}"]
        mark = f"P{i}"
        joints[mark] = Connection(
            mark=mark,
            name="peak foot",
            point=foot.start,
            members=(_start(foot.mark), _across(pieces[f"BR{n:03}"], foot.start.across.si)),
        )


def connections(
    drawing: Inventory, pieces: Mapping[str, Piece], supports: tuple[Support, ...]
) -> tuple[Connection, ...]:
    """Retain each drawing mark and assign rigid arms to the member centroids."""
    design = details()
    joints = {j.mark: j for j in drawing.connections}
    for joint in drawing.connections:
        if design.get(joint.mark) is Detail.FOOT:
            (pier,) = drawing.by_mark[joint.parts[0]].shapes
            assert isinstance(pier, Cylinder)
            joints[joint.mark] = replace(
                joint, point=replace(pier.start, height=m(0)), restraint=_FIXED
            )
        if design.get(joint.mark) is Detail.BOND:
            (end,) = joint.members
            piece = pieces[end.member]
            station = m(1.65)
            joints[joint.mark] = replace(
                joint, point=piece.centroid(station), members=(replace(end, station=station),)
            )
    _clips(joints, pieces)
    _waist(joints, pieces)
    _bridge(joints, pieces, supports)
    crossing = Release(x=kn_m_per_rad(50), y=kn_m_per_rad(50), z=kn_m_per_rad(50))
    clip = Brace(major=kn_per_m(2000), minor=kn_per_m(2000), force=kn(25))
    diaphragm = Brace(major=kn_per_m(20000), minor=kn_per_m(20000), force=kn(150))
    # A group of clips on the same diaphragm supplies one restraint.
    # Keep a single station in a 300 mm joint zone, including the end zones.
    stations = {mark: [0.0, p.working_length.si] for mark, p in pieces.items()}
    braced = set()
    for j in joints.values():
        if design.get(j.mark) in (Detail.BOND, Detail.ELBOW):
            continue
        for incidence in j.members:
            if incidence.at == "through":
                mark = incidence.member
                x = j.station(pieces[mark]).si
                if min(abs(x - y) for y in stations[mark]) >= 0.3:
                    stations[mark].append(x)
                    braced.add((j.mark, mark))
    return tuple(
        replace(
            j,
            members=tuple(
                replace(
                    i,
                    attachment=crossing if design.get(j.mark) is Detail.CLIP else Attachment.RIGID,
                    brace=(clip if design.get(j.mark) is Detail.CLIP else diaphragm)
                    if (j.mark, i.member) in braced
                    else None,
                    rigid_offset=True,
                    station=j.station(pieces[i.member]) if i.at == "through" else None,
                )
                for i in j.members
            ),
        )
        for j in joints.values()
    )
