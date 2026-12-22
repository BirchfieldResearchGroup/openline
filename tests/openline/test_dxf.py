"""Read the exported modelspace independently of OpenLine's selection and tessellation."""

from collections import Counter
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest
from ezdxf import units
from ezdxf.entities.polyline import Polyline
from ezdxf.filemanagement import readfile
from ezdxf.layouts.layout import Modelspace

from openline import drawing, geometry
from openline import units as u
from openline.catalog.structures.frame import TRICERATOPS
from openline.catalog.structures.tower import PATAGOTITAN
from openline.records import Missing
from openline.structures.geometry import Point


def modelspace(view: drawing.Scene, target: Path) -> Modelspace:
    view.save(target)
    doc = readfile(target)
    assert doc.dxfversion == "AC1032"
    assert doc.units == units.MM
    audit = doc.audit()
    assert not audit.errors
    assert not audit.fixes
    return doc.modelspace()


def mm(point: Point) -> tuple[float, float, float]:
    return point.across.to(u.mm), point.along.to(u.mm), point.height.to(u.mm)


def test_working_lines_are_independent_of_cut_steel(
    tower_scene: drawing.Scene, tmp_path: Path
) -> None:
    space = modelspace(tower_scene, tmp_path / "tower.DXF")
    assert Counter(e.dxftype() for e in space) == {"LINE": 580, "POLYLINE": 20, "POINT": 709}
    assert Counter(e.dxf.layer for e in space.query("POINT")) == {"Connections": 704, "Supports": 5}
    assert Counter(e.dxf.layer for e in space.query("POLYLINE")) == {
        "Conductors": 18,
        "ShieldWires": 2,
    }
    lines = {line.get_xdata("OPENLINE")[0].value: line for line in space.query("LINE")}
    assert lines.keys() == PATAGOTITAN.pieces.keys()
    assert lines["BO001"].dxf.layer == "BodyBracing_L180x180x15"
    for mark, piece in PATAGOTITAN.pieces.items():
        line = lines[mark]
        assert tuple(line.dxf.start) == pytest.approx(mm(piece.start))
        assert tuple(line.dxf.end) == pytest.approx(mm(piece.end))


def test_splice_uses_station_and_only_complete_datums(
    installed_span: geometry.Assembly, tmp_path: Path
) -> None:
    distance = installed_span.wires[0].span
    view = drawing.scene(installed_span).select(connection="J0001", station=distance)
    space = modelspace(view, tmp_path / "splice.dxf")
    assert len(space) == 3
    entities = {e.get_xdata("OPENLINE")[0].value: e for e in space}
    assert set(entities) == {"LE001", "LE002", "J0001"}
    for e in space:
        assert tuple(e.get_xdata("OPENLINE")[-1]) == (1040, distance.to(u.mm))
    x, y, z = mm(PATAGOTITAN.connections[0].point)
    assert tuple(entities["J0001"].dxf.location) == pytest.approx((x, y + distance.to(u.mm), z))
    x, y, z = mm(PATAGOTITAN.pieces["LE001"].start)
    assert tuple(entities["LE001"].dxf.start) == pytest.approx((x, y + distance.to(u.mm), z))
    one = modelspace(view.select(mark="LE001"), tmp_path / "leg.dxf")
    assert [e.dxftype() for e in one] == ["LINE"]
    target = tmp_path / "bolts.dxf"
    with pytest.raises(Missing, match="working line"):
        view.select(group="Bolts").save(target)
    assert not target.exists()


def test_one_point_per_accessory_with_or_without_solids(
    installed_span: geometry.Assembly, tmp_path: Path
) -> None:
    view = drawing.scene(installed_span).select(group="Accessories")
    space = modelspace(view, tmp_path / "accessories.dxf")
    assert len(space) == 21 + 8
    points = {e.get_xdata("OPENLINE")[0].value: e.dxf.location for e in space.query("POINT")}
    assert len(points) == len(space)
    for item in installed_span.items:
        if item.group == "Accessories":
            center = item.anchor or item.shape
            assert isinstance(center, Point)
            assert tuple(points[item.mark]) == pytest.approx(mm(center))


def test_wires_follow_analytic_span_and_keep_knots(
    installed_span: geometry.Assembly, tmp_path: Path
) -> None:
    wire = installed_span.wires[0]
    view = drawing.scene(installed_span, tolerance=u.mm(0.2)).select(mark=wire.mark)
    (polyline,) = modelspace(view, tmp_path / "wire.dxf")
    assert isinstance(polyline, Polyline)
    assert polyline.is_3d_polyline
    assert [tuple(t) for t in polyline.get_xdata("OPENLINE")] == [
        (1000, wire.mark),
        (1000, wire.phase),
    ]
    points = list(polyline.points())
    assert tuple(points[0]) == pytest.approx(mm(wire.start))
    assert tuple(points[-1]) == pytest.approx(mm(wire.at(wire.span)))
    stations = {
        i.station.to(u.mm)
        for i in installed_span.items
        if i.phase == wire.phase and i.station is not None
    }
    for station in stations:
        assert min(abs(p.y - station) for p in points) < 1e-8
    for a, b in pairwise(points):
        mid = wire.at(u.mm((a.y + b.y) / 2))
        assert abs((a.z + b.z) / 2 - mid.height.to(u.mm)) <= 0.2


def test_schematic_edges_and_layer_names(tmp_path: Path) -> None:
    model = geometry.assemble(TRICERATOPS)
    beam = next(i for i in model.items if i.axis is not None)
    assert beam.axis is not None
    edge = replace(beam, mark="edge", shape=beam.axis, axis=None, group="a:b")
    items = (replace(beam, group="A/B"), edge)
    view = drawing.scene(replace(model, items=items))
    space = modelspace(view, tmp_path / "edges.dxf")
    assert [e.dxf.layer for e in space.query("LINE")] == ["A_B", "a_b_2"]
