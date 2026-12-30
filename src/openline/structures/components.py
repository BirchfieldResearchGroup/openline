"""Marked components and their ownership in an installation."""

import math
from enum import Enum, auto

from openline import hardware
from openline.materials import Material
from openline.records import Record
from openline.units import Mass

from .attachments import AtJoint, AttachmentPoint, Between, OnMember, Stay
from .solids import Solid, Tube

__all__ = ["Component", "Owner"]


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
    wire: int | None = None
    """Zero-based wire in the installed bundle for an individual fitting."""
    mass: Mass | None = None
    """Specified mass of the whole marked item, including all its solids."""
    attachment: AttachmentPoint | None = None
    """Where this item attaches to the frame."""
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
        if self.wire is not None and (
            self.support is None or type(self.wire) is not int or self.wire < 0
        ):
            raise ValueError("specify a supported wire by its zero-based index")
        if self.mass is not None and (
            not isinstance(self.mass, Mass) or not 0 < self.mass.si < math.inf
        ):
            raise ValueError("component mass must be positive and finite")
        if self.attachment is not None and not isinstance(
            self.attachment, AttachmentPoint.__value__
        ):
            raise ValueError("specify a component attachment")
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
