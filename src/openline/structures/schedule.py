"""Individual pieces of structural steel and the geometry of their fittings.

A piece carries both working points and cut faces. Working points can lie apart
even at one connection, so a schedule implies no analysis joints.
"""

import math
from enum import Enum, auto
from functools import lru_cache
from itertools import pairwise
from typing import ClassVar, Literal

from openline import hardware
from openline.materials import Material, Steel
from openline.records import Record
from openline.structures.geometry import Point
from openline.structures.members import Member
from openline.units import Area, Density, Force, Length, Mass, kg, m, m2

__all__ = [
    "AxialCapacity",
    "Bolt",
    "Component",
    "Cylinder",
    "EqualAngle",
    "Meridian",
    "Owner",
    "Piece",
    "Prism",
    "Revolution",
    "Schedule",
    "Solid",
    "Tube",
]


class EqualAngle(Record, kw_only=False):
    """An equal-leg angle with square corners, using the unrounded section dimensions."""

    leg: Length
    """Outside width of either leg."""
    thickness: Length
    """Uniform thickness of both legs."""

    def __post_init__(self) -> None:
        if not 0 < self.thickness.si < self.leg.si < math.inf:
            raise ValueError("angle thickness must be positive and smaller than its leg")

    @property
    def area(self) -> Area:
        """Gross cross-sectional area, counting the heel once."""
        return m2((2 * self.leg.si - self.thickness.si) * self.thickness.si)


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


class Piece(Member):
    """A marked angle. Its inherited start and end are the two working points."""

    mark: str
    """Piece identifier on the drawing."""
    role: Literal["chord", "brace", "strut"]
    """The drawing's designation of its function."""
    section: EqualAngle
    """The section before drilling."""
    solid: Prism
    """Cut faces in their installed position, including rotation and eccentricity."""
    capacity: AxialCapacity | None = None
    """Member limits for the specified section and installation, where established."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.role not in ("chord", "brace", "strut"):
            raise ValueError("unknown angle role")
        if not self.mark.strip() or len(self.solid.first) != 6:
            raise ValueError("a marked angle needs its six corner profile")

    @property
    def working_length(self) -> Length:
        """Distance between the drawing's working points."""
        return m(self.start.distance(self.end))

    @property
    def cut(self) -> Length:
        """Length of steel between corresponding corners of the cut faces."""
        return m(self.solid.first[0].distance(self.solid.last[0]))

    def mass(self, density: Density) -> Mass:
        """Gross mass of the cut angle at the specified material density."""
        if not 0 < density.si < math.inf:
            raise ValueError("a piece needs a positive finite density")
        return kg(self.cut.si * self.section.area.si * density.si)


class Schedule(Record):
    """A tower part's marked steel angles, each located in three dimensions."""

    face: ClassVar[None] = None
    group: str
    """Drawing group, which may cover several physical parts."""
    material: type[Steel]
    """The steel specified for the angles."""
    density: Density
    """Density used to calculate mass from cut lengths and gross sections."""
    pieces: tuple[Piece, ...]
    """Individual angles in drawing order."""

    def __post_init__(self) -> None:
        if not self.group.strip() or not self.pieces:
            raise ValueError("a schedule needs a group and at least one piece")
        if len({p.mark for p in self.pieces}) != len(self.pieces):
            raise ValueError("a schedule needs distinct piece marks")
        if not 0 < self.density.si < math.inf:
            raise ValueError("a schedule needs a positive finite density")

    @property
    def cut_length(self) -> Length:
        """Combined cut length of all angles."""
        return m(math.fsum(p.cut.si for p in self.pieces))

    @property
    def mass(self) -> Mass:
        """Gross angle mass, excluding plates, bolts and other hardware."""
        return kg(math.fsum(p.mass(self.density).si for p in self.pieces))

    def __str__(self) -> str:
        return f"{self.group}, {len(self.pieces)} angles, {self.mass}"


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
    # With a simple boundary entirely to the right of the axis, the order
    # of its two poles determines the winding.
    if (
        points[0][0] != 0
        or points[-1][0] != 0
        or points[0][1] >= points[-1][1]
        or any(r <= 0 for r, _ in points[1:-1])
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
    either reference point. The meridian returns along the axis implicitly.
    """

    profile: Meridian
    """Ordered (radius, station) pairs, with only the first and last on the axis."""

    def __post_init__(self) -> None:
        super().__post_init__()
        _check_profile(self.profile)


class Bolt(Member):
    """A bolt along its grip axis, from one bearing surface to the other."""

    diameter: Length
    """Nominal shank diameter."""

    def __post_init__(self) -> None:
        super().__post_init__()
        if not 0 < self.diameter.si < math.inf:
            raise ValueError("invalid bolt diameter")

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
    mass: Mass | None = None
    """Published mass of the whole marked item, including all its solids."""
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
        if self.mass is not None and (
            not isinstance(self.mass, Mass) or not 0 < self.mass.si < math.inf
        ):
            raise ValueError("component mass must be positive and finite")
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
