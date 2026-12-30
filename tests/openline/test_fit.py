"""Independent solid checks against neighboring parts, using the STEP kernel."""

from collections import defaultdict

import numpy as np
import pytest
from OCP.Bnd import Bnd_Box, Bnd_OBB
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopoDS import TopoDS_Shape

from openline import geometry
from openline.catalog.structures.tower import PATAGOTITAN
from openline.geometry.brep import place
from openline.structures.attachments import Stay

type Solids = list[tuple[str, TopoDS_Shape, Bnd_Box]]


@pytest.fixture(scope="module")
def solids() -> Solids:
    """Build the installed CAD bodies once for both independent fit checks."""
    tower = PATAGOTITAN
    parts = []
    for item in geometry.assemble(tower).items:
        if item.mark not in tower.components and item.mark not in tower.pieces:
            continue
        placed = place(item)
        solid = placed.build().Moved(placed.location)
        box = Bnd_Box()
        BRepBndLib.Add_s(solid, box)
        parts.append((item.mark, solid, box))
    return parts


def _overlap(first: TopoDS_Shape, second: TopoDS_Shape) -> float:
    """Common volume in cubic millimetres."""
    cut = BRepAlgoAPI_Common(first, second)
    assert cut.IsDone()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(cut.Shape(), props)
    return abs(float(props.Mass()))


def test_fasteners_and_cleats_clear_neighboring_parts(solids: Solids) -> None:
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
    for key, solid, box in solids:
        if key not in marks and key not in stacks:
            continue
        bounds.append((*box.CornerMin().Coord(), *box.CornerMax().Coord()))
        oriented = Bnd_OBB()
        BRepBndLib.AddOBB_s(solid, oriented)
        parts.append((key, solid, oriented))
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
            if (volume := _overlap(body, shape)) > 1e-4:
                clashes.append((mark, name, volume))
    assert not clashes, clashes[:8]


def test_stay_envelopes_clear_framing_and_live_hardware(solids: Solids) -> None:
    """Check all stays for interference and contact at both bearing faces."""
    tower = PATAGOTITAN
    stays = {k: c for k, c in tower.components.items() if isinstance(c.attachment, Stay)}
    assert {mark for mark, _, _ in solids if mark in stays} == stays.keys()
    anchors = {j.mark: {i.member for i in j.members} for j in tower.connections}
    seats: dict[str, set[str]] = defaultdict(set)
    for i, (mark, body, bounds) in enumerate(solids):
        if mark not in stays:
            continue
        stay = stays[mark]
        assert isinstance(stay.attachment, Stay)
        for j, (other, part, box) in enumerate(solids):
            if mark == other or (other in stays and j < i) or bounds.IsOut(box):
                continue
            assert _overlap(body, part) < 1e-4, (mark, other)
            if other in anchors[stay.attachment.joint]:
                end = "bridge"
            elif (
                (plate := tower.components.get(other))
                and plate.support == stay.support
                and plate.name == "V-yoke plate"
            ):
                end = "yoke"
            else:
                continue
            gap = BRepExtrema_DistShapeShape(body, part)
            assert gap.IsDone()
            if gap.Value() < 1e-5:
                seats[mark].add(end)
    for mark in stays:
        assert seats[mark] == {"bridge", "yoke"}, (mark, seats[mark])


def test_hidden_lines_and_section_of_stay_are_in_millimetres() -> None:
    from openline import drawing
    from openline import units as u

    detail = drawing.scene(PATAGOTITAN, tolerance=u.mm(0.25)).select(mark="stay-B-1")
    view = detail.project("front", cut=u.mm(-350))
    assert view.visible
    assert view.hidden
    assert view.section
    assert max(y for line in view.visible for _, y in line) == pytest.approx(39400, abs=0.25)
    points = np.array([p for line in view.section for p in line])
    assert points[:, 0].min() < -100
    with pytest.raises(ValueError, match="finite"):
        detail.project("front", cut=u.m(float("nan")))
