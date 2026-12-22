"""Parametric working geometry for a three-phase suspension tower."""

import math
from collections import defaultdict
from itertools import pairwise
from typing import Literal

import numpy as np

from openline.hardware import InsulatorString, Mounting, Yoke
from openline.materials import Steel
from openline.records import Record
from openline.structures._spatial import basis, unit, xyz
from openline.units import Angle, Density, Length, Voltage, m

from . import Envelope, Ground, Tower
from .connections import Connection, Incidence, Inventory
from .geometry import Point
from .panels import Base, Body, Crossarm, Head, Leg, Peak
from .schedule import EqualAngle, Piece, Prism, Schedule
from .supports import Hold, Support, Wire

__all__ = ["Suspension"]

type _Role = Literal["chord", "brace", "strut"]


def _point(x: float, y: float, z: float) -> Point:
    return Point(m(x), m(y), m(z))


def _angle(start: Point, end: Point, section: EqualAngle) -> Prism:
    """Place the section centroid on the working line, with square end cuts."""

    a, b = xyz(start), xyz(end)
    axes = basis(unit(b - a))
    leg, t = section.leg.si, section.thickness.si
    # First moment of the two legs less the doubly counted heel.
    offset = (leg**2 + leg * t - t**2) / (2 * (2 * leg - t))
    corners = np.array([(0, 0), (leg, 0), (leg, t), (t, t), (t, leg), (0, leg)])
    profile = (corners - offset) @ axes[:, :2].T
    return Prism(tuple(_point(*p) for p in a + profile), tuple(_point(*p) for p in b + profile))


class _Frame:
    """Generate one schedule per part, sharing joint datums across parts."""

    def __init__(self, chord: EqualAngle, brace: EqualAngle, density: Density) -> None:
        self.chord = chord
        self.brace = brace
        self.density = density
        self.members: dict[str, list[Piece]] = defaultdict(list)
        self.joints: dict[Point, list[Incidence]] = defaultdict(list)

    def bar(self, part: str, role: _Role, a: Point, b: Point) -> None:
        section = self.chord if role == "chord" else self.brace
        mark = f"{part}-{len(self.members[part]) + 1:03}"
        piece = Piece(a, b, mark=mark, role=role, section=section, solid=_angle(a, b, section))
        self.members[part].append(piece)
        self.joints[a].append(Incidence(mark, "start"))
        self.joints[b].append(Incidence(mark, "end"))

    def cross(self, part: str, a: Point, b: Point, c: Point, d: Point) -> None:
        self.bar(part, "brace", a, d)
        self.bar(part, "brace", b, c)

    def schedule(self, part: str, group: str) -> Schedule:
        return Schedule(
            group=group, material=Steel, density=self.density, pieces=tuple(self.members[part])
        )

    def inventory(self) -> Inventory:
        joints = tuple(
            Connection(mark=f"J{i:04}", name="panel joint", point=p, members=tuple(ends))
            for i, (p, ends) in enumerate(self.joints.items(), 1)
            if len(ends) > 1
        )
        return Inventory(connections=joints)

    def envelope(self) -> Envelope:
        points = [
            p
            for members in self.members.values()
            for piece in members
            for p in (*piece.solid.first, *piece.solid.last)
        ]
        return Envelope(
            min(p.across for p in points),
            max(p.across for p in points),
            max(p.height for p in points),
        )


class Suspension(Record):
    """A square tapered body, two fork legs, a box bridge and two shield peaks.

    Dimensions locate working lines above grade. Each generated member has a
    square-cut equal-angle section. The panel joints identify common endpoints.
    Crossing braces pass through independently. No bolts or plates are inferred.
    """

    base: Length
    """Width across leg centerlines at grade."""
    waist: Length
    """Elevation of the top of the tapered body."""
    waist_width: Length
    """Width of the square waist."""
    bridge: Length
    """Elevation of the lower bridge chords."""
    width: Length
    """Full span of the bridge across the line."""
    depth: Length
    """Vertical depth of the box bridge."""
    breadth: Length
    """Width of the box bridge along the line."""
    fork_spacing: Length
    """Transverse separation of the two forks at the bridge."""
    peak: Length
    """Elevation of the two shield peaks."""
    shield_spacing: Length
    """Transverse separation of the shield peaks."""
    phase_spacing: Length
    """Distance between neighboring bundle centers."""
    v_angle: Angle
    """Included angle between the two string legs."""
    body_panels: int
    """Number of equal-height bays below the waist."""
    fork_panels: int
    """Number of equal-height bays from waist to bridge."""
    hanger_drop: Length = m(0)
    """Distance from the lower bridge chord to each top string pin."""
    shield_drop: Length = m(0)
    """Distance from the peak to its shield attachment."""

    def __post_init__(self) -> None:
        sizes = (
            self.base,
            self.waist,
            self.waist_width,
            self.bridge,
            self.depth,
            self.width,
            self.breadth,
            self.peak,
            self.fork_spacing,
            self.shield_spacing,
            self.phase_spacing,
        )
        if any(not isinstance(x, Length) or not 0 < x.si < math.inf for x in sizes):
            raise ValueError("tower dimensions must be positive finite lengths")
        if any(
            not isinstance(x, Length) or not 0 <= x.si < math.inf
            for x in (self.hanger_drop, self.shield_drop)
        ):
            raise ValueError("attachment drops must be nonnegative finite lengths")
        if not (
            self.waist < self.bridge - self.hanger_drop
            and self.bridge + self.depth < self.peak - self.shield_drop
        ):
            raise ValueError("waist, hangers, bridge and shield attachments must be ordered")
        if not (
            self.waist_width <= self.base
            and self.waist_width < self.fork_spacing < self.shield_spacing < self.width
        ):
            raise ValueError("invalid waist, base, fork or peak spacing")
        if not isinstance(self.v_angle, Angle) or not 0 < self.v_angle.si < math.pi:
            raise ValueError("the included angle must lie between zero and 180 degrees")
        if any(type(n) is not int or n < 1 for n in (self.body_panels, self.fork_panels)):
            raise ValueError("panel counts must be positive integers")

    def build(
        self,
        name: str,
        *,
        insulator: InsulatorString,
        yoke: Yoke,
        chord: EqualAngle,
        brace: EqualAngle,
        density: Density,
        voltage: Voltage | None = None,
    ) -> Tower[Ground]:
        """Build a regular tower with the requested sections, V assemblies and voltage class."""
        if not name.strip() or (voltage is not None and not 0 < voltage.si < math.inf):
            raise ValueError("a tower requires a name and any voltage must be positive and finite")
        seat = yoke.seat
        if seat is None:
            raise ValueError("a two-pin V yoke is required")
        half = self.v_angle.si / 2
        reach = seat.spacing.si / 2 + insulator.span.si * math.sin(half)
        centers = (-self.phase_spacing.si, 0.0, self.phase_spacing.si)
        if 2 * reach >= self.phase_spacing.si or centers[-1] + reach > self.width.si / 2:
            raise ValueError("phase hangers must be separate and within the bridge")
        pin = self.bridge.si - self.hanger_drop.si
        height = pin - insulator.span.si * math.cos(half) - seat.rise.si
        if height <= self.waist.si:
            raise ValueError("the bundle centers must be above the waist")
        phases = tuple(
            Support(
                Wire.PHASE,
                _point(x, 0, height),
                Hold.V_STRING,
                mounts=(_point(x - reach, 0, pin), _point(x + reach, 0, pin)),
                seat=seat,
            )
            for x in centers
        )
        shields = tuple(
            Support(
                Wire.SHIELD,
                _point(side * self.shield_spacing.si / 2, 0, self.peak.si - self.shield_drop.si),
                Hold.CLAMP,
            )
            for side in (-1, 1)
        )
        frame = _Frame(chord, brace, density)
        self._body(frame)
        self._bridge(frame, {p.across.si for s in phases for p in s.mounts})
        return Tower(
            name=name,
            datum=Ground((m(0),)),
            voltages=() if voltage is None else (voltage,),
            line_angles=(),
            bases=(Base(m(0), self.base),),
            envelope=frame.envelope(),
            legs=tuple(Leg(construction=frame.schedule(f"L{i}", "Legs")) for i in range(4)),
            body=(Body(construction=frame.schedule("B", "BodyBracing")),),
            head=(Head(construction=frame.schedule("F", "Fork")),),
            crossarms=(Crossarm(construction=frame.schedule("C", "Bridge")),),
            peaks=tuple(Peak(construction=frame.schedule(f"P{i}", "Peaks")) for i in range(2)),
            supports=(*shields, *phases),
            mountings=(
                *(Mounting(at=s) for s in shields),
                *(Mounting(at=s, insulator=insulator, yoke=yoke) for s in phases),
            ),
            inventory=frame.inventory(),
        )

    def _body(self, frame: _Frame) -> None:
        # Reuse the actual end rows at all part boundaries so shared pins are identical.
        def square(width: float, z: float) -> list[Point]:
            return [
                _point(x * width / 2, y * width / 2, z)
                for x, y in ((-1, -1), (-1, 1), (1, 1), (1, -1))
            ]

        row = square(self.base.si, 0)
        for level in range(1, self.body_panels + 1):
            t = level / self.body_panels
            top = square((1 - t) * self.base.si + t * self.waist_width.si, t * self.waist.si)
            for i in range(4):
                j = (i + 1) % 4
                frame.bar(f"L{i}", "chord", row[i], top[i])
                frame.bar("B", "strut", top[i], top[j])
                frame.cross("B", row[i], row[j], top[i], top[j])
            frame.cross("B", top[0], top[1], top[3], top[2])
            row = top
        for side, start in ((-1, row[:2]), (1, row[2:][::-1])):
            for level in range(1, self.fork_panels + 1):
                t = level / self.fork_panels
                x = side * ((1 - t) * self.waist_width.si + t * self.fork_spacing.si) / 2
                y = ((1 - t) * self.waist_width.si + t * self.breadth.si) / 2
                z = (1 - t) * self.waist.si + t * self.bridge.si
                end = [_point(x, -y, z), _point(x, y, z)]
                for a, b in zip(start, end, strict=True):
                    frame.bar("F", "chord", a, b)
                frame.cross("F", start[0], start[1], end[0], end[1])
                if level < self.fork_panels:
                    frame.bar("F", "strut", end[0], end[1])
                start = end

    def _bridge(self, frame: _Frame, hangers: set[float]) -> None:
        z, y = self.bridge.si, self.breadth.si / 2
        limits = (self.width.si / 2, self.fork_spacing.si / 2, self.shield_spacing.si / 2)
        stations = sorted(hangers | {s * x for x in limits for s in (-1, 1)})
        rows: dict[float, tuple[Point, ...]] = {}
        for x in stations:
            row = (
                _point(x, -y, z),
                _point(x, y, z),
                _point(x, -y, z + self.depth.si),
                _point(x, y, z + self.depth.si),
            )
            rows[x] = row
            if x in hangers:
                center = _point(x, 0, z)
                frame.bar("C", "strut", row[0], center)
                frame.bar("C", "strut", center, row[1])
                if self.hanger_drop.si:
                    frame.bar("C", "strut", center, _point(x, 0, z - self.hanger_drop.si))
            else:
                frame.bar("C", "strut", row[0], row[1])
            for i, j in ((0, 2), (1, 3), (2, 3)):
                frame.bar("C", "strut", row[i], row[j])
            frame.cross("C", row[0], row[1], row[2], row[3])
        for a, b in pairwise(rows.values()):
            for p, q in zip(a, b, strict=True):
                frame.bar("C", "chord", p, q)
            for i, j in ((0, 2), (1, 3), (0, 1), (2, 3)):
                frame.cross("C", a[i], a[j], b[i], b[j])
        for i, side in enumerate((-1, 1)):
            x = side * self.shield_spacing.si / 2
            apex = _point(x, 0, self.peak.si)
            k = stations.index(x)
            for j in (k - 1, k, k + 1):
                for base in rows[stations[j]][2:]:
                    frame.bar(f"P{i}", "chord" if j == k else "brace", base, apex)
            if self.shield_drop.si:
                frame.bar(f"P{i}", "strut", apex, _point(x, 0, self.peak.si - self.shield_drop.si))
