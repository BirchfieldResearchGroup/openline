"""Individual framing members and the geometry of their fittings.

A piece carries both working points and cut faces. Working points can lie apart
even at one connection, so joints are recorded separately.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from typing import Any, ClassVar

import numpy as np

from openline.materials import Material
from openline.records import Missing, Record
from openline.structures.geometry import Point
from openline.structures.members import Member, Role, Truss
from openline.structures.sections import (
    Circle,
    EqualAngle,
    Pipe,
    Polygon,
    Rectangle,
    UnequalAngle,
)
from openline.structures.spatial import Array, basis, unit, xyz
from openline.units import Angle, Density, Length, Mass, kg, m

from .solids import Meridian, Prism, Revolution

_ZERO = Angle(0)

type _Section = EqualAngle | UnequalAngle | Polygon | Rectangle | Circle


__all__ = ["Piece", "Schedule", "SectionFrame"]


@dataclass(frozen=True, slots=True, eq=False)
class SectionFrame:
    """Installed right-handed section axes and centroid offset in metres."""

    axes: Array
    offset: Array

    def __post_init__(self) -> None:
        self.axes.setflags(write=False)
        self.offset.setflags(write=False)

    @property
    def axis(self) -> Array:
        """Unit direction from the working start to the working end."""
        direction: Array = self.axes[0]
        return direction


def _round(section: Circle, length: Length, tip: Length | None = None) -> "Meridian":
    radius = section.diameter / 2
    bore = radius - section.thickness if isinstance(section, Pipe) else m(0)
    return (
        (bore, m(0)),
        (radius, m(0)),
        (tip if tip is not None else radius, length),
        (bore, length),
    )


class Piece(Member):
    """A marked member with two working points. Round shafts may taper."""

    mark: str
    """Piece identifier on the drawing."""
    role: Role
    """The drawing's designation of its function."""
    section: _Section
    """The section before drilling."""
    solid: "Prism | Revolution"
    """Cut faces in their installed position, including rotation and eccentricity."""

    @classmethod
    def straight(
        cls,
        start: Point,
        end: Point,
        *,
        mark: str,
        role: Role,
        section: _Section,
        rotation: Angle = _ZERO,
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
        )

    @classmethod
    def tapered(
        cls, start: Point, end: Point, *, mark: str, role: Role, bottom: Length, top: Length
    ) -> "Piece":
        """Round shaft with a linear taper from the first radius to the second."""
        section = Circle(bottom * 2)
        shape = Revolution(start, end, profile=_round(section, m(start.distance(end)), top))
        return cls(start, end, mark=mark, role=role, section=section, solid=shape)

    def __post_init__(self) -> None:
        super().__post_init__()
        if not isinstance(self.role, Role):
            raise ValueError("unknown member role")
        if not self.mark.strip():
            raise ValueError("a member needs a mark")
        if isinstance(self.section, Circle):
            if not (
                isinstance(self.solid, Revolution)
                and self.solid.profile
                == _round(
                    self.section,
                    self.cut,
                    None if isinstance(self.section, Pipe) else self.solid.profile[2][0],
                )
                and self.start == self.solid.start
                and self.end == self.solid.end
            ):
                raise ValueError("a round member needs its matching turned profile")
        elif not isinstance(self.solid, Prism) or len(self.solid.first) != len(
            self.section.corners
        ):
            raise ValueError("a marked member needs its section profile")

    @cached_property
    def frame(self) -> SectionFrame:
        """Fit the specified section to the cut. Drawings may use either winding."""
        x = unit(xyz(self.end) - xyz(self.start))
        if isinstance(self.section, Circle):
            return SectionFrame(basis(x)[:, [2, 0, 1]].T, np.zeros(3))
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
                return SectionFrame(axes, shift)
        raise Missing(f"{self.mark} needs a matching installed section")

    def centroid(self, station: Length) -> Point:
        """Center of the section at a distance along the working line."""
        if not isinstance(station, Length) or not 0 <= station.si <= self.working_length.si:
            raise ValueError(f"station outside {self.mark}")
        x, y, z = xyz(self.start) + self.frame.offset + station.si * self.frame.axis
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
        area = self.section.area.si
        if isinstance(self.solid, Revolution) and not isinstance(self.section, Pipe):
            a, b = (r.si for r, _ in self.solid.profile[1:3])
            area = math.pi * (a * a + a * b + b * b) / 3
        return kg(self.cut.si * area * density.si)


class Schedule(Record):
    """A structure's marked members, each located in three dimensions."""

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
    ) -> "Schedule":
        """Cut square-ended stock along the working axes of a spatial truss.

        Number the bars in drawing order starting at 001. Specify a grade and
        section for each role. Keep the end connections in the inventory.
        """
        if not prefix.strip() or not issubclass(material, truss.material):
            raise ValueError("give a mark prefix and a grade of the truss material")
        if truss.face is not None or any(b.face is not None for b in truss.bars):
            raise Missing("locate all bars in three dimensions before scheduling")
        pieces = []
        for i, bar in enumerate(truss.bars, 1):
            if bar.role not in sections:
                raise Missing(f"specify the section for {bar.role.name}")
            pieces.append(
                Piece.straight(
                    bar.start,
                    bar.end,
                    mark=f"{prefix}{i:03}",
                    role=bar.role,
                    section=sections[bar.role],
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
