"""Private readers for the catalog's steel schedules and component geometry.

The tower declarations own the layout, materials and part assignments. This
module only decodes the larger drawing tables kept alongside those declarations.
"""

import json
from dataclasses import dataclass
from importlib.resources import files
from typing import Any

from openline.hardware import Armour, Clamp, Fitting, Ring
from openline.materials import Aluminum, Concrete, Copper, Glass, Steel
from openline.structures.connections import BoltGroup, Connection, Incidence, Inventory
from openline.structures.geometry import Point
from openline.structures.schedule import (
    Bolt,
    Component,
    Cylinder,
    EqualAngle,
    Owner,
    Piece,
    Prism,
    Schedule,
    Solid,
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


def _solid(row: list[Any]) -> Solid:
    kind, a, b, *sizes = row
    match kind:
        case "prism":
            return _prism(a, b)
        case "bolt":
            return Bolt(point(a), point(b), diameter=m(sizes[0]))
        case "cyl":
            return Cylinder(point(a), point(b), radius=m(sizes[0]))
        case "tube":
            closed, finish = sizes
            return Tube(tuple(map(point, a)), tuple(map(m, b)), closed, finish)
        case _:
            raise ValueError(f"unknown component geometry {kind!r}")


def _fittings(rows: list[list[Any]]) -> dict[str, Fitting]:
    result: dict[str, Fitting] = {}
    for row in rows:
        fitting: Fitting
        match row:
            case ["clamp", diameter, marks]:
                fitting = Clamp(diameter=m(diameter))
            case ["armour", wire, rod, marks]:
                fitting = Armour(diameter=m(wire), rod_diameter=m(rod))
            case ["ring", purpose, diameter, marks]:
                fitting = Ring(purpose=purpose, tube_diameter=m(diameter))
            case _:
                raise ValueError("invalid fitting record")
        for mark in marks:
            if mark in result:
                raise ValueError(f"duplicate fitting for {mark}")
            result[mark] = fitting
    return result


@dataclass(frozen=True, slots=True)
class InventoryFile:
    """Defer loading the complete drawing until a tower's details are requested."""

    name: str

    def __call__(self) -> Inventory:
        data = json.loads((_DATA / self.name / "details.json").read_text(encoding="utf8"))
        fittings = _fittings(data["fittings"])
        if unknown := fittings.keys() - {row[0] for row in data["components"]}:
            raise ValueError(f"unknown fitting marks {sorted(unknown)}")
        materials = {c.__name__: c for c in (Aluminum, Concrete, Copper, Glass, Steel)}
        return Inventory(
            components=tuple(
                Component(
                    mark=mark,
                    name=name,
                    group=group,
                    owner=Owner[owner],
                    support=support,
                    phase=phase,
                    material=materials[material] if material else None,
                    fitting=fittings.get(mark),
                    shapes=tuple(map(_solid, shapes)),
                )
                for mark, group, name, owner, support, phase, material, shapes in data["components"]
            ),
            connections=tuple(
                Connection(
                    mark=mark,
                    name=name,
                    point=point(at),
                    members=tuple(Incidence(member, end) for member, end in members),
                    parts=tuple(parts),
                    bolt_groups=tuple(
                        BoltGroup(bolts=tuple(marks), members=tuple(pieces), parts=tuple(items))
                        for marks, pieces, items in assignments
                    ),
                )
                for mark, name, at, members, parts, assignments in data["connections"]
            ),
        )

    def __str__(self) -> str:
        return "Component and connection drawing"
