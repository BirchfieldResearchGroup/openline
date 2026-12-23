"""Physical connections in a tower drawing.

A marked connection relates scheduled steel to the hardware drawn with it.
Incidences preserve the difference between a member ending at a connection
and a member passing through. Neither implies fixity or an analysis node.
"""

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from enum import Enum, auto
from functools import cached_property
from types import MappingProxyType
from typing import Literal

from openline.records import Record
from openline.structures._spatial import xyz
from openline.structures.foundations import Springs
from openline.structures.geometry import Point
from openline.structures.members import Member
from openline.structures.schedule import (
    AtJoint,
    AxialCapacity,
    Bolt,
    Component,
    OnMember,
    OnSupport,
    Owner,
    Piece,
    Stay,
)
from openline.structures.supports import Hold, Support, Wire
from openline.units import Area, Force, ForcePerLength, Length, RotationalStiffness, m

__all__ = [
    "Attachment",
    "BoltGroup",
    "Brace",
    "Connection",
    "Hole",
    "Incidence",
    "Inventory",
    "Release",
    "Restraint",
    "Weld",
]


class Attachment(Enum):
    """Transfer translation only, or translation and rotation, at the member axis."""

    PINNED = auto()
    RIGID = auto()


class Release(Record):
    """Rotations about local member axes. True frees a rotation, a stiffness springs it.

    x runs from start to end. y and z are the installed section axes.
    Omitted rotations follow the joint.
    """

    x: bool | RotationalStiffness = False
    y: bool | RotationalStiffness = False
    z: bool | RotationalStiffness = False

    def __post_init__(self) -> None:
        for k in (self.x, self.y, self.z):
            if not isinstance(k, bool) and not (
                isinstance(k, RotationalStiffness) and 0 < k.si < math.inf
            ):
                raise ValueError("invalid release stiffness")
        if not any((self.x, self.y, self.z)):
            raise ValueError("release at least one rotation")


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


class Brace(Record):
    """Available lateral restraint against bending about each principal axis.

    Supply installed system stiffness (including the supporting steel) and
    transverse resistance. Omit an axis when it remains unbraced.
    """

    force: Force | None = None
    shear_area: Area | None = None
    """Effective shear area in lieu of a specified force limit."""
    major: ForcePerLength | None = None
    minor: ForcePerLength | None = None

    def __post_init__(self) -> None:
        if (self.force is None) == (self.shear_area is None):
            raise ValueError("specify either brace resistance or shear area")
        if self.shear_area is not None and (
            not isinstance(self.shear_area, Area) or not 0 < self.shear_area.si < math.inf
        ):
            raise ValueError("specify positive brace shear area")
        if self.force is not None and (
            not isinstance(self.force, Force) or not 0 < self.force.si < math.inf
        ):
            raise ValueError("specify positive brace resistance")
        if (self.major is None and self.minor is None) or any(
            k is not None and (not isinstance(k, ForcePerLength) or not 0 < k.si < math.inf)
            for k in (self.major, self.minor)
        ):
            raise ValueError("specify positive stiffness on at least one brace axis")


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
    capacity: AxialCapacity | None = None
    """Axial force the attachment can transfer along this member, where specified."""
    attachment: Attachment | Release | None = None
    """How the member is attached. Through members remain continuous."""
    station: Length | None = None
    """Distance along a through member from its start."""
    rigid_offset: bool = False
    """Carry the joint's motion to a noncoincident member station by a rigid arm."""
    brace: Brace | None = None
    """Intermediate lateral restraint supplied by this connection."""
    welds: tuple[Weld, ...] = ()
    """Effective runs on this member, in structure coordinates."""
    legs: Literal[1, 2] | None = None
    """Number of angle legs engaged at a terminal."""
    reinforcement: str | None = None
    """Mark of a part reinforcing this member at the joint."""

    def __post_init__(self) -> None:
        if self.legs is not None and (
            self.at == "through" or type(self.legs) is not int or self.legs not in (1, 2)
        ):
            raise ValueError("specify one or two connected legs at a terminal")
        if not self.member.strip() or self.at not in ("start", "end", "through"):
            raise ValueError("an incidence needs a piece mark and a location on the piece")
        if any(not isinstance(w, Weld) for w in self.welds) or len(
            {frozenset((w.start, w.end)) for w in self.welds}
        ) != len(self.welds):
            raise ValueError("specify distinct weld runs")
        if self.brace is not None and (not isinstance(self.brace, Brace) or self.at != "through"):
            raise ValueError("a brace requires a through incidence")
        if self.station is not None and not (
            self.at == "through"
            and isinstance(self.station, Length)
            and 0 < self.station.si < math.inf
        ):
            raise ValueError("a station needs a positive distance on a through member")
        if self.attachment is not None and not isinstance(self.attachment, Attachment | Release):
            raise ValueError("invalid attachment")
        if type(self.rigid_offset) is not bool:
            raise ValueError("specify whether the offset is rigid")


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


class Restraint(Record):
    """Motions prevented at a joint, in the structure's coordinates."""

    across: bool = False
    """Restrained across the line."""
    along: bool = False
    """Restrained along the line."""
    up: bool = False
    """Restrained vertically."""
    rotation_across: bool = False
    rotation_along: bool = False
    rotation_up: bool = False

    @property
    def directions(self) -> tuple[bool, ...]:
        """Translations followed by rotations."""
        return (
            self.across,
            self.along,
            self.up,
            self.rotation_across,
            self.rotation_along,
            self.rotation_up,
        )

    def __post_init__(self) -> None:
        directions = self.directions
        if not all(isinstance(x, bool) for x in directions) or not any(directions):
            raise ValueError("a restraint needs a restrained direction")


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
    restraint: Restraint | None = None
    """External restraint where specified, including at foundations."""
    springs: Springs | None = None
    """Elastic support in unrestrained directions."""

    def __post_init__(self) -> None:
        if not self.mark.strip() or not self.name.strip():
            raise ValueError("a connection requires a mark and a name")
        if len(self.members) + len(self.parts) < 2 and not (
            self.members and (self.restraint or self.springs or self.members[0].attachment)
        ):
            raise ValueError("a connection needs at least two items or a defined member terminal")
        if (
            self.restraint
            and self.springs
            and any(
                fixed and spring is not None
                for fixed, spring in zip(
                    self.restraint.directions, self.springs.directions, strict=True
                )
            )
        ):
            raise ValueError("a fixed direction cannot also have a spring")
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
    """A tower's component schedule and the connections documented for it."""

    components: tuple[Component, ...] = ()
    """Marked items in drawing order."""
    connections: tuple[Connection, ...] = ()
    """Connections in drawing order."""

    @classmethod
    def at_ends(
        cls,
        pieces: Iterable[Piece],
        *,
        attachment: Attachment | None,
        restraints: Mapping[Point, Restraint] | None = None,
    ) -> "Inventory":
        """Join explicitly scheduled members at equal working endpoints.

        Points are matched exactly and numbered in first appearance order.
        No intersection, offset, support or through connection is inferred.
        Supply the joint model and the restraints at their actual points.
        """
        ends: dict[Point, list[Incidence]] = defaultdict(list)
        marks: set[str] = set()
        for piece in pieces:
            if piece.mark in marks:
                raise ValueError(f"duplicate member mark {piece.mark}")
            marks.add(piece.mark)
            ends[piece.start].append(Incidence(piece.mark, "start", attachment=attachment))
            ends[piece.end].append(Incidence(piece.mark, "end", attachment=attachment))
        boundary = restraints or {}
        if not marks or boundary.keys() - ends.keys():
            raise ValueError("specify members and locate restraints at their endpoints")
        return cls(
            connections=tuple(
                Connection(
                    mark=f"J{i:04}",
                    name="panel joint",
                    point=p,
                    members=tuple(group),
                    restraint=boundary.get(p),
                )
                for i, (p, group) in enumerate(ends.items(), 1)
                if len(group) > 1 or attachment is not None or p in boundary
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
        """Check the drawing's references against the tower that carries it."""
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
            if isinstance(attachment, OnSupport):
                support = supports[item.support]
                if not support.joints or (
                    attachment.leg is not None
                    and (
                        attachment.leg >= len(support.joints)
                        or support.hold not in (Hold.SUSPENSION, Hold.V_STRING, Hold.STRAIN)
                    )
                ):
                    raise ValueError(f"{item.mark} needs a valid supporting mount")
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
