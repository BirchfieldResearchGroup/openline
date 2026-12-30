"""Run python -m sources.openline.patagotitan.builder [--check] from the repository root."""

import argparse
import gzip
import json
from dataclasses import fields
from enum import Enum
from pathlib import Path

from openline.catalog import reference
from openline.hardware import Damper
from openline.materials import StructuralSteel
from openline.structures import drilling
from openline.structures.connections import Inventory
from openline.structures.geometry import Point
from openline.structures.supports import Hold, Support, VSeat, Wire
from openline.units import Length, m, mm

from . import _drawing, equipment, framing, shop, steelwork

DATA = Path(__file__).resolve().parents[4] / "src/openline/catalog/structures/_data/patagotitan"


def encode(obj):
    if isinstance(obj, Point):
        return {"Point": [obj.across.si, obj.along.si, obj.height.si]}
    if isinstance(obj, Length):
        return {"m": obj.si}
    if isinstance(obj, type):
        return {"material": obj.__name__}
    if isinstance(obj, Enum):
        return {type(obj).__name__: obj.name}
    if isinstance(obj, Damper):
        return {"damper": reference(obj).rsplit(".", 1)[1]}
    return {type(obj).__name__: {f.name: getattr(obj, f.name) for f in fields(obj) if f.init}}


def save(name, model, check):
    data = json.dumps(model, default=encode, allow_nan=False, separators=(",", ":")).encode()
    path = DATA / (name + ".json.gz")
    if check:
        if gzip.decompress(path.read_bytes()) != data:
            raise ValueError(f"out of date {path}")
    else:
        DATA.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(data, compresslevel=6, mtime=0))


def build(steel, supports):
    raw = _drawing.inventory("patagotitan")
    pieces = {p.mark: p for s in steel.values() for p in s.pieces}
    joints = framing.connections(raw, pieces, supports)
    joints, tubes = steelwork.reinforce(joints, pieces)
    inventory = Inventory(
        components=(
            *equipment.components(raw, supports),
            *tubes,
            *equipment.stays(joints, supports),
        ),
        connections=joints,
    )

    return drilling.drill(shop.detail(inventory, pieces), pieces, clearance=mm(2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    drawing, steel = _drawing.steel("patagotitan", material=StructuralSteel)
    steel = steelwork.angles(steel)
    pins = drawing["pins"]
    seat = VSeat(m(2 * pins["ear"]), m(pins["drop"]))

    def phase(center: Point, first: int) -> Support:
        mounts = tuple(
            Point(center.across + m(dx), center.along, m(pins["z_hang"]))
            for dx in (-pins["hx"], pins["hx"])
        )
        return Support(
            Wire.PHASE,
            center,
            Hold.V_STRING,
            mounts=mounts,
            seat=seat,
            joints=(f"J{first:04}", f"J{first + 1:04}"),
        )

    shields = tuple(
        Support(Wire.SHIELD, _drawing.point(p), Hold.CLAMP, joints=(f"S{i}",))
        for i, p in enumerate(drawing["shields"], 1)
    )
    phases = tuple(phase(_drawing.point(p), 123 + 2 * i) for i, p in enumerate(drawing["phases"]))
    supports = (*shields, *phases)
    save("framing", tuple(steel.values()), args.check)
    save("inventory", build(steel, supports), args.check)


if __name__ == "__main__":
    main()
