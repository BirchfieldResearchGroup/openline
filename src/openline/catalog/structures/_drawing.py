"""Private readers for the catalog's steel schedules and component geometry.

The tower declarations own the layout, materials and part assignments. This
module only decodes the larger drawing tables kept alongside those declarations.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from importlib.resources import files
from typing import Any

import numpy as np
from numpy.typing import NDArray

from openline.catalog.hardware import damper, disc_string
from openline.hardware import Armour, Clamp, Fitting, Ring
from openline.materials import Aluminum, Concrete, Copper, Steel
from openline.structures.connections import BoltGroup, Connection, Incidence, Inventory
from openline.structures.geometry import Point
from openline.structures.schedule import (
    Bolt,
    Component,
    Cylinder,
    OnMember,
    Owner,
    Piece,
    Prism,
    Schedule,
    Solid,
    Tube,
)
from openline.structures.sections import EqualAngle
from openline.units import Density, m

_DATA = files("openline.catalog.structures") / "_data"


def resources(name: str) -> tuple[str, ...]:
    """Dependencies for pages that present a drawing."""
    return (
        __file__,
        str(_DATA / name / "steel.json"),
        str(_DATA / name / "details.json"),
        disc_string.group.source,
        damper.group.source,
    )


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


def _solids(rows: list[list[Any]]) -> Iterator[Solid]:
    for kind, a, b, *sizes in rows:
        match kind:
            case "prism":
                yield _prism(a, b)
            case "bolt":
                yield Bolt(point(a), point(b), diameter=m(sizes[0]))
            case "cyl":
                yield Cylinder(point(a), point(b), radius=m(sizes[0]))
            case "tube":
                closed, finish = sizes
                yield Tube(tuple(map(point, a)), tuple(map(m, b)), closed, finish)
            case "disc":
                profile = disc_string.group[sizes[0]].profile
                if profile is None:
                    raise ValueError("missing disc profile")
                yield from profile.shapes(point(a), point(b))
            case _:
                raise ValueError(f"unknown component geometry {kind!r}")


def _bolt_ends(rows: list[list[Any]], spec: dict[str, Any]) -> dict[str, tuple[Prism, ...]]:
    """Instance the drawing's common ends at each grip and recorded roll angle."""
    grips = {mark: s for mark, *_, shapes in rows for s in shapes if s[0] == "bolt"}
    if not grips:
        return {}
    first = np.array([s[1] for s in grips.values()])
    last = np.array([s[2] for s in grips.values()])
    diameter = np.array([s[3] for s in grips.values()])[:, None]
    normal = first - last
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    # Reproduce the source roll about each grip, including the alternate
    # reference direction for bolts close to vertical.
    ref = np.where(np.abs(normal[:, 2:]) < 0.9, [0, 0, 1], [1, 0, 0])
    u = np.cross(ref, normal)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    roll = np.array([s[4] for s in grips.values()])[:, None]
    x = u * np.cos(roll) + np.cross(normal, u) * np.sin(roll)
    y = np.cross(normal, x)

    def extrusion(
        key: str, origin: NDArray[np.float64], sign: int
    ) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        sides, radius, depth = spec[key]
        theta = np.arange(sides) * (2 * np.pi / sides)
        radial = np.cos(theta)[:, None] * x[:, None] + sign * np.sin(theta)[:, None] * y[:, None]
        face = origin[:, None] + radial * (radius * diameter[:, None])
        return face, face + (sign * depth * diameter * normal)[:, None]

    head = extrusion("head", first, 1)
    nut = extrusion("nut", last, -1)
    tail = extrusion("tail", last - spec["nut"][2] * diameter * normal, -1)
    return {
        mark: tuple(_prism(a[i].tolist(), b[i].tolist()) for a, b in (head, nut, tail))
        for i, mark in enumerate(grips)
    }


def _fittings(rows: list[list[Any]]) -> dict[str, Fitting]:
    result: dict[str, Fitting] = {}
    for row in rows:
        fitting: Fitting
        match row:
            case ["clamp", diameter, marks]:
                fitting = Clamp(diameter=m(diameter))
            case ["armour", wire, rod, marks]:
                fitting = Armour(diameter=m(wire), rod_diameter=m(rod))
            case ["damper", key, marks]:
                fitting = damper.group[key]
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
        components = {row[0] for row in data["components"]}
        attachments = {}
        for mark, member, station in data["attachments"]:
            if mark not in components or mark in attachments:
                raise ValueError(f"invalid attachment for {mark}")
            attachments[mark] = OnMember(member, m(station))
        if unknown := fittings.keys() - components:
            raise ValueError(f"unknown fitting marks {sorted(unknown)}")
        ends = _bolt_ends(data["components"], data["bolt"])
        materials = {c.__name__: c for c in (Aluminum, Concrete, Copper, Steel)}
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
                    attachment=attachments.get(mark),
                    shapes=(*_solids(shapes), *ends.get(mark, ())),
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
