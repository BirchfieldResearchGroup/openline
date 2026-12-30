"""Shapes and analytic wires in one resolved coordinate system."""

from typing import Any

from openline import mechanical
from openline.conductors import Conductor
from openline.hardware import Fitting
from openline.lines import Line, Strung
from openline.materials import Material
from openline.records import Record
from openline.structures import Structure
from openline.structures.components import Owner
from openline.structures.geometry import Face, Point
from openline.structures.members import Member
from openline.structures.solids import Solid
from openline.units import Force, Length, Temperature


class Segment(Member):
    """A schematic axis or outline edge with no specified cross section."""


class Item(Record):
    """A part of a structure or span, where it stands."""

    mark: str
    """The mark shared by all shapes of the part."""
    group: str
    """The part's drawing group."""
    name: str
    """What the shape represents."""
    shape: Solid | Segment | Point
    """Its solid, centerline or location."""
    axis: Segment | None = None
    """The member's working line, which can extend past its cut ends."""
    anchor: Point | None = None
    """The common installation point of a fitting's solids."""
    phase: str | None = None
    """Phase on a drawing, or a line's qualified phase label."""
    station: Length | None = None
    """Distance from the first structure, where the part has a station."""
    face: Face | None = None
    """The one elevation in which the part is known, if only one."""
    material: type[Material] | None = None
    """Specified material of the physical part, when known."""
    owner: Owner | None = None
    """Which part of the installation supplies this shape."""
    wire: int | None = None
    """Zero-based bundle wire at this fitting."""
    fitting: Fitting | None = None
    """The fitting shown, where identified."""


class SpanWire(Record):
    """A wire hanging between two structures."""

    mark: str
    """Its mark in the drawing."""
    conductor: Conductor
    """What it is strung with."""
    phase: str | None
    """The circuit and phase label, or None for a shield wire."""
    start: Point
    """Wire center at the first suspension or attachment."""
    span: Length
    """Horizontal span length."""
    strung: Strung
    """How the wire was strung."""
    temperature: Temperature
    """Its temperature in this span."""

    @property
    def tension(self) -> Force:
        """Horizontal tension at this temperature."""
        return mechanical.tension(self.conductor, self.strung, self.span, self.temperature)

    @property
    def radius(self) -> Length:
        """Outside wire radius."""
        return self.conductor.diameter / 2

    @property
    def sag(self) -> Length:
        """Vertical drop of the wire center at midspan."""
        return mechanical.sag(self.conductor, self.strung, self.span, self.temperature)

    def at(self, distance: Length) -> Point:
        """Wire center a horizontal distance along the span."""
        if not 0 <= distance.si <= self.span.si:
            raise ValueError("wire station must lie within the span")
        drop = mechanical.sag(
            self.conductor, self.strung, self.span, self.temperature, at=distance.si / self.span.si
        )
        return Point(
            self.start.across,
            self.start.along + distance,
            self.start.height - drop,
        )


class Assembly(Record):
    """A structure in its own coordinates or a complete level span above ground."""

    design: Structure[Any] | Line
    """The input structure or line."""
    structure: Structure[Any]
    """Local framing and equipment for this installation."""
    items: tuple[Item, ...]
    """Located shapes. The two structures on a line share marks and differ by station."""
    wires: tuple[SpanWire, ...] = ()
    """The phase conductors in circuit and bundle order, then the shield wires."""
