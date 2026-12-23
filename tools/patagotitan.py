"""Rebuild the Patagotitan calculation book and drawings from the public example."""

import argparse
import base64
import runpy
import tarfile
from dataclasses import replace
from pathlib import Path

from openline import drawing, mechanical, reporting
from openline.limits.results import Group

ROOT = Path(__file__).resolve().parents[1]


def viewer(package: Path, model: Path, target: Path) -> None:
    """Bundle the published Google viewer and license without a runtime network request."""
    with tarfile.open(package) as archive:

        def read(name: str) -> str:
            stream = archive.extractfile("package/" + name)
            if stream is None:
                raise ValueError(f"missing {name} in viewer package")
            return stream.read().decode("utf8")

        script = read("dist/model-viewer.min.js").split("//# sourceMappingURL=")[0]
        license_text = read("LICENSE")
    encoded = base64.b64encode(model.read_bytes()).decode("ascii")
    target.write_text(
        f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Patagotitan | OpenLine</title>
<link rel="icon" href="data:,">
<style>
body{{margin:0;background:#f3f7f8;color:#18384b;font:16px system-ui,sans-serif}}
model-viewer{{width:100vw;height:100dvh;--progress-bar-color:#00746d}}
header,footer{{position:absolute;left:4vw;pointer-events:none}}
@media(max-width:700px){{model-viewer{{height:74dvh;top:14dvh}}}}
header{{top:4vh}}h1{{margin:0;font-size:clamp(21px,3vw,36px)}}footer{{bottom:4vh}}
</style>
<model-viewer camera-controls touch-action="none" loading="eager"
    interaction-prompt="none" camera-orbit="26deg 81deg 105%" min-camera-orbit="auto auto 0.5%"
    max-camera-orbit="auto auto 260%" environment-image="neutral"
    alt="Patagotitan 765 kV suspension tower"></model-viewer>
<header><h1>Patagotitan</h1>765 kV suspension tower<br>Proposed design</header>
<footer>Loading model</footer>
<!-- {license_text} -->
<script type="module">{script}</script>
<script type="module">
const model=document.querySelector("model-viewer");
const note=document.querySelector("footer");
model.addEventListener("load",()=>
    note.textContent="Drag to orbit, scroll to zoom, right-drag to pan");
model.addEventListener("error",()=>note.textContent="Unable to display this model");
const bytes=Uint8Array.from(atob("{encoded}"),c=>c.charCodeAt(0));
model.src=URL.createObjectURL(new Blob([bytes],{{type:"model/gltf-binary"}}));
</script></html>""",
        encoding="utf8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--viewer", type=Path, help="Local @google/model-viewer package (.tgz)")
    parser.add_argument("--out", type=Path, default=ROOT / "dist/structural")
    args = parser.parse_args()
    out = args.out / "engineering"
    out.mkdir(parents=True, exist_ok=True)
    example = runpy.run_path(str(ROOT / "examples/lines/patagotitan.py"))
    study = example["study"]
    steel = example["steel_checks"]
    members = Group(checks=tuple(c for c in steel.checks if c.kind == "member"))
    peak = members.governing
    if not peak:
        raise ValueError("no evaluated member checks")
    bolts = Group(checks=tuple(c for c in steel.checks if c.rule == "Bolt interaction"))
    joint = bolts.governing
    if not joint:
        raise ValueError("no checked bolts")
    wind = study.response("Across")
    sheets = {
        "utilization": example["utilization"],
        "member": drawing.member(study.response(peak.case), peak.mark),
        "joint": drawing.connection(study.response(joint.case), joint.mark),
        "motion": drawing.deformed(wind, scale=12),
        "swing": drawing.swing(wind),
    }
    for name, sheet in sheets.items():
        for extension in ("svg", "png"):
            sheet.save(out / f"patagotitan-{name}.{extension}")
    scene = example["tower_scene"]
    model = out / "patagotitan.glb"
    scene.save(model)
    scene.save(out / "patagotitan.dxf")
    scene.select(phase="B").save(out / "patagotitan-suspension.glb")
    scene.select(group="Stays").save(out / "patagotitan-stays.step")
    scene.select(connection=example["splice"].mark).save(out / "patagotitan-splice.step")
    report = replace(example["report"], drawings=tuple(sheets.values()))
    for extension in ("html", "pdf", "csv", "zip"):
        report.save(out / f"patagotitan.{extension}")
    if args.viewer:
        viewer(args.viewer, model, args.out / "patagotitan-viewer.html")
    print(
        f"{len(study.responses)} solved cases, steel {steel.status}, "
        f"foundations {example['ground'].status}, service {example['service'].status}"
    )
    second = mechanical.study(study.structure, example["cases"], order=2, divisions=4)
    checks = example["assess"](second)
    direct = reporting.structural(
        second,
        *checks,
        title="Patagotitan second-order analysis",
        revision=report.revision,
        basis="Direct interaction with four subdivisions. Unfactored trial loads. No site rating.",
        assumptions=example["assumptions"],
        drawings=(drawing.utilization(checks[0]),),
        summary=True,
    )
    for extension in ("pdf", "zip"):
        direct.save(out / f"patagotitan-second-order.{extension}")
    print(
        f"{len(second.responses)} second-order cases, steel {checks[0].status}, "
        f"foundations {checks[1].status}, service {checks[2].status}"
    )
    print(out)


if __name__ == "__main__":
    main()
