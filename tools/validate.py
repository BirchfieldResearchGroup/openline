"""Independent elastic truss verification.

Run with uv run --group validation python tools/validate.py.

The target translations are from OpenSeesPy's Elastic Truss Analysis example.
https://openseespydoc.readthedocs.io/en/latest/src/truss.html
"""

import csv
from pathlib import Path

import numpy as np
from Pynite import FEModel3D

from openline import mechanical as m
from openline import units as u
from openline.materials import StructuralSteel
from openline.structures import Ground, Tower
from openline.structures.connections import Attachment, Inventory, Restraint
from openline.structures.geometry import Point
from openline.structures.members import Behavior
from openline.structures.panels import Body
from openline.structures.schedule import Piece, Schedule
from openline.structures.sections import Rectangle

INCH = 0.0254
KIP = 4448.2216152605


class Elastic(StructuralSteel):
    """Published elastic modulus for this example, in SI units."""

    modulus = u.Stress(3000 * KIP / INCH**2)


def openline():
    def node(x, z):
        return Point(u.m(x * INCH), u.m(0), u.m(z * INCH))

    base = [node(x, 0) for x in (0, 144, 168)]
    head = node(72, 96)
    members = tuple(
        Piece.straight(
            p,
            head,
            mark=f"T{i}",
            role="brace",
            section=Rectangle(u.m(INCH), u.m(INCH * area)),
            behavior=Behavior.AXIAL,
        )
        for i, (p, area) in enumerate(zip(base, (10, 5, 5), strict=True), 1)
    )
    schedule = Schedule(group="Truss", material=Elastic, density=Elastic.density, pieces=members)
    fixed = Restraint(across=True, along=True, up=True)
    inventory = Inventory.at_ends(
        members,
        attachment=Attachment.PINNED,
        restraints={**dict.fromkeys(base, fixed), head: Restraint(along=True)},
    )
    joints = {j.point: j.mark for j in inventory.connections}
    truss = Tower(
        name="Elastic truss",
        datum=Ground((u.m(0),)),
        supports=(),
        voltages=(),
        line_angles=(),
        bases=(),
        legs=(),
        body=(Body(construction=schedule),),
        crossarms=(),
        peaks=(),
        head=(),
        inventory=inventory,
    )
    applied = m.Load(joint=joints[head], across=u.n(100 * KIP), up=u.n(-50 * KIP))
    state = m.analyze(truss, m.LoadCase(name="Static", loads=(applied,)))
    d = state.displacement(joints[head])
    reactions = [state.reaction(joints[p]) for p in base]
    return np.array(
        [
            d.across.si / INCH,
            d.up.si / INCH,
            *(f.si / KIP for r in reactions for f in (r.across, r.up)),
        ]
    )


def pynite():
    """Assemble a second model in kip and inch units directly in PyNite."""
    truss = FEModel3D()
    truss.add_material("Elastic", 3000.0, 1200.0, 0.25, 0.0)
    truss.add_node("D", 72.0, 96.0, 0.0)
    truss.def_support("D", False, False, True, True, True, True)
    for name, x, area in (("A", 0.0, 10.0), ("B", 144.0, 5.0), ("C", 168.0, 5.0)):
        truss.add_node(name, x, 0.0, 0.0)
        truss.def_support(name, True, True, True, True, True, True)
        truss.add_section(name, area, 1.0, 1.0, 1.0)
        truss.add_member(name, name, "D", "Elastic", name)
        truss.def_releases(name, Rzi=True, Rzj=True)
    truss.add_node_load("D", "FX", 100.0)
    truss.add_node_load("D", "FY", -50.0)
    truss.analyze_linear()
    d = truss.nodes["D"]
    return np.array(
        [
            d.DX["Combo 1"],
            d.DY["Combo 1"],
            *(
                r["Combo 1"]
                for node in ("A", "B", "C")
                for r in (truss.nodes[node].RxnFX, truss.nodes[node].RxnFY)
            ),
        ]
    )


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=Path("dist/structural/studies"))
    folder = cli.parse_args().out
    folder.mkdir(parents=True, exist_ok=True)
    a, b = openline(), pynite()
    target = (0.53009277713228375, -0.17789363846931769)
    np.testing.assert_allclose(a[:2], target, atol=1e-10, rtol=1e-10)
    np.testing.assert_allclose(a, b, atol=1e-10, rtol=1e-10)
    with (folder / "truss.csv").open("w", newline="") as handle:
        rows = csv.writer(handle)
        rows.writerow(("Quantity", "OpenLine", "PyNite", "OpenSeesPy"))
        keys = ("Dx in", "Dy in", *(f"{j} {f} kip" for j in "ABC" for f in ("Fx", "Fy")))
        rows.writerows(zip(keys, a, b, (*target, *("",) * 6), strict=True))
    print("Peak absolute difference from PyNite", abs(a - b).max())
