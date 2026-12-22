"""Elastic support of a joint in the structure's axes."""

import math

from openline.records import Record
from openline.units import ForcePerLength, RotationalStiffness

__all__ = ["Springs"]


class Springs(Record):
    """Independent springs to ground. Omitted directions carry no spring force."""

    across: ForcePerLength | None = None
    along: ForcePerLength | None = None
    up: ForcePerLength | None = None
    rotation_across: RotationalStiffness | None = None
    rotation_along: RotationalStiffness | None = None
    rotation_up: RotationalStiffness | None = None

    @property
    def directions(self) -> tuple[ForcePerLength | RotationalStiffness | None, ...]:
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
        if not any(self.directions):
            raise ValueError("specify at least one spring")
        for i, k in enumerate(self.directions):
            if k is not None and (
                not isinstance(k, ForcePerLength if i < 3 else RotationalStiffness)
                or not 0 < k.si < math.inf
            ):
                raise ValueError("spring stiffness must be positive with compatible units")
