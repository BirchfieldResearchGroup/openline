"""Inspect assembly labels and boundary representations after STEP reimport."""

import math
from itertools import pairwise
from pathlib import Path

import pytest
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.collections import Sequence_TDF_Label
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.STEPCAFControl import STEPCAFControl_Controller, STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.XCAFDoc import XCAFDoc_ColorSurf, XCAFDoc_DocumentTool, XCAFDoc_ShapeTool

from openline import drawing, geometry
from openline import units as u
from openline.catalog.structures.tower import PATAGOTITAN
from openline.structures.geometry import Point
from openline.structures.solids import Bolt, Prism, Revolution


def read(view: drawing.Scene, path: Path) -> TDocStd_Document:
    STEPCAFControl_Controller.Init_s()
    schema = Interface_Static.CVal_s("write.step.schema")
    view.save(path)
    assert Interface_Static.CVal_s("write.step.schema") == schema
    data = path.read_bytes()
    assert b"AP242_MANAGED_MODEL_BASED_3D_ENGINEERING" in data[:1024]
    assert b"SI_UNIT(.MILLI.,.METRE.)" in data
    assert b"TESSELLATED" not in data
    reader = STEPCAFControl_Reader()
    assert reader.ReadFile(str(path)) == IFSelect_RetDone
    doc = TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
    assert reader.Transfer(doc)
    return doc


def root(doc: TDocStd_Document) -> TDF_Label:
    roots = Sequence_TDF_Label()
    XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()).GetFreeShapes(roots)
    assert roots.Length() == 1
    return roots.Value(1)


def name(label: TDF_Label) -> str:
    attr = TDataStd_Name()
    assert label.FindAttribute(TDataStd_Name.GetID_s(), attr)
    return str(attr.Get().ToExtString())


def definition(label: TDF_Label) -> TDF_Label:
    result = TDF_Label()
    return result if XCAFDoc_ShapeTool.GetReferredShape_s(label, result) else label


def components(label: TDF_Label) -> dict[str, TDF_Label]:
    labels = Sequence_TDF_Label()
    XCAFDoc_ShapeTool.GetComponents_s(definition(label), labels)
    result = {name(labels.Value(i)): labels.Value(i) for i in range(1, labels.Length() + 1)}
    assert len(result) == labels.Length()
    return result


def volumes(doc: TDocStd_Document) -> list[float]:
    shape = XCAFDoc_ShapeTool.GetShape_s(root(doc))
    assert BRepCheck_Analyzer(shape).IsValid()
    solids = TopExp_Explorer(shape, TopAbs_SOLID)
    result = []
    while solids.More():
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(solids.Current(), props)
        assert props.Mass() > 0
        result.append(props.Mass())
        solids.Next()
    return result


def test_splice_components_and_shared_fasteners(tower_scene: drawing.Scene, tmp_path: Path) -> None:
    doc = read(tower_scene.select(connection="J0001"), tmp_path / "splice.stp")
    assert name(root(doc)) == PATAGOTITAN.name
    groups = components(root(doc))
    assert {k: len(components(v)) for k, v in groups.items()} == {
        "Legs": 2,
        "Gussets": 4,
        "Reinforcement": 2,
        "Bolts": 32,
    }
    bolts = components(groups["Bolts"])
    first = definition(components(bolts["bolt-1"])["bolt-1/1"])
    assert first.IsEqual(definition(components(bolts["bolt-2"])["bolt-2/1"]))
    colors = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    assert colors.IsSet(first, XCAFDoc_ColorSurf)
    bolt = next(i.shape for i in geometry.assemble(PATAGOTITAN).items if i.mark == "bolt-1")
    assert isinstance(bolt, Bolt)
    expected = math.pi * (bolt.diameter.to(u.mm) / 2) ** 2 * bolt.grip.to(u.mm)
    masses = volumes(doc)
    assert len(masses) == 8 + 32 * 4
    assert sum(v == pytest.approx(expected) for v in masses) == 32


def test_cut_section_and_installed_occurrences(
    installed_span: geometry.Assembly, tmp_path: Path
) -> None:
    scene = drawing.scene(installed_span).select(mark="BO001")
    doc = read(scene, tmp_path / "brace.STEP")
    stations = components(root(doc))
    assert set(stations) == {"Structure at 0 m", "Structure at 426.72 m"}
    braces = [components(components(s)["BodyBracing"])["BO001"] for s in stations.values()]
    assert definition(braces[0]).IsEqual(definition(braces[1]))
    piece = PATAGOTITAN.pieces["BO001"]
    expected = piece.section.area.si * piece.cut.si * 1e9
    bores = [h for j in PATAGOTITAN.connections for h in j.holes if h.part == piece.mark]
    assert bores
    deduction = sum(
        math.pi * (h.diameter.to(u.mm) / 2) ** 2 * h.start.distance(h.end) * 1000 for h in bores
    )
    assert volumes(doc) == pytest.approx([expected - deduction] * 2)
    bounds = Bnd_Box()
    BRepBndLib.AddOptimal_s(XCAFDoc_ShapeTool.GetShape_s(root(doc)), bounds, False, False)
    assert isinstance(piece.solid, Prism)
    corners = (*piece.solid.first, *piece.solid.last)
    assert bounds.CornerMin().Y() == pytest.approx(min(p.along.to(u.mm) for p in corners))
    assert bounds.CornerMax().Y() == pytest.approx(
        max(p.along.to(u.mm) for p in corners) + installed_span.wires[0].span.to(u.mm)
    )


@pytest.mark.parametrize("mark", ["grading-ring-1", "armour-rod-1", "shield-clamp-1"])
def test_closed_helical_and_varying_sections(
    tower_scene: drawing.Scene, tmp_path: Path, mark: str
) -> None:
    doc = read(tower_scene.select(mark=mark), tmp_path / "tube.step")
    assert len(volumes(doc)) == 1


def test_revolved_disc_preserves_its_recesses(tower_scene: drawing.Scene, tmp_path: Path) -> None:
    disc = PATAGOTITAN.components["disc-1"]
    doc = read(tower_scene.select(mark=disc.mark), tmp_path / "disc.step")
    bodies = volumes(doc)
    assert len(bodies) == 3
    expected = []
    for shape in disc.shapes:
        assert isinstance(shape, Revolution)
        # Signed frustum volumes subtract each recess along the meridian.
        volume = sum(
            math.pi * (b - a).si * (r.si**2 + r.si * s.si + s.si**2) / 3
            for (r, a), (s, b) in pairwise(shape.profile)
        )
        expected.append(volume)
    assert sorted(v * 1e-9 for v in bodies) == pytest.approx(sorted(expected), rel=1e-8)


def test_multisolid_part_keeps_its_mark(tower_scene: drawing.Scene, tmp_path: Path) -> None:
    doc = read(tower_scene.select(mark="step-bolt-1"), tmp_path / "step.step")
    parts = components(components(root(doc))["StepBolts"])
    assert set(parts) == {"step-bolt-1"}
    assert len(components(parts["step-bolt-1"])) == len(volumes(doc)) == 4


def test_wire_uses_resolved_sag_and_radius(
    installed_span: geometry.Assembly, tmp_path: Path
) -> None:
    wire = installed_span.wires[0]
    doc = read(drawing.scene(installed_span).select(mark=wire.mark), tmp_path / "wire.step")
    assert len(volumes(doc)) == 1
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(XCAFDoc_ShapeTool.GetShape_s(root(doc)), box, False, False)
    bottom = (wire.start.height - wire.sag - wire.radius).to(u.mm)
    assert box.CornerMin().Z() == pytest.approx(bottom, abs=0.5)
    assert box.CornerMax().X() - box.CornerMin().X() == pytest.approx(2 * wire.radius.to(u.mm))


def test_invalid_solid_identifies_mark_and_preserves_file(tmp_path: Path) -> None:
    first = tuple(
        Point(u.m(x), u.m(y), u.m(z)) for x, y, z in [(0, 0, 0), (1, 0, 0), (1, 1, 0.1), (0, 1, 0)]
    )
    warped = Prism(first, tuple(p.raised(u.m(1)) for p in first))
    item = geometry.Item(mark="P42", group="Plates", name="plate", shape=warped)
    scene = drawing.scene(
        geometry.Assembly(design=PATAGOTITAN, structure=PATAGOTITAN, items=(item,))
    )
    target = tmp_path / "plate.step"
    target.write_bytes(b"original")
    with pytest.raises(ValueError, match=r"P42.*planar"):
        scene.save(target)
    assert target.read_bytes() == b"original"
