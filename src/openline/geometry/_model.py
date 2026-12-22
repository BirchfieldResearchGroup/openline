"""Shapes and analytic wires in one resolved coordinate system."""

import math
from typing import Any

from openline import mechanical
from openline.conductors import Conductor, WireSpec
from openline.hardware import Fitting
from openline.lines import Line
from openline.materials import Material
from openline.records import Record
from openline.structures import Structure
from openline.structures.geometry import Face, Point
from openline.structures.members import Member
from openline.structures.schedule import Owner, Solid
from openline.units import Force, Length


class Segment(Member):
    """A schematic axis or outline edge with no specified cross section."""


class Item(Record):
    """One shape in a drawing or installation, identified by its part mark and station."""

    mark: str
    """The physical part's mark, shared by its shapes, or a local key for diagram elements."""
    group: str
    """The part's drawing group."""
    name: str
    """What the shape represents."""
    shape: Solid | Segment | Point
    """Solid, schematic line or point location, in assembly coordinates."""
    axis: Segment | None = None
    """Structural working line, independent of a solid's cut faces when specified."""
    phase: str | None = None
    """Phase on a drawing, or a line's qualified phase label."""
    station: Length | None = None
    """Structure or accessory distance from the span origin. None on a continuous wire."""
    face: Face | None = None
    """Restrict to this view when one coordinate is unknown and stored as zero."""
    material: type[Material] | None = None
    """Specified material of the physical part, when known."""
    owner: Owner | None = None
    """Which part of the installation supplies this shape."""
    fitting: Fitting | None = None
    """Fitting definition retained through placement and selection."""


class SpanWire(Record):
    """One subconductor or shield wire in a level span at the resolved tension."""

    mark: str
    """Key of the corresponding swept wire in the assembly."""
    conductor: Conductor | WireSpec
    """The selected wire construction."""
    phase: str | None
    """The circuit and phase label, or None for a shield wire."""
    start: Point
    """Wire center at the first suspension or attachment."""
    span: Length
    """Horizontal span length."""
    tension: Force
    """Resolved horizontal tension per wire."""

    def __post_init__(self) -> None:
        if not (0 < self.span.si < math.inf and 0 < self.tension.si < math.inf):
            raise ValueError("wire span and tension must be positive and finite")

    @property
    def radius(self) -> Length:
        """Outside wire radius."""
        return self.conductor.diameter / 2

    @property
    def sag(self) -> Length:
        """Vertical drop of the wire center at midspan."""
        return self._drop(0.5)

    def _drop(self, fraction: float) -> Length:
        return mechanical.catenary(
            mechanical.weight(self.conductor), self.tension, self.span, at=fraction
        )

    def at(self, distance: Length) -> Point:
        """Wire center a horizontal distance from its start, on the exact catenary."""
        if not 0 <= distance.si <= self.span.si:
            raise ValueError("wire station must lie within the span")
        return Point(
            self.start.across,
            self.start.along + distance,
            self.start.height - self._drop(distance.si / self.span.si),
        )


class Assembly(Record):
    """A structure in its own coordinates or a complete level span above ground."""

    design: Structure[Any] | Line
    """The input structure or line."""
    items: tuple[Item, ...]
    """Located shapes. The two structures on a line share marks and differ by station."""
    wires: tuple[SpanWire, ...] = ()
    """Analytic wires in circuit and bundle order, then shields. Empty for a structure."""
