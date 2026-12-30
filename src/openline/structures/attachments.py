"""Physical attachments for structural and suspended components."""

import math

from openline.records import Record
from openline.structures.sections import Circle
from openline.units import Length

__all__ = [
    "AtJoint",
    "AttachmentPoint",
    "Between",
    "OnMember",
    "Stay",
    "Terminal",
]


class AtJoint(Record, kw_only=False):
    """A component located at a joint datum."""

    joint: str

    def __post_init__(self) -> None:
        if not isinstance(self.joint, str) or not self.joint.strip():
            raise ValueError("specify the supporting joint")


class OnMember(Record, kw_only=False):
    """A station measured from the start of a member."""

    member: str
    station: Length

    def __post_init__(self) -> None:
        if not isinstance(self.member, str) or not self.member.strip():
            raise ValueError("specify the supporting member")
        if not isinstance(self.station, Length) or not 0 <= self.station.si < math.inf:
            raise ValueError("specify a nonnegative station on the member")


class Between(Record, kw_only=False):
    """An item spanning two attachment points."""

    start: AtJoint | OnMember
    end: AtJoint | OnMember

    def __post_init__(self) -> None:
        if self.start == self.end or not all(
            isinstance(a, AtJoint | OnMember) for a in (self.start, self.end)
        ):
            raise ValueError("give two distinct attachment points")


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
    """Link between a frame joint and a suspended seat."""

    joint: str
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
        if not isinstance(self.joint, str) or not self.joint.strip():
            raise ValueError("a stay needs an anchor")


type AttachmentPoint = OnMember | AtJoint | Between | Stay
