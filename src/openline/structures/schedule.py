"""Individual pieces of structural steel and the geometry of their fittings.

A piece carries both working points and cut faces. Working points can lie apart
even at one connection, so a schedule implies no analysis joints.
"""

import math
from collections.abc import Mapping
from enum import Enum, auto
from functools import cached_property, lru_cache
from itertools import pairwise
from typing import Any, ClassVar, Literal

import numpy as np

from openline import hardware
from openline.materials import Material
from openline.records import Missing, Record
from openline.structures._spatial import Array, basis, unit, xyz
from openline.structures.geometry import Point
from openline.structures.members import Behavior, Member, Role, Truss
from openline.structures.sections import (
    Circle,
    EqualAngle,
    Inertia,
    Pipe,
    Polygon,
    Rectangle,
    UnequalAngle,
)
from openline.units import Angle, Area, Density, Force, ForcePerLength, Length, Mass, kg, m

_ZERO = Angle(0)

type _Section = EqualAngle | UnequalAngle | Polygon | Rectangle | Circle
type _Role = Literal["chord", "brace", "strut"]

__all__ = [
    "AtJoint",
    "AxialCapacity",
    "Between",
    "Bolt",
    "Component",
    "Cylinder",
    "Meridian",
    "OnMember",
    "OnSpan",
    "OnSupport",
    "Owner",
    "Piece",
    "Prism",
    "Revolution",
    "Schedule",
    "Solid",
    "Stay",
    "Terminal",
    "Tube",
]


class Prism(Record, kw_only=False):
    """A polygon extruded from one end face to the other, in structure coordinates."""

    first: tuple[Point, ...]
    """The first face in perimeter order, with each corner once."""
    last: tuple[Point, ...]
    """The corresponding corners of the other face, in the same order."""

    def __post_init__(self) -> None:
        if (
            len(self.first) < 3
            or len(self.first) != len(self.last)
            or len(set(self.first)) != len(self.first)
        ):
            raise ValueError("a prism needs two matching profiles with distinct corners")
        if self.first[0] == self.last[0]:
            raise ValueError("a prism needs a nonzero extrusion")

        def shift(a: Point, b: Point) -> tuple[float, float, float]:
            return b.across.si - a.across.si, b.along.si - a.along.si, b.height.si - a.height.si

        axis = shift(self.first[0], self.last[0])
        if any(
            math.dist(axis, shift(a, b)) > 1e-9 for a, b in zip(self.first, self.last, strict=True)
        ):
            raise ValueError("all corners of a prism must have the same extrusion")


class AxialCapacity(Record):
    """Specified axial force limits for a member or its attachment."""

    tension: Force | None = None
    """Tensile limit, if given."""
    compression: Force | None = None
    """Compressive limit as a magnitude, if given."""

    def __post_init__(self) -> None:
        limits = [v for v in (self.tension, self.compression) if v is not None]
        if not limits or any(not isinstance(v, Force) or not 0 <= v.si < math.inf for v in limits):
            raise ValueError("give at least one finite, nonnegative axial force limit")


def _round(section: Circle, length: Length) -> "Meridian":
    radius = section.diameter / 2
    bore = radius - section.thickness if isinstance(section, Pipe) else m(0)
    return ((bore, m(0)), (radius, m(0)), (radius, length), (bore, length))


class Piece(Member):
    """A marked prismatic member with two working points."""

    mark: str
    """Piece identifier on the drawing."""
    role: _Role
    """The drawing's designation of its function."""
    section: _Section
    """The section before drilling."""
    solid: "Prism | Revolution"
    """Cut faces in their installed position, including rotation and eccentricity."""
    capacity: AxialCapacity | None = None
    """Member limits for the specified section and installation, where established."""
    behavior: Behavior | None = None
    """Structural behavior, where established."""

    @classmethod
    def straight(
        cls,
        start: Point,
        end: Point,
        *,
        mark: str,
        role: _Role,
        section: _Section,
        behavior: Behavior | None = None,
        rotation: Angle = _ZERO,
        capacity: AxialCapacity | None = None,
    ) -> "Piece":
        """Cut square to the centroidal line. Rotate the section about start to end.

        Local y is the least parallel coordinate axis crossed with the member
        direction. Local z completes the right-handed frame.
        """
        if not isinstance(rotation, Angle) or not math.isfinite(rotation.si):
            raise ValueError("invalid section rotation")
        if isinstance(section, Circle):
            shape = Revolution(start, end, profile=_round(section, m(start.distance(end))))
            return cls(
                start,
                end,
                mark=mark,
                role=role,
                section=section,
                solid=shape,
                behavior=behavior,
                capacity=capacity,
            )
        a, b = xyz(start), xyz(end)
        frame = basis(unit(b - a))
        c, s = math.cos(rotation.si), math.sin(rotation.si)
        cy, cz = section.centroid
        offsets = np.array([[(y - cy).si, (z - cz).si] for y, z in section.corners])
        profile = offsets @ np.array([[c, s], [-s, c]]) @ frame[:, :2].T
        faces = tuple(tuple(Point(m(x), m(y), m(z)) for x, y, z in p + profile) for p in (a, b))
        return cls(
            start,
            end,
            mark=mark,
            role=role,
            section=section,
            solid=Prism(*faces),
            behavior=behavior,
            capacity=capacity,
        )

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.role not in ("chord", "brace", "strut"):
            raise ValueError("unknown member role")
        if not self.mark.strip():
            raise ValueError("a member needs a mark")
        if isinstance(self.section, Circle):
            if not (
                isinstance(self.solid, Revolution)
                and self.solid.profile == _round(self.section, self.cut)
                and self.start == self.solid.start
                and self.end == self.solid.end
            ):
                raise ValueError("a round member needs its matching turned profile")
        elif not isinstance(self.solid, Prism) or len(self.solid.first) != len(
            self.section.corners
        ):
            raise ValueError("a marked member needs its section profile")
        if self.behavior is not None and not isinstance(self.behavior, Behavior):
            raise ValueError("unknown member behavior")

    @cached_property
    def _placement(self) -> tuple[Array, Array, bool]:
        """Fit the specified section to the cut. Drawings may use either winding."""
        x = unit(xyz(self.end) - xyz(self.start))
        if isinstance(self.section, Circle):
            return basis(x)[:, [2, 0, 1]].T, np.zeros(3), False
        assert isinstance(self.solid, Prism)
        cy, cz = self.section.centroid
        profile = np.array([[(a - cy).si, (b - cz).si] for a, b in self.section.corners])
        offsets = np.array([xyz(p) - xyz(self.start) for p in self.solid.first])
        offsets -= np.outer(offsets @ x, x)
        # Oblique end cuts only shift corners along the extrusion axis.
        cut = unit(xyz(self.solid.last[0]) - xyz(self.solid.first[0]))
        if not np.allclose(cut, x, atol=1e-8, rtol=1e-8):
            raise Missing(f"{self.mark} needs a cut parallel to its working line")
        edge = unit(offsets[1] - offsets[0])
        a, b = profile[1] - profile[0]
        for sign in (1, -1):
            y = unit(a * edge - sign * b * np.cross(x, edge))
            axes = np.array([x, y, np.cross(x, y)])
            fitted = profile @ (axes[1:] * np.array([[1], [sign]]))
            shift = offsets[0] - fitted[0]
            if np.allclose(fitted + shift, offsets, rtol=1e-8, atol=1e-8):
                return axes, shift, sign < 0
        raise Missing(f"{self.mark} needs a matching installed section")

    @property
    def inertia(self) -> Inertia:
        """Centroidal moments expressed in the installed right-handed axes."""
        i = self.section.inertia
        return Inertia(y=i.y, z=i.z, yz=-i.yz) if self._placement[2] else i

    def centroid(self, station: Length) -> Point:
        """Center of the section at a distance along the working line."""
        if not isinstance(station, Length) or not 0 <= station.si <= self.working_length.si:
            raise ValueError(f"station outside {self.mark}")
        axes, shift, _ = self._placement
        x, y, z = xyz(self.start) + shift + station.si * axes[0]
        return Point(m(x), m(y), m(z))

    @property
    def working_length(self) -> Length:
        """Distance between the drawing's working points."""
        return m(self.start.distance(self.end))

    @property
    def cut(self) -> Length:
        """Length of steel between corresponding corners of the cut faces."""
        if isinstance(self.solid, Revolution):
            return self.working_length
        return m(self.solid.first[0].distance(self.solid.last[0]))

    def mass(self, density: Density) -> Mass:
        """Gross mass of the cut member at the specified material density."""
        if not 0 < density.si < math.inf:
            raise ValueError("a piece needs a positive finite density")
        return kg(self.cut.si * self.section.area.si * density.si)


class Schedule(Record):
    """A tower part's marked members, each located in three dimensions."""

    face: ClassVar[None] = None
    group: str
    """Drawing group, which may cover several physical parts."""
    material: type[Material]
    """Material of the scheduled members."""
    density: Density
    """Density used to calculate mass from cut lengths and gross sections."""
    pieces: tuple[Piece, ...]
    """Individual members in drawing order."""

    @classmethod
    def from_truss(
        cls,
        truss: Truss[Any],
        *,
        group: str,
        prefix: str,
        sections: Mapping[Role, _Section],
        material: type[Material],
        behavior: Behavior,
    ) -> "Schedule":
        """Cut square-ended stock along the working axes of a spatial truss.

        Number the bars in drawing order starting at 001. Specify a grade and
        section for each role. Keep the end connections in the inventory.
        """
        if not prefix.strip() or not issubclass(material, truss.material):
            raise ValueError("give a mark prefix and a grade of the truss material")
        if truss.face is not None or any(b.face is not None for b in truss.bars):
            raise Missing("locate all bars in three dimensions before scheduling")
        roles: dict[Role, _Role] = {
            Role.CHORD: "chord",
            Role.DIAGONAL_BRACE: "brace",
            Role.TRANSVERSE_BRACE: "strut",
        }
        pieces = []
        for i, bar in enumerate(truss.bars, 1):
            if bar.role not in sections:
                raise Missing(f"specify the section for {bar.role.name}")
            pieces.append(
                Piece.straight(
                    bar.start,
                    bar.end,
                    mark=f"{prefix}{i:03}",
                    role=roles[bar.role],
                    section=sections[bar.role],
                    behavior=behavior,
                )
            )
        return cls(group=group, material=material, density=material.density, pieces=tuple(pieces))

    def __post_init__(self) -> None:
        if not self.group.strip() or not self.pieces:
            raise ValueError("a schedule needs a group and at least one piece")
        if len({p.mark for p in self.pieces}) != len(self.pieces):
            raise ValueError("a schedule needs distinct piece marks")
        if not isinstance(self.density, Density) or not 0 < self.density.si < math.inf:
            raise ValueError("a schedule needs a positive finite density")
        if any("density" in vars(base) for base in self.material.__mro__) and (
            self.material.density != self.density
        ):
            raise ValueError("schedule density disagrees with the material")

    @property
    def cut_length(self) -> Length:
        """Combined cut length of the members."""
        return m(math.fsum(p.cut.si for p in self.pieces))

    @property
    def mass(self) -> Mass:
        """Gross member mass, excluding plates, bolts and other hardware."""
        return kg(math.fsum(p.mass(self.density).si for p in self.pieces))

    def __str__(self) -> str:
        kind = (
            "angles"
            if all(isinstance(p.section, EqualAngle | UnequalAngle) for p in self.pieces)
            else "members"
        )
        return f"{self.group}, {len(self.pieces)} {kind}, {self.mass}"


class Cylinder(Member):
    """A round solid or bounding cylinder between its two face centers."""

    radius: Length
    """Outside radius."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if not 0 < self.radius.si < math.inf:
            raise ValueError("invalid radius")


type Meridian = tuple[tuple[Length, Length], ...]
"""Radius and axial station pairs from one pole of a solid to the other."""


@lru_cache(maxsize=128)
def _check_profile(profile: Meridian) -> None:
    if len(profile) < 3 or not all(
        isinstance(v, Length) and math.isfinite(v.si) for pair in profile for v in pair
    ):
        raise ValueError("a meridian needs at least three finite pairs of lengths")
    points = [(r.si, z.si) for r, z in profile]
    # Return along the axis or a straight cylindrical bore.
    inner = points[0][0]
    if (
        inner < 0
        or points[-1][0] != inner
        or points[0][1] >= points[-1][1]
        or any(r <= inner for r, _ in points[1:-1])
        or len(set(points)) != len(points)
    ):
        raise ValueError("a meridian needs distinct points between two ordered axial poles")

    type Pair = tuple[float, float]

    def turn(a: Pair, b: Pair, c: Pair) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    # No other edge meets the axis. Adjacent edges may continue straight
    # through a vertex, but cannot double back along the preceding edge.
    edges = list(pairwise(points))
    for i, (a, b) in enumerate(edges):
        for c, d in edges[i + 1 :]:
            if b == c:
                if turn(a, b, d) == 0 and sum((a[k] - b[k]) * (d[k] - b[k]) for k in (0, 1)) > 0:
                    raise ValueError("a meridian cannot double back")
                continue
            if any(
                max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k])
                for k in (0, 1)
            ):
                continue
            if turn(a, b, c) * turn(a, b, d) <= 0 and turn(c, d, a) * turn(c, d, b) <= 0:
                raise ValueError("a meridian cannot intersect itself")


class Revolution(Member):
    """A solid of revolution about the directed axis from start to end.

    Stations are distances along that axis from start. They may extend past
    either reference point. The meridian returns along the axis or bore.
    """

    profile: Meridian
    """Ordered (radius, station) pairs, starting and ending at the inside radius."""

    @property
    def section(self) -> Circle | Pipe | None:
        """Gross section of a uniform round bar or tube between the end faces."""
        if len(self.profile) != 4:
            return None
        (inner, a), (outer, b), (r, c), (_, d) = self.profile
        if a.si or b.si or outer != r or c != d or abs(d.si - self.start.distance(self.end)) > 1e-9:
            return None
        return Pipe(outer * 2, outer - inner) if inner.si else Circle(outer * 2)

    @property
    def boundary(self) -> Meridian:
        """Meridian including the inside wall where the solid has a bore."""
        return (*self.profile, self.profile[0]) if self.profile[0][0].si else self.profile

    def __post_init__(self) -> None:
        super().__post_init__()
        _check_profile(self.profile)


class Bolt(Member):
    """A bolt along its grip axis, from one bearing surface to the other."""

    diameter: Length
    """Nominal shank diameter."""
    pitch: Length | None = None
    """Installed thread pitch, when specified."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if not 0 < self.diameter.si < math.inf:
            raise ValueError("invalid bolt diameter")
        if self.pitch is not None and (
            not isinstance(self.pitch, Length) or not 0 < self.pitch.si < self.diameter.si
        ):
            raise ValueError("invalid thread pitch")

    @property
    def grip(self) -> Length:
        """Thickness clamped by the bolt."""
        return m(self.start.distance(self.end))


class Tube(Record, kw_only=False):
    """A round sweep with a radius at each station along its path."""

    path: tuple[Point, ...]
    """Centerline stations in order."""
    radii: tuple[Length, ...]
    """Outside radius at each station."""
    closed: bool
    """Whether the last station connects back to the first."""
    finish: str
    """Surface designation from the drawing."""

    def __post_init__(self) -> None:
        if len(self.path) < (3 if self.closed else 2) or len(self.path) != len(self.radii):
            raise ValueError("a tube needs one radius per station")
        if any(a == b for a, b in pairwise(self.path)) or (
            self.closed and self.path[0] == self.path[-1]
        ):
            raise ValueError("consecutive stations must be apart")
        if not all(0 < r.si < math.inf for r in self.radii):
            raise ValueError("invalid tube radius")


type Solid = Prism | Cylinder | Bolt | Tube | Revolution


class Owner(Enum):
    """What supplies a component in an installed line."""

    TOWER = auto()
    """Permanent framing, plates, bolts and fittings."""
    FOUNDATION = auto()
    """Footings and their grounding hardware."""
    STRING = auto()
    """The insulator string and its end fittings."""
    YOKE = auto()
    """The yoke assembly, including its clamps."""
    CONDUCTOR = auto()
    """A length of phase or shield wire shown in the drawing."""
    ARMOUR = auto()
    """Rods protecting a wire at a clamp."""
    SHIELD = auto()
    """The clamp at a shield support."""
    DAMPER = auto()
    """Vibration damper hardware."""
    SPACER = auto()
    """A spacer for a bundle of subconductors."""


class AtJoint(Record, kw_only=False):
    """Transfer a component's weight at a joint datum."""

    joint: str

    def __post_init__(self) -> None:
        if not isinstance(self.joint, str) or not self.joint.strip():
            raise ValueError("specify the supporting joint")


class OnMember(Record, kw_only=False):
    """Transfer weight to the member centroid at a station from its working start."""

    member: str
    station: Length

    def __post_init__(self) -> None:
        if not isinstance(self.member, str) or not self.member.strip():
            raise ValueError("specify the supporting member")
        if not isinstance(self.station, Length) or not 0 <= self.station.si < math.inf:
            raise ValueError("specify a nonnegative station on the member")


class Between(Record, kw_only=False):
    """An item spanning two attachment points, carrying half its load to each."""

    start: AtJoint | OnMember
    end: AtJoint | OnMember

    def __post_init__(self) -> None:
        if self.start == self.end or not all(
            isinstance(a, AtJoint | OnMember) for a in (self.start, self.end)
        ):
            raise ValueError("give two distinct attachment points")


class OnSupport(Record):
    """Load at the supported wire, or part way down one suspension leg.

    The fraction runs from the upper mount to the lower string pin. A string
    component transfers the remainder to its own upper mount.
    """

    leg: int | None = None
    fraction: float = 1.0
    wire: int | None = None
    """Zero-based wire in the installed bundle, for individual fittings."""

    def __post_init__(self) -> None:
        if (
            isinstance(self.fraction, bool)
            or not isinstance(self.fraction, int | float)
            or not 0 <= self.fraction <= 1
            or (self.leg is None and self.fraction != 1)
        ):
            raise ValueError("a partial load needs a leg and a fraction in [0,1]")
        if self.wire is not None and (
            type(self.wire) is not int or self.wire < 0 or self.leg is not None
        ):
            raise ValueError("use a zero-based wire number on the supported bundle")
        if self.leg is not None and (type(self.leg) is not int or self.leg < 0):
            raise ValueError("use a zero-based leg number")


class Terminal(Record):
    """Stay end detail. Path is the zero-based solid in the same component.

    A round bar runs from the seat towards the anchor. The bearing
    thickness is the combined effective thickness of the loaded lugs.
    """

    path: int
    pin: Length
    bearing: Length
    throat: Length
    """Effective throat of a continuous circular end weld."""

    def __post_init__(self) -> None:
        if type(self.path) is not int or self.path < 0:
            raise ValueError("specify the index of the terminal path")
        if any(
            not isinstance(d, Length) or not 0 < d.si < math.inf
            for d in (self.pin, self.bearing, self.throat)
        ):
            raise ValueError("specify positive pin, bearing and throat dimensions")


class Stay(Record, kw_only=False):
    """Pin-ended axial restraint between a frame joint and a suspended seat.

    The distance to the installed wire center sets its unloaded length.
    Both tension and compression act along the displaced axis. Each end
    carries half the weight and environmental load of the assembly.
    """

    joint: str
    stiffness: ForcePerLength
    core: Circle | None = None
    """Installed structural section, excluding insulation and fittings."""
    terminals: Length | None = None
    """Combined uninsulated length of the installed end fittings."""
    ends: tuple[Terminal, Terminal] | None = None
    """Lower and upper end details, in that order."""

    def __post_init__(self) -> None:
        if self.ends is not None and (
            len(self.ends) != 2
            or not all(isinstance(end, Terminal) for end in self.ends)
            or self.ends[0].path == self.ends[1].path
        ):
            raise ValueError("specify two distinct stay ends")
        if self.terminals is not None and (
            not isinstance(self.terminals, Length) or not 0 <= self.terminals.si < math.inf
        ):
            raise ValueError("specify a nonnegative combined terminal length")
        if self.core is not None and not isinstance(self.core, Circle):
            raise ValueError("use the round load-bearing section of the stay")
        if (
            not isinstance(self.joint, str)
            or not self.joint.strip()
            or not isinstance(self.stiffness, ForcePerLength)
            or not 0 < self.stiffness.si < math.inf
        ):
            raise ValueError("a stay needs an anchor and positive finite axial stiffness")


class OnSpan(Record):
    """The shown wire length is already included in the span's catenary."""


type AttachmentPoint = OnMember | AtJoint | Between | OnSupport | OnSpan | Stay


class Component(Record):
    """A part with one mark and one or more solids."""

    mark: str
    """Unique identifier within the drawing."""
    group: str
    """Drawing group."""
    name: str
    """Description, repeated for like items."""
    shapes: tuple[Solid, ...]
    """Solids in structure coordinates, in drawing order."""
    owner: Owner = Owner.TOWER
    """The part of the installation this belongs to."""
    support: int | None = None
    """Zero-based index into the structure's supports for installed hardware and wires."""
    phase: str | None = None
    """Phase label on the drawing, where given. This says nothing about voltage."""
    material: type[Material] | None = None
    """Material where specified, including its grade where known."""
    area: Area | None = None
    """Projected area allowance. Zero means explicitly included elsewhere."""
    mass: Mass | None = None
    """Specified mass of the whole marked item, including all its solids."""
    attachment: AttachmentPoint | None = None
    """Where the structure carries this item's weight and environmental loads."""
    fitting: "hardware.Fitting | None" = None
    """Engineering definition for a fitting of known purpose and size."""

    def __post_init__(self) -> None:
        if not all(v.strip() for v in (self.mark, self.name, self.group)) or not self.shapes:
            raise ValueError("a component requires a mark, name, group and geometry")
        if not isinstance(self.shapes, tuple) or not all(
            isinstance(shape, Solid.__value__) for shape in self.shapes
        ):
            raise ValueError("invalid solid in component geometry")
        if not isinstance(self.owner, Owner):
            raise ValueError("unknown component owner")
        if self.area is not None and (
            not isinstance(self.area, Area) or not 0 <= self.area.si < math.inf
        ):
            raise ValueError("projected area must be finite and nonnegative")
        if self.mass is not None and (
            not isinstance(self.mass, Mass) or not 0 < self.mass.si < math.inf
        ):
            raise ValueError("component mass must be positive and finite")
        if self.attachment is not None and not isinstance(
            self.attachment, AttachmentPoint.__value__
        ):
            raise ValueError("specify a component attachment")
        if isinstance(self.attachment, OnSpan) and self.owner is not Owner.CONDUCTOR:
            raise ValueError("only conductor geometry can be included in span weight")
        if isinstance(self.attachment, OnSupport | Stay) and self.support is None:
            raise ValueError("an assembly load needs a wire support")
        if isinstance(self.attachment, Stay) and self.owner is not Owner.STRING:
            raise ValueError("a stay belongs to the suspension assembly")
        if isinstance(self.attachment, Stay) and self.attachment.ends is not None:
            for end in self.attachment.ends:
                if end.path >= len(self.shapes):
                    raise ValueError("missing stay terminal path")
                route = self.shapes[end.path]
                if not isinstance(route, Tube) or route.closed:
                    raise ValueError("use an open terminal path")
        if self.fitting is not None and not isinstance(
            self.fitting, hardware.WireFitting | hardware.Ring
        ):
            raise ValueError("invalid fitting definition")
        if self.support is not None and (type(self.support) is not int or self.support < 0):
            raise ValueError("a support index must be a nonnegative integer")
        if self.owner not in (Owner.TOWER, Owner.FOUNDATION) and self.support is None:
            raise ValueError("installed hardware needs a support")
        if self.phase is not None and (not self.phase.strip() or self.support is None):
            raise ValueError("a phase label needs a support")

    @property
    def anchors(self) -> tuple[AtJoint | OnMember, ...]:
        """Explicit locations on the frame in attachment order, before joint inference."""
        if isinstance(self.attachment, Between):
            return self.attachment.start, self.attachment.end
        if isinstance(self.attachment, AtJoint | OnMember):
            return (self.attachment,)
        return ()
