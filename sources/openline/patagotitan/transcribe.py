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
from unittest.mock import patch

import numpy as np

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "src/openline/catalog/structures/_data/patagotitan"


def source_files(directory: Path):
    """Check all three inputs before importing code from the local archive."""
    document = tomllib.loads(Path(__file__).with_name("document.toml").read_text("utf8"))
    source = document["conditions"]["source"]
    paths = []
    for key in ("archive", "members", "spec"):
        path = directory / source[key]
        expected = document["sha256"] if key == "archive" else source[f"{key}_sha256"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"review the changed source before transcribing {path.name}")
        paths.append(path)
    return paths


def survey(source):
    """Record unrounded sections, grip endpoints and paths before mesh tessellation."""
    traces = {}
    phases = {}
    sweep = source.sweep
    assembly = source.phase_assembly

    class Survey(source.Lattice):
        def __init__(self, model):
            super().__init__(model)
            model.fasteners = self.bolts

        def _angle(self, q0, q1, u, v, b, t, group, role, wp):
            super()._angle(q0, q1, u, v, b, t, group, role, wp)
            self.m.members[-1]["dimensions"] = [b, t]

    def trace(path, radius, *args, **kwargs):
        mesh = sweep(path, radius, *args, **kwargs)
        radii = np.broadcast_to(radius, len(path))
        # Keep a reference to the original mesh until the model has finished merging.
        traces[id(mesh)] = (mesh, path, radii, kwargs.get("closed", False))
        return mesh

    def phase(model, params, x):
        # Tag only geometry emitted by this call. Proximity alone cannot identify
        # an assembly or tell whether a particular fitting is energized.
        label = {-params.phase_spacing: "A", 0: "B", params.phase_spacing: "C"}[x]
        first = len(model.solids)
        starts = {key: len(items) for key, items in model.buf.items()}
        center = assembly(model, params, x)
        for solid in model.solids[first:]:
            phases[id(solid)] = label
        for key, items in model.buf.items():
            for mesh in items[starts.get(key, 0) :]:
                phases[id(mesh)] = label
        return center

    with (
        patch.object(source, "Lattice", Survey),
        patch.object(source, "sweep", trace),
        patch.object(source, "phase_assembly", phase),
        patch.object(source, "signs", lambda *args: None),  # render-only lettering
    ):
        model = source.build_tower()
    return model, traces, phases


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


def sweep_name(group, finish, radii, closed):
    if closed:
        return {0.030: "grading ring", 0.028: "bundle shield ring"}[float(radii[0])]
    if group == "Conductors" and finish == "alu":
        return "armour rod"
    if finish == "conductor":
        return "wire stub"
    if group == "Hardware" and len(set(radii)) > 1:
        return "clamp"
    if group == "ShieldWires" and len(set(radii)) > 1:
        return "shield clamp"
    if group == "ShieldWires" and radii[0] == 0.006:
        return "damper cable"
    return "sweep"


def geometry(model, members, traces, phases):
    """Separate scheduled angles and optional details, retaining the source order."""
    groups = defaultdict(list)
    details = []
    for solid in model.solids:
        kind, group, name, a, b, *args = solid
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
            details.append([group, name, phases.get(id(solid)), kind, a, b, *args])

    for p, normal, outer, inner, diameter in model.fasteners:
        details.append(
            ["Bolts", "bolt", None, "bolt", p + normal * outer, p - normal * inner, diameter]
        )

    for (group, finish), meshes in model.buf.items():
        for mesh in meshes:
            if id(mesh) not in traces:
                continue
            _, path, radii, closed = traces[id(mesh)]
            name = sweep_name(group, finish, radii, closed)
            details.append([group, name, phases.get(id(mesh)), "tube", path, radii, closed, finish])

    if members or sum(map(len, groups.values())) != 580 or len(details) != 5884:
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
    return drawing, groups, details


def encode(data):
    return json.dumps(
        data, default=lambda value: value.tolist(), allow_nan=False, separators=(",", ":")
    )


def records(rows):
    """One record per line keeps changes to individual pieces reviewable."""
    return "[\n" + ",\n".join(map(encode, rows)) + "\n]"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory with the original design files")
    parser.add_argument("--check", action="store_true", help="compare without writing")
    args = parser.parse_args()
    archive, table, spec = source_files(args.directory.resolve())
    sys.path.insert(0, str(archive) + "/pylon765")
    import tower

    model, traces, phases = survey(tower)
    members = verify(model, table, json.loads(spec.read_text("utf8")))
    drawing, groups, details = geometry(model, members, traces, phases)
    tables = ",\n".join(f"{encode(name)}:{records(rows)}" for name, rows in groups.items())
    steel = encode(drawing)[:-1] + ',\n"groups":{\n' + tables + "\n}}"
    for filename, data in (("steel.json", steel), ("details.json", records(details))):
        path = DATA / filename
        if args.check:
            if path.read_text("utf8") != data + "\n":
                raise ValueError(f"{filename} differs from the pinned model")
        else:
            DATA.mkdir(parents=True, exist_ok=True)
            path.write_text(data + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
