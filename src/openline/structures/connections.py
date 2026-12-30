"""Physical connections in a tower drawing.

A marked connection relates scheduled steel to the hardware drawn with it.
Incidences preserve the difference between a member ending at a connection
and a member passing through.
"""

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from functools import cached_property
from types import MappingProxyType
from typing import Literal

from openline.records import Record
from openline.structures.attachments import AtJoint, OnMember, Stay
from openline.structures.components import Component, Owner
from openline.structures.geometry import Point
from openline.structures.members import Member
from openline.structures.schedule import Piece, Schedule
from openline.structures.solids import Bolt
from openline.structures.spatial import xyz
from openline.structures.supports import Hold, Support, Wire
from openline.units import Length, m

__all__ = [
    "BoltGroup",
    "Connection",
    "Hole",
    "Incidence",
    "Inventory",
    "Weld",
]


def _distance(point: Point, axis: Member) -> float:
    """Distance in meters to the finite segment, including its ends."""

    def xyz(p: Point) -> tuple[float, float, float]:
        return p.across.si, p.along.si, p.height.si

    a, b, p = xyz(axis.start), xyz(axis.end), xyz(point)
    ab = [y - x for x, y in zip(a, b, strict=True)]
    ap = [y - x for x, y in zip(a, p, strict=True)]
    t = min(1.0, max(0.0, math.sumprod(ab, ap) / math.sumprod(ab, ab)))
    return math.dist(ap, [t * x for x in ab])


class Hole(Member):
    """A drilled bore, from face to face in one item at a connection."""

    part: str
    """Piece or component mark."""
    diameter: Length
    """Drilled diameter, independent of the bolt's shank diameter."""
    bolt: str | None = None
    """Bolt mark where a fastener is assigned."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if not 0 < self.diameter.si < math.inf:
            raise ValueError("invalid hole diameter")
        if not self.part.strip() or (self.bolt is not None and not self.bolt.strip()):
            raise ValueError("a hole needs nonempty part and bolt marks")

    def fits(self, bolt: Bolt) -> bool:
        """Whether this bore is coaxial, within the grip, and large enough for the shank."""
        return (
            self.diameter >= bolt.diameter
            and _distance(self.start, bolt) <= 1e-9
            and _distance(self.end, bolt) <= 1e-9
        )


class Weld(Member):
    """One straight run on the installed member, at its effective throat."""

    throat: Length

    def __post_init__(self) -> None:
        super().__post_init__()
        if not isinstance(self.throat, Length) or not 0 < self.throat.si < math.inf:
            raise ValueError("specify a positive effective weld throat")


class Incidence(Record, kw_only=False):
    """A scheduled member's place at one connection."""

    member: str
    """Piece mark."""
    at: Literal["start", "end", "through"]
    """Which working end participates, or ``through`` for a continuous member."""
    station: Length | None = None
    """Distance along a through member from its start."""
    welds: tuple[Weld, ...] = ()
    """Effective runs on this member, in structure coordinates."""
    reinforcement: str | None = None
    """Mark of a part reinforcing this member at the joint."""

    def __post_init__(self) -> None:
        if not self.member.strip() or self.at not in ("start", "end", "through"):
            raise ValueError("an incidence needs a piece mark and a location on the piece")
        if any(not isinstance(w, Weld) for w in self.welds) or len(
            {frozenset((w.start, w.end)) for w in self.welds}
        ) != len(self.welds):
            raise ValueError("specify distinct weld runs")
        if self.station is not None and not (
            self.at == "through"
            and isinstance(self.station, Length)
            and 0 < self.station.si < math.inf
        ):
            raise ValueError("a station needs a positive distance on a through member")


class BoltGroup(Record):
    """Bolts assigned together to a set of members and parts within one joint."""

    bolts: tuple[str, ...]
    """Bolt marks in drawing order."""
    members: tuple[str, ...] = ()
    """Participating piece marks."""
    parts: tuple[str, ...] = ()
    """Participating component marks, such as gussets and fillers."""

    def __post_init__(self) -> None:
        if not self.bolts or not (self.members or self.parts):
            raise ValueError("a bolt group needs bolts and their participants")
        marks = (*self.members, *self.parts, *self.bolts)
        if any(not mark.strip() for mark in marks) or len(set(marks)) != len(marks):
            raise ValueError("a bolt group needs distinct marks")


class Connection(Record):
    """A physical joint and the items known to participate in it."""

    mark: str
    """Joint identifier on the drawing."""
    name: str
    """Description, such as ``leg splice`` or ``brace joint``."""
    point: Point
    """Joint datum. Member working points can be offset from it."""
    members: tuple[Incidence, ...]
    """The participating pieces, each listed once."""
    parts: tuple[str, ...] = ()
    """Component marks, such as the gusset, filler or splice plates."""
    bolt_groups: tuple[BoltGroup, ...] = ()
    """Bolt assignments to the members and components of this joint."""
    holes: tuple[Hole, ...] = ()
    """Drilling pattern where explicitly dimensioned."""

    def __post_init__(self) -> None:
        if not self.mark.strip() or not self.name.strip():
            raise ValueError("a connection requires a mark and a name")
        if len(self.members) + len(self.parts) < 2 and not (
            self.members and self.members[0].at != "through"
        ):
            raise ValueError("a connection needs at least two items or a member terminal")
        members = tuple(end.member for end in self.members)
        items = (*members, *self.parts)
        marks = (*items, *self.bolts)
        if any(not m.strip() for m in marks) or len(set(marks)) != len(marks):
            raise ValueError("connection participants require distinct marks")
        reinforcement = [i.reinforcement for i in self.members if i.reinforcement is not None]
        if len(set(reinforcement)) != len(reinforcement) or not set(reinforcement).issubset(
            self.parts
        ):
            raise ValueError("each reinforcement must identify a distinct part of this connection")
        for group in self.bolt_groups:
            if not set(group.members).issubset(members) or not set(group.parts).issubset(
                self.parts
            ):
                raise ValueError("a bolt group must refer to its own connection")
        assigned = {mark: group for group in self.bolt_groups for mark in group.bolts}
        bores = set()
        for hole in self.holes:
            if hole.part not in items or (hole.bolt is not None and hole.bolt not in assigned):
                raise ValueError("a hole must refer to items in its own connection")
            if hole.bolt is not None:
                group = assigned[hole.bolt]
                if hole.part not in group.members and hole.part not in group.parts:
                    raise ValueError("a hole must belong to the assigned bolt group")
            key = hole.part, frozenset((hole.start, hole.end))
            if key in bores:
                raise ValueError("duplicate hole in a part")
            bores.add(key)

    @cached_property
    def bolts(self) -> tuple[str, ...]:
        """Bolt marks across all groups, each listed once."""
        return tuple(mark for group in self.bolt_groups for mark in group.bolts)

    def station(self, piece: Piece) -> Length:
        """Distance along the working line to the incidence.

        A through connection without a given station projects normally onto
        the line. Its projection must lie between the two working points.
        """
        for incidence in self.members:
            if incidence.member != piece.mark:
                continue
            if incidence.at == "start":
                return m(0)
            length = piece.working_length
            if incidence.at == "end":
                return length
            station = incidence.station
            if station is None:
                start = xyz(piece.start)
                axis = (xyz(piece.end) - start) / length.si
                station = m(float((xyz(self.point) - start) @ axis))
            if not 0 < station.si < length.si:
                raise ValueError(f"{self.mark} needs an interior station on {piece.mark}")
            return station
        raise ValueError(f"{piece.mark} does not participate in {self.mark}")

    def eccentricity(self, piece: Piece) -> Length:
        """Distance from the joint datum to the installed centroid at this incidence."""
        return m(self.point.distance(piece.centroid(self.station(piece))))

    def offset(self, piece: Piece) -> Length:
        """Distance to a participating piece's working end or continuous working axis."""
        for incidence in self.members:
            if incidence.member == piece.mark:
                if incidence.at == "through":
                    return m(_distance(self.point, piece))
                end = piece.start if incidence.at == "start" else piece.end
                return m(self.point.distance(end))
        raise ValueError(f"{piece.mark} does not participate in {self.mark}")


class Inventory(Record):
    """The members, hardware and connections of a structure."""

    schedules: tuple[Schedule, ...] = ()
    """Scheduled members when the structure does not assign them to individual parts."""
    components: tuple[Component, ...] = ()
    """Marked items in drawing order."""
    connections: tuple[Connection, ...] = ()
    """Connections in drawing order."""

    @classmethod
    def at_ends(
        cls,
        pieces: Iterable[Piece] | Mapping[str, Member],
        *,
        terminals: Iterable[Point] = (),
    ) -> "Inventory":
        """Join scheduled pieces or named bars at equal working endpoints.

        Points are matched exactly and numbered in first appearance order.
        Single ends stay open unless listed in terminals, for example at
        a wire support. A crossing alone does not create a joint.
        """
        ends: dict[Point, list[Incidence]] = defaultdict(list)
        marks: set[str] = set()
        rows = pieces.items() if isinstance(pieces, Mapping) else ((p.mark, p) for p in pieces)
        for mark, piece in rows:
            if mark in marks:
                raise ValueError(f"duplicate member mark {mark}")
            marks.add(mark)
            ends[piece.start].append(Incidence(mark, "start"))
            ends[piece.end].append(Incidence(mark, "end"))
        if not marks:
            raise ValueError("specify at least one piece")
        mounts = set(terminals)
        if mounts - ends.keys():
            raise ValueError("each terminal must be at a piece endpoint")
        return cls(
            connections=tuple(
                Connection(
                    mark=f"J{i:04}",
                    name="panel joint" if len(group) > 1 else "terminal",
                    point=p,
                    members=tuple(group),
                )
                for i, (p, group) in enumerate(ends.items(), 1)
                if len(group) > 1 or p in mounts
            )
        )

    def __post_init__(self) -> None:
        if len(self.components) != len(self._index):
            raise ValueError("component marks must be unique")
        marks = set(self._index)
        used: set[str] = set()
        reinforced: set[str] = set()
        for joint in self.connections:
            if joint.mark in marks:
                raise ValueError("connection marks must be unique")
            marks.add(joint.mark)
            for end in joint.members:
                if end.reinforcement is not None:
                    if end.reinforcement in reinforced:
                        raise ValueError("a reinforcement cannot serve multiple connections")
                    reinforced.add(end.reinforcement)
            fasteners: dict[str, Bolt] = {}
            for mark in (*joint.parts, *joint.bolts):
                item = self._index.get(mark)
                if item is None:
                    raise ValueError(f"{joint.mark} refers to an unknown component {mark}")
                grips = [shape for shape in item.shapes if isinstance(shape, Bolt)]
                if len(grips) != int(mark in joint.bolts):
                    raise ValueError(f"{joint.mark} has an invalid bolt assignment for {mark}")
                if grips:
                    fasteners[mark] = grips[0]
            for hole in joint.holes:
                if hole.bolt is not None and not hole.fits(fasteners[hole.bolt]):
                    raise ValueError(f"{hole.bolt} does not fit the hole in {hole.part}")
            if used.intersection(joint.bolts):
                raise ValueError("a bolt cannot be assigned to multiple connections")
            used.update(joint.bolts)
        joints = {joint.mark for joint in self.connections}
        for item in self.components:
            for location in item.anchors:
                if isinstance(location, AtJoint) and location.joint not in joints:
                    raise ValueError(f"{item.mark} refers to an unknown joint {location.joint}")

    @cached_property
    def _index(self) -> dict[str, Component]:
        return {item.mark: item for item in self.components}

    @property
    def by_mark(self) -> Mapping[str, Component]:
        """Physical components indexed by their mark."""
        return MappingProxyType(self._index)

    def check(self, pieces: Mapping[str, Piece], supports: tuple[Support, ...]) -> None:
        """Check the drawing's references against the structure that carries it."""
        if pieces.keys() & self._index.keys() or any(j.mark in pieces for j in self.connections):
            raise ValueError("piece marks cannot be reused for components or connections")
        marks = {j.mark for j in self.connections}
        for support in supports:
            if not marks.issuperset(support.joints):
                raise ValueError("support refers to an unknown joint")
        for joint in self.connections:
            for end in joint.members:
                if end.member not in pieces:
                    raise ValueError(f"{joint.mark} refers to an unknown piece {end.member}")
        for item in self.components:
            for location in item.anchors:
                if isinstance(location, OnMember):
                    piece = pieces.get(location.member)
                    if piece is None:
                        raise ValueError(
                            f"{item.mark} refers to an unknown piece {location.member}"
                        )
                    if location.station > piece.working_length:
                        raise ValueError(f"{item.mark} has a station outside {location.member}")
            if item.support is None:
                continue
            if item.support >= len(supports):
                raise ValueError(f"{item.mark} refers to an unknown support")
            attachment = item.attachment
            if isinstance(attachment, Stay):
                at = supports[item.support]
                if (
                    attachment.joint not in marks
                    or at.hold not in (Hold.SUSPENSION, Hold.V_STRING)
                    or not at.joints
                ):
                    raise ValueError(f"{item.mark} needs a joint and a suspended seat")
            wire = supports[item.support].wire
            if wire is not Wire.PHASE and (
                item.phase is not None or item.owner in (Owner.STRING, Owner.YOKE, Owner.SPACER)
            ):
                raise ValueError(f"{item.mark} needs a phase support")
            if item.owner is Owner.SHIELD and wire is not Wire.SHIELD:
                raise ValueError(f"{item.mark} needs a shield support")

    def __str__(self) -> str:
        items, joints = len(self.components), len(self.connections)
        return (
            f"{items} component{'s' if items != 1 else ''}, "
            f"{joints} connection{'s' if joints != 1 else ''}"
        )
