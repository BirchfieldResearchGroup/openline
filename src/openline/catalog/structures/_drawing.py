"""Private readers for the catalog's steel schedules and component geometry.

The tower declarations own the layout, materials and part assignments. This
module only decodes the larger drawing tables kept alongside those declarations.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property
from importlib.resources import files
from typing import Any, overload

from openline.materials import Steel
from openline.structures.geometry import Point
from openline.structures.schedule import (
    Bolt,
    Component,
    Cylinder,
    EqualAngle,
    Piece,
    Prism,
    Schedule,
    Tube,
)
from openline.units import Density, m

_DATA = files("openline.catalog.structures") / "_data"


def resources(name: str) -> tuple[str, ...]:
    """Dependencies for pages that present a drawing."""
    return (__file__, str(_DATA / name / "steel.json"), str(_DATA / name / "details.json"))


def point(xyz: list[float]) -> Point:
    x, y, z = xyz
    return Point(m(x), m(y), m(z))


def _prism(first: list[list[float]], last: list[list[float]]) -> Prism:
    return Prism(tuple(map(point, first)), tuple(map(point, last)))


def steel(name: str, *, density: Density) -> tuple[dict[str, Any], dict[str, Schedule]]:
    """Drawing dimensions and steel grouped by the marks on the drawing."""
    drawing = json.loads((_DATA / name / "steel.json").read_text(encoding="utf8"))
    groups = {}
    for group, rows in drawing.pop("groups").items():
        groups[group] = Schedule(
            group=group,
            material=Steel,
            density=density,
            pieces=tuple(
                Piece(
                    point(start),
                    point(end),
                    mark=mark,
                    role=role,
                    section=EqualAngle(m(leg), m(thickness)),
                    solid=_prism(first, last),
                )
                for mark, role, (leg, thickness), start, end, first, last in rows
            ),
        )
    return drawing, groups


@dataclass(frozen=True)
class Details(Sequence[Component]):
    """Load components on first access. Looking up a tower only needs its framing."""

    name: str

    @cached_property
    def _items(self) -> tuple[Component, ...]:
        data = json.loads((_DATA / self.name / "details.json").read_text(encoding="utf8"))
        items = []
        for group, name, phase, kind, a, b, *sizes in data:
            shape: Prism | Bolt | Cylinder | Tube
            match kind:
                case "prism":
                    shape = _prism(a, b)
                case "bolt":
                    shape = Bolt(point(a), point(b), diameter=m(sizes[0]))
                case "cyl":
                    shape = Cylinder(point(a), point(b), radius=m(sizes[0]))
                case "tube":
                    closed, finish = sizes
                    shape = Tube(tuple(map(point, a)), tuple(map(m, b)), closed, finish)
                case _:
                    raise ValueError(f"unknown component geometry {kind!r}")
            items.append(Component(group, name, shape, phase=phase))
        return tuple(items)

    def __len__(self) -> int:
        return len(self._items)

    @overload
    def __getitem__(self, index: int) -> Component: ...
    @overload
    def __getitem__(self, index: slice) -> tuple[Component, ...]: ...
    def __getitem__(self, index: int | slice) -> Component | tuple[Component, ...]:
        return self._items[index]

    def __str__(self) -> str:
        return "Component geometry"
