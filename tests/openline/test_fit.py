"""Independent solid checks against neighboring parts, using the STEP kernel."""

from collections import defaultdict

import numpy as np
from OCP.Bnd import Bnd_Box, Bnd_OBB
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopoDS import TopoDS_Shape

from openline import geometry
from openline.catalog.structures.tower import PATAGOTITAN
from openline.geometry._brep import place


def test_fasteners_and_cleats_clear_neighboring_parts() -> None:
    """Check field plates, cleats, fork heads and complete bolts outside their drilled stacks."""
    tower = PATAGOTITAN
    stacks: dict[str, set[str]] = defaultdict(set)
    marks = set(tower.pieces)
    for joint in tower.connections:
        marks.update(joint.parts)
        for h in joint.holes:
            if h.bolt:
                stacks[h.bolt].add(h.part)
    checked = set(stacks) | {
        mark for j in tower.connections for g in j.bolt_groups for mark in g.parts
    }
    checked.update(
        mark for j in tower.connections if j.name == "fork head plate" for mark in j.parts
    )
    # Start with each actual solid in installation coordinates. Cull pairs with
    # axis-aligned and oriented bounds before doing the solid intersection.
    parts: list[tuple[str, TopoDS_Shape, Bnd_OBB]] = []
    bounds = []
    for item in geometry.assemble(tower).items:
        if item.mark not in marks and item.mark not in stacks:
            continue
        placed = place(item)
        solid = placed.build().Moved(placed.location)
        box = Bnd_Box()
        BRepBndLib.Add_s(solid, box)
        bounds.append((*box.CornerMin().Coord(), *box.CornerMax().Coord()))
        oriented = Bnd_OBB()
        BRepBndLib.AddOBB_s(solid, oriented)
        parts.append((item.mark, solid, oriented))
    lo, hi = np.split(np.array(bounds), 2, axis=1)
    clashes = []
    for k, (mark, body, box) in enumerate(parts):
        if mark not in checked:
            continue
        near = np.flatnonzero(
            (lo[:, 0] <= hi[k, 0])
            & (hi[:, 0] >= lo[k, 0])
            & (lo[:, 1] <= hi[k, 1])
            & (hi[:, 1] >= lo[k, 1])
            & (lo[:, 2] <= hi[k, 2])
            & (hi[:, 2] >= lo[k, 2])
        )
        for ix in near:
            name, shape, other = parts[ix]
            if (
                name == mark
                or name in stacks.get(mark, set())
                or mark in stacks.get(name, set())
                or (name in checked and ix < k)
                or box.IsOut(other)
            ):
                continue
            cut = BRepAlgoAPI_Common(body, shape)
            assert cut.IsDone(), (mark, name)
            props = GProp_GProps()
            BRepGProp.VolumeProperties_s(cut.Shape(), props)
            if props.Mass() > 1e-4:  # cubic millimetres
                clashes.append((mark, name, props.Mass()))
    assert not clashes, clashes[:8]
