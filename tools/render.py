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

from openline import geometry, mechanical
from openline.catalog.structures import frame, pole, tower
from openline.drawing._scene._materials import finish
from openline.drawing._scene._mesh import Mesher
from openline.drawing._scene._primitives import sweep
from openline.structures._spatial import xyz
from openline.structures.geometry import Face, Point

ROOT = Path(__file__).resolve().parents[1]


def _surfaces(items):
    """Bake only the placement matrices. Use the same tessellation as GLB."""
    mesher = Mesher(0.0015)
    batches = defaultdict(list)
    for n, item in enumerate(items):
        shape = item.shape
        if isinstance(shape, Point) or item.face is Face.LONGITUDINAL:
            continue
        if isinstance(shape, geometry.Segment):
            # Visible strokes in a diagram. Never assign sections to a catalog entry.
            radius = (
                0.16
                if item.group == "Poles"
                else 0.055
                if item.name in ("beam", "chord")
                else 0.032
            )
            start, end = xyz(shape.start), xyz(shape.end)
            if np.linalg.norm(end - start) < 1e-8:
                continue
            mesh = sweep(np.stack((start, end)), np.full(2, radius), 12, False)
            vertices = mesh.points
            normals = mesh.normals
        else:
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


def render(items, target, size, samples, *, warm=False, focus=None, distance=None, direction=None):
    """Render real solids or a marked diagram from one fixed perspective."""
    batches = _surfaces(items)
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
    target.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.uint8(np.clip(srgb, 0, 1) * 255 + 0.5)).save(target)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("names", nargs="*", type=str.upper)
    cli.add_argument("--out", type=Path, default=ROOT / "dist/structural/catalog")
    cli.add_argument("--size", type=int, default=1200)
    cli.add_argument("--samples", type=int, default=16)
    cli.add_argument("--day-only", action="store_true")
    cli.add_argument(
        "--resume",
        action="store_true",
        help="Keep images already rendered into this output directory",
    )
    cli.add_argument(
        "--details",
        action="store_true",
        help="Include views of the center suspension and lower stays",
    )
    args = cli.parse_args()
    mi.set_variant("scalar_rgb")
    mi.set_log_level(mi.LogLevel.Error)
    catalog = {k: v for family in (tower, frame, pole) for k, v in family.group.entries.items()}
    if set(args.names) - catalog.keys():
        cli.error("unknown catalog entry")
    if args.size <= 0 or args.samples <= 0:
        cli.error("size and samples must be positive")
    coverage = []
    rows = []
    for key in args.names or catalog:
        entry = catalog[key]
        model = geometry.assemble(entry)
        images = []
        for warm in [False] if args.day_only else [False, True]:
            file = key.lower() + ("-evening" if warm else "") + ".png"
            if not args.resume or not (args.out / file).is_file():
                render(
                    model.items,
                    args.out / file,
                    (args.size, round(args.size * 1.18)),
                    args.samples,
                    warm=warm,
                )
            images.append(f'<a href="{file}"><img loading="lazy" src="{file}" alt="{key}"></a>')
        if args.details and key == "PATAGOTITAN":
            for name, focus, direction, reach in (
                ("suspension", (0, 0, 35.7), (0.55, -1.0, 0.12), 14.5),
                ("terminals", (0, 0, 33.91), (0.72, -1.0, 0.48), 4.4),
                ("bridge", (-11.10, -0.986, 39.44), (-0.2, -1.0, -0.62), 3.6),
                ("splice", (-2.3, 0, 9.7), (0.65, -1.0, 0.22), 5.4),
            ):
                if name == "splice":
                    joint = next(j for j in entry.connections if j.mark == "J0001")
                    focus = xyz(joint.point)
                file = name + ".png"
                if not args.resume or not (args.out / file).is_file():
                    render(
                        model.items,
                        args.out / file,
                        (args.size, round(args.size * 0.8)),
                        args.samples,
                        focus=focus,
                        direction=direction,
                        distance=reach,
                    )
                images.append(
                    f'<a href="{file}"><img loading="lazy" src="{file}" alt="{name}"></a>'
                )
        linework = {i.mark for i in model.items if isinstance(i.shape, geometry.Segment)}
        elevations = {i.mark for i in model.items if i.face is not None}
        solids = {i.mark for i in model.items if not isinstance(i.shape, geometry.Segment | Point)}
        result = mechanical.readiness(entry)
        note = "Diagram with line weights" if linework or elevations else "Model solids"
        coverage.append(
            (
                key,
                type(entry).__name__,
                len(elevations),
                len(linework),
                len(solids),
                len(getattr(entry, "pieces", ())),
                len(getattr(entry, "connections", ())),
                result.ready,
                str(result),
            )
        )
        rows.append(f"<h2>{html.escape(entry.name)}</h2><p>{note}</p>" + "".join(images))
        print(key, note, flush=True)
    with (args.out / "inventory.csv").open("w", newline="", encoding="utf8") as handle:
        table = csv.writer(handle)
        table.writerow(
            (
                "Entry",
                "Family",
                "Elevation marks",
                "Centerline marks",
                "Solid marks",
                "Scheduled members",
                "Joints",
                "Unloaded model ready",
                "Readiness",
            )
        )
        table.writerows(coverage)
    (args.out / "index.html").write_text(
        """<!DOCTYPE html><html lang="en"><meta charset="utf-8">
<title>OpenLine structure catalog</title>
<style>body{font:16px system-ui;margin:3% auto;width:min(94%,1100px);color:#183340}
h2{margin:2em 0 0}p{margin:.35em 0 1em}img{width:49%;margin-right:1%}</style>
<h1>OpenLine structure catalog</h1>
<p>Illustrative views. Line weights do not specify member sections.
Where the catalog supplies separate elevations, the transverse view is shown.</p>
<a href="inventory.csv">Download physical inventory and analysis readiness</a>"""
        + "".join(rows)
        + "</html>",
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
