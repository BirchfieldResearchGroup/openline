"""Rebuild the Patagotitan steel and component tables.

Run `uv run sources/openline/patagotitan/transcribe.py DIRECTORY` with the folder
holding the three design files listed in document.toml. Add `--check` to compare
both tables without writing.
"""

import argparse
import csv
import hashlib
import json
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

import numpy as np
from components import Components, build
from joints import Joints, lattice
from numpy.typing import NDArray
from steelwork import attachments, profiles

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "src/openline/catalog/structures/_data/patagotitan"
DOCUMENT = tomllib.loads(Path(__file__).with_name("document.toml").read_text("utf8"))
CONDITIONS = DOCUMENT["conditions"]


def source_files(directory: Path):
    """Check all three inputs before importing code from the local archive."""
    source = CONDITIONS["source"]
    paths = []
    for key in ("archive", "members", "spec"):
        path = directory / source[key]
        expected = DOCUMENT["sha256"] if key == "archive" else source[f"{key}_sha256"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"review the changed source before transcribing {path.name}")
        paths.append(path)
    return paths


def verify(model, table, spec):
    """Compare every working point, cut and mass at the published precision."""
    members = {r["mark"]: r for r in model.members}
    with table.open(encoding="utf8", newline="") as file:
        rows = list(csv.DictReader(file))
    if len(rows) != len(members) or {r["mark"] for r in rows} != members.keys():
        raise ValueError("member marks differ")
    axes = ("x0", "y0", "z0", "x1", "y1", "z1")
    for row in rows:
        member = members[row["mark"]]
        coordinates = (*member["p0"], *member["p1"])
        if (
            any(row[k] != member[k] for k in ("group", "role", "section"))
            or abs(member["length_m"] - float(row["length_m"])) > 0.000501
            or abs(member["mass_kg"] - float(row["mass_kg"])) > 0.00501
            or any(
                abs(x - float(row[k])) > 0.000501 for k, x in zip(axes, coordinates, strict=True)
            )
        ):
            raise ValueError(f"member table differs at {row['mark']}")

    overall = spec["overall"]
    if (
        len(members) != overall["members"]
        or len(model.fasteners) != overall["bolts"]
        or round(model.info["height_m"], 2) != overall["height_m"]
        or round(model.info["width_m"], 2) != overall["crossarm_width_m"]
        or round(model.info["sag_m"], 2) != spec["line"]["sag_m"]
        or round(model.info["steel_kg"] / 1000, 1) != overall["steel_mass_t"]
    ):
        raise ValueError("geometry differs from the supplied specification")
    return members


def bolt_rolls(count: int) -> NDArray[np.float64]:
    """Lattice.emit_bolts assigns each grip a repeatable angle in radians."""
    rng = np.random.default_rng(CONDITIONS["bolt"]["seed"])
    # Even on the largest head, this moves a vertex by less than 1e-14 m.
    return rng.uniform(0, np.pi, count).round(12)


def geometry(model, members, parts):
    """Separate scheduled angles and optional details, retaining the source order."""
    groups = defaultdict(list)
    for solid in model.solids:
        kind, group, name, a, b, *_ = solid
        mark = name.split()[0]
        if mark in members:
            row = members.pop(mark)
            if group != row["group"] or kind != "prism":
                raise ValueError(mark)
            groups[group].append(
                [
                    mark,
                    row["role"],
                    row["dimensions"],
                    row["p0"],
                    row["p1"],
                    a,
                    b,
                ]
            )
        else:
            parts.solid(solid)

    rolls = bolt_rolls(len(model.fasteners))
    for i, (p, normal, outer, inner, diameter) in enumerate(model.fasteners):
        shape = ["bolt", p + normal * outer, p - normal * inner, diameter, rolls[i]]
        owner = "FOUNDATION" if i in model.footing_bolts else "TOWER"
        parts.add("Bolts", "bolt", shape, owner, material="Steel")
    parts.fittings(model)
    if members or sum(map(len, groups.values())) != 580:
        raise ValueError("incomplete transcription")
    info = model.info
    drawing = dict(
        width=info["width_m"],
        top=info["height_m"],
        base=2 * model.p.base_half,
        phases=info["phases"],
        shields=info["shield"],
        pins={key: info["hang"][key] for key in ("hx", "z_hang", "ear", "drop")},
    )
    return drawing, groups


def encode(data):
    return json.dumps(
        data, default=lambda value: value.tolist(), allow_nan=False, separators=(",", ":")
    )


def records(rows):
    """One record per line keeps changes to individual pieces reviewable."""
    return "[\n" + ",\n".join(map(encode, rows)) + "\n]"


def fittings(components):
    """Assign engineering roles once at transcription, independently of display names."""
    span = CONDITIONS["span"]
    phase = span["phase_diameter_mm"] / 1000
    shield = span["shield_diameter_mm"] / 1000
    groups = defaultdict(list)
    for mark, _, name, owner, *_, shapes in components:
        if owner == "DAMPER":
            key = ("damper", "STOCKBRIDGE_11_5")
        elif name in ("clamp", "shield clamp"):
            key = ("clamp", phase if name == "clamp" else shield)
        elif name in ("grading ring", "bundle shield ring", "armour rod"):
            radii = shapes[0][2]
            if min(radii) != max(radii):
                raise ValueError(f"nonuniform fitting section at {mark}")
            diameter = float(radii[0]) * 2
            if name == "armour rod":
                key = ("armour", phase, diameter)
            else:
                key = ("ring", "grading" if name == "grading ring" else "shielding", diameter)
        else:
            continue
        groups[key].append(mark)
    return records([[*key, marks] for key, marks in groups.items()])


def details(components, connections, groups):
    return (
        '{"components":'
        + records(components)
        + ',\n"connections":'
        + records(connections)
        + ',\n"fittings":'
        + fittings(components)
        + ',\n"attachments":'
        + records(attachments(components, groups, CONDITIONS["climbing"]))
        + ',\n"bolt":'
        + encode({key: CONDITIONS["bolt"][key] for key in ("head", "nut", "tail")})
        + "}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory with the original design files")
    parser.add_argument("--check", action="store_true", help="compare without writing")
    args = parser.parse_args()
    archive, table, spec = source_files(args.directory.resolve())
    sys.path.insert(0, str(archive) + "/pylon765")
    import tower

    parts, joints = Components(), Joints()
    model = build(tower, lattice(tower, joints), parts)
    members = verify(model, table, json.loads(spec.read_text("utf8")))
    drawing, groups = geometry(model, members, parts)
    profiles(groups)
    hardware = details(parts.components, joints.records(parts), groups)
    tables = ",\n".join(f"{encode(name)}:{records(rows)}" for name, rows in groups.items())
    steel = encode(drawing)[:-1] + ',\n"groups":{\n' + tables + "\n}}"
    for filename, data in (("steel.json", steel), ("details.json", hardware)):
        path = DATA / filename
        if args.check:
            if path.read_text("utf8") != data + "\n":
                raise ValueError(f"{filename} differs from the pinned model")
        else:
            DATA.mkdir(parents=True, exist_ok=True)
            path.write_text(data + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
