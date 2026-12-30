"""Read immutable, fully resolved shop drawings. Only known record types may be loaded."""

import gzip
import json
from importlib.resources import files
from typing import Any

from openline.catalog.hardware import damper
from openline.hardware import Armour, Clamp, Ring
from openline.materials import Aluminum, Copper, PierConcrete, StructuralSteel
from openline.structures.attachments import AtJoint, Between, OnMember, Stay, Terminal
from openline.structures.components import Component, Owner
from openline.structures.connections import BoltGroup, Connection, Hole, Incidence, Inventory, Weld
from openline.structures.geometry import Point
from openline.structures.members import Role
from openline.structures.schedule import Piece, Schedule
from openline.structures.sections import EqualAngle, Pipe
from openline.structures.solids import Bolt, Cylinder, Prism, Revolution, Tube
from openline.units import Density, Mass, m

_RECORDS: dict[str, Any] = {
    c.__name__: c
    for c in (
        Density,
        Mass,
        Piece,
        Schedule,
        EqualAngle,
        Pipe,
        Prism,
        Revolution,
        Bolt,
        Cylinder,
        Tube,
        AtJoint,
        Between,
        OnMember,
        Stay,
        Terminal,
        Component,
        Inventory,
        Connection,
        Incidence,
        BoltGroup,
        Weld,
        Hole,
        Armour,
        Clamp,
        Ring,
    )
}
_MATERIALS = {c.__name__: c for c in (StructuralSteel, Aluminum, Copper, PierConcrete)}


def _decode(row: Any) -> Any:
    if isinstance(row, list):
        return tuple(map(_decode, row))
    if not isinstance(row, dict):
        return row
    [(kind, value)] = row.items()
    if kind == "Piece":
        value["role"] = Role(value["role"])
    match kind:
        case "Point":
            return Point(*map(m, value))
        case "m":
            return m(value)
        case "Owner":
            return Owner[value]
        case "material":
            return _MATERIALS[value]
        case "damper":
            return damper.group[value]
        case _:
            return _RECORDS[kind](**{k: _decode(v) for k, v in value.items()})


def read(name: str, table: str) -> Any:
    path = files("openline.catalog.structures") / "_data" / name / (table + ".json.gz")
    return _decode(json.loads(gzip.decompress(path.read_bytes())))
