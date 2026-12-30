"""Render catalog assemblies with Mitsuba 3. Install openline[render] first."""

import argparse
import csv
import html
import math
from collections import defaultdict
from pathlib import Path

import mitsuba as mi
import numpy as np
from PIL import Image

from openline import drawing, geometry
from openline.catalog.structures import frame, pole, tower
from openline.drawing._scene._materials import finish
from openline.drawing._scene._mesh import Mesher
from openline.structures.components import Owner
from openline.structures.geometry import Point
from openline.structures.solids import Revolution
from openline.structures.spatial import xyz
from openline.structures.supports import Hold, Wire

ROOT = Path(__file__).resolve().parents[1]


def _surfaces(items):
    """Bake only the placement matrices. Use the same tessellation as GLB."""
    mesher = Mesher(0.0015)
    batches = defaultdict(list)
    for n, item in enumerate(items):
        shape = item.shape
        if isinstance(shape, Point):
            continue
        if isinstance(shape, geometry.Segment) or item.face is not None:
            raise ValueError(f"unresolved framing in {item.mark}")
        part = mesher.place(item, None, n)
        mesh = part.mesh
        vertices = mesh.points
        normals = mesh.normals
        if part.axes is not None:
            vertices = vertices @ part.axes.T
            normals = normals @ np.linalg.inv(part.axes)
            normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
        vertices = vertices + part.origin
        batches[finish(item)].append((vertices, normals, mesh.triangles))
    return batches


def _mesh(style, batch):
    rgb = np.array([style.color >> k & 255 for k in (16, 8, 0)]) / 255
    props = mi.Properties()
    props["bsdf"] = mi.load_dict(
        {
            "type": "twosided",
            "material": {
                "type": "principled",
                "base_color": {"type": "rgb", "value": (rgb**1.8).tolist()},
                "metallic": style.metal,
                "roughness": style.roughness,
            },
        }
    )
    points, normals, triangles = zip(*batch, strict=True)
    offsets = np.cumsum([0] + [len(v) for v in points[:-1]])
    vertices = np.vstack(points)
    indices = np.vstack([t + i for i, t in zip(offsets, triangles, strict=True)])
    mesh = mi.Mesh(style.name, len(vertices), len(indices), props, has_vertex_normals=True)
    params = mi.traverse(mesh)
    params["vertex_positions"] = vertices.astype("f").ravel()
    params["vertex_normals"] = np.vstack(normals).astype("f").ravel()
    params["faces"] = indices.astype("uint32").ravel()
    params.update()
    return mesh


def _lighting(warm):
    # The latitude gradient supplies both illumination and the background.
    zenith, horizon = (
        ([0.09, 0.23, 0.46], [1.3, 0.57, 0.28]) if warm else ([0.08, 0.29, 0.67], [1.2, 1.34, 1.45])
    )
    cos = np.cos(np.linspace(0, math.pi, 256))[:, None, None]
    band = np.exp(-np.abs(cos) * 4)
    sky = (np.array(zenith) * (1 - band) + np.array(horizon) * band) * np.where(cos >= 0, 1, 0.35)
    environment = mi.Bitmap(np.tile(sky, (1, 512, 1)).astype("f"))
    sun = [3.5, 3.1, 2.5] if not warm else [6.0, 2.85, 1.13]
    return {
        "sky": {
            "type": "envmap",
            "bitmap": environment,
            "to_world": mi.ScalarTransform4f.rotate([1, 0, 0], 90),
        },
        "sun": {
            "type": "directional",
            "direction": [0.74, 0.53, -0.23 if warm else -0.74],
            "irradiance": {"type": "rgb", "value": sun},
        },
    }


def render(
    batches, target, size, samples, *, warm=False, focus=None, distance=None, direction=None
):
    """Render one view of the shared solid meshes."""
    if not batches:
        raise ValueError("no drawable surfaces")
    bounds = np.vstack([np.stack((v.min(0), v.max(0))) for b in batches.values() for v, _, _ in b])
    lo, hi = bounds.min(0), bounds.max(0)
    aim = (lo + hi) / 2 if focus is None else np.array(focus)
    direction = np.array(direction or ((-0.43, -1.0, -0.17) if warm else (0.38, -1.0, -0.12)))
    direction /= np.linalg.norm(direction)
    side = np.cross(direction, [0, 0, 1])
    side /= np.linalg.norm(side)
    up = np.cross(side, direction)
    width, height = size
    half = math.tan(math.radians(17))
    near = np.maximum(abs((bounds - aim) @ side), abs((bounds - aim) @ up) * width / height)
    reach = distance or max(near * 1.12 / half + (bounds - aim) @ direction)
    eye = aim + reach * direction
    if focus is None and eye[2] <= lo[2]:
        eye[2] = lo[2] + 0.02
    camera = mi.ScalarTransform4f.look_at(origin=eye.tolist(), target=aim.tolist(), up=[0, 0, 1])
    scene = {
        "type": "scene",
        "integrator": {"type": "path", "max_depth": 3},
        "sensor": {
            "type": "perspective",
            "to_world": camera,
            "fov": 34,
            "fov_axis": "x",
            "sampler": {"type": "stratified", "sample_count": samples},
            "film": {
                "type": "hdrfilm",
                "width": width,
                "height": height,
                "filter": {"type": "gaussian"},
            },
        },
        **_lighting(warm),
    }
    if focus is None:
        floor = mi.ScalarTransform4f.translate(
            [0, 0, float(lo[2]) - 0.015]
        ) @ mi.ScalarTransform4f.scale([float(15 * reach)] * 3)
        scene["grade"] = {
            "type": "rectangle",
            "to_world": floor,
            "bsdf": {
                "type": "diffuse",
                "reflectance": {"type": "rgb", "value": [0.33, 0.31, 0.255]},
            },
        }
    for n, (style, batch) in enumerate(batches.items()):
        scene[f"metal{n}"] = _mesh(style, batch)
    image = np.asarray(mi.render(mi.load_dict(scene), spp=samples))
    # Smooth highlight rolloff, then linear RGB to sRGB.
    linear = 1.0 - np.exp(-np.maximum(image, 0) * 1.4)
    srgb = np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)
    Image.fromarray(np.uint8(np.clip(srgb, 0, 1) * 255 + 0.5)).save(target)


def details(structure):
    """Frame the outer string and a bolted connection using installed coordinates."""
    index = max(
        (i for i, s in enumerate(structure.supports) if s.wire is Wire.PHASE),
        key=lambda i: structure.supports[i].point.across.si,
    )
    start = structure.supports[index]
    points = np.stack(
        [
            xyz(p)
            for part in structure.components.values()
            if part.support == index and part.owner is Owner.STRING
            for shape in part.shapes
            if isinstance(shape, Revolution)
            for p in (shape.start, shape.end)
        ]
    )
    if start.hold is Hold.STRAIN:
        points = points[points[:, 1] <= 0]
    lo, hi = points.min(0), points.max(0)
    focus = (lo + hi) / 2
    yield "insulators", focus, (0.64, -1.0, 0.17), max(hi - lo + [1.2, 1.2, 1.45]) * 2.15
    j = max(
        (j for j in structure.connections if j.bolts),
        key=lambda j: (len(j.members), -j.point.along.si, j.point.height.si),
    )
    yield "joint", xyz(j.point), (0.54, -1.0, 0.34), 2.45


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("names", nargs="*", type=str.upper)
    cli.add_argument("--out", type=Path, default=ROOT / "dist/catalog")
    cli.add_argument("--size", type=int, default=1200)
    cli.add_argument("--samples", type=int, default=16)
    cli.add_argument("--day-only", action="store_true")
    cli.add_argument("--glb", action="store_true", help="Save each 3D model beside its renderings")
    cli.add_argument(
        "--resume",
        action="store_true",
        help="Keep images already rendered into this output directory",
    )
    cli.add_argument(
        "--details",
        action="store_true",
        help="Include close-ups of the insulators and a bolted joint for each entry",
    )
    args = cli.parse_args()
    mi.set_variant("scalar_rgb")
    mi.set_log_level(mi.LogLevel.Error)
    catalog = {k: v for family in (tower, frame, pole) for k, v in family.group.entries.items()}
    if set(args.names) - catalog.keys():
        cli.error("unknown catalog entry")
    if args.size <= 0 or args.samples <= 0:
        cli.error("size and samples must be positive")
    args.out.mkdir(exist_ok=True, parents=True)
    coverage = []
    rows = []
    for key in args.names or catalog:
        entry = catalog[key]
        model = geometry.assemble(entry)
        images = []
        views = [("", entry.name, {"warm": False})]
        if not args.day_only:
            views.append(("-evening", "Evening", {"warm": True}))
        if args.details:
            views.extend(
                ("-" + name, name, {"focus": focus, "direction": direction, "distance": reach})
                for name, focus, direction, reach in details(model.structure)
            )
        batches = None
        for suffix, caption, options in views:
            file = key.lower() + suffix + ".png"
            if not args.resume or not (args.out / file).is_file():
                if batches is None:
                    batches = _surfaces(model.items)
                ratio = 0.8 if "focus" in options else 1.18
                render(
                    batches,
                    args.out / file,
                    (args.size, round(args.size * ratio)),
                    args.samples,
                    **options,
                )
            images.append(
                f'<a href="{file}"><img loading="lazy" src="{file}" '
                f'alt="{html.escape(caption)}"></a>'
            )
        count = len(entry.pieces)
        joints = len(entry.connections)
        note = f"{count:,} members, {len(entry.components):,} components, {joints:,} joints"
        coverage.append(
            (
                key,
                type(entry).__name__,
                count,
                len(entry.components),
                joints,
                sum(len(j.bolts) for j in entry.connections),
            )
        )
        link = ""
        if args.glb:
            output = args.out / (key.lower() + ".glb")
            drawing.scene(model).save(output)
            link = f' <a download href="{output.name}">Download 3D model</a>'
        rows.append(
            f"<h2>{html.escape(entry.name)}</h2><p>{note}{link}</p><section>"
            + "".join(images)
            + "</section>"
        )
        print(key, note, flush=True)
    with (args.out / "inventory.csv").open("w", newline="", encoding="utf8") as handle:
        table = csv.writer(handle)
        table.writerow(("Entry", "Family", "Members", "Components", "Joints", "Bolts"))
        table.writerows(coverage)
    (args.out / "index.html").write_text(
        """<!DOCTYPE html><html lang="en"><meta charset="utf-8">
<title>OpenLine structure catalog</title>
<style>body{font:16px system-ui;margin:3% auto;width:min(94%,1100px);color:#183340}
h2{margin:2em 0 0}p{margin:.35em 0 1em}
section{display:grid;grid-template-columns:1.35fr 1fr;gap:8px}
img{width:100%;display:block}section:has(a:nth-child(3):last-child) a:first-child{grid-row:span 2}
@media(max-width:660px){section{display:block}}</style>
<h1>OpenLine structure catalog</h1>
<p>Synthetic reference installations. Select a view for the full-size rendering.</p>
<a href="inventory.csv">Download physical inventory</a>"""
        + "".join(rows)
        + "</html>",
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
