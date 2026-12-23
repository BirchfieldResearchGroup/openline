"""Inspect binary structure, placements and relationships independently of the renderer."""

import json
import math
import struct
from collections import Counter
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from openline import catalog, drawing, geometry
from openline import units as u
from openline.catalog.structures.frame import TRICERATOPS
from openline.catalog.structures.pole import BURIOLESTES
from openline.catalog.structures.tower import PATAGOTITAN
from openline.drawing._scene._primitives import prism, revolve, sides, sweep
from openline.geometry._span import wire_path
from openline.records import Missing
from openline.structures import Structure
from openline.structures.schedule import Bolt, Owner, Tube

type Json = dict[str, Any]


def unpack(binary: bytes) -> Json:
    magic, version, length, size, kind = struct.unpack_from("<4sIII4s", binary)
    assert (magic, version, length, kind) == (b"glTF", 2, len(binary), b"JSON")
    assert size % 4 == 0
    data: Json = json.loads(binary[20 : 20 + size])
    count, kind = struct.unpack_from("<I4s", binary, 20 + size)
    assert kind == b"BIN\0"
    assert count == len(binary) - 28 - size
    assert data["buffers"] == [{"byteLength": count}]
    for view in data["bufferViews"]:
        assert view["byteOffset"] % 4 == 0
        assert view["byteOffset"] + view["byteLength"] <= count
    return data


def occurrences(data: Json) -> dict[int, Json]:
    return {i: n["extras"]["openline"] for i, n in enumerate(data["nodes"]) if "extras" in n}


def connections(data: Json) -> list[Json]:
    result: list[Json] = data["scenes"][0]["extras"]["openline"]["connections"]
    return result


def test_span_reuses_shapes_but_separates_stations(installed_span: geometry.Assembly) -> None:
    view = drawing.scene(installed_span)
    data = unpack(view.glb())
    nodes = data["nodes"]
    parts = occurrences(data)
    assert len(connections(data)) == 2 * len(PATAGOTITAN.connections)
    first: dict[str, list[int]] = {}
    for i, p in parts.items():
        if "station" not in p or p["group"] == "Accessories":
            continue
        node = nodes[i]
        ids = [node["mesh"]] if "mesh" in node else [nodes[k]["mesh"] for k in node["children"]]
        if p["station"] == 0:
            first[p["mark"]] = ids
        else:
            assert ids == first.pop(p["mark"])
    assert not first
    wire = installed_span.wires[0]
    assert wire.phase
    phase = unpack(view.select(phase=wire.phase, group="Conductors").glb())
    assert len(occurrences(phase)) == 6
    rods = unpack(view.select(phase=wire.phase, group="Armour").glb())
    assert len(occurrences(rods)) == 144
    near = view.select(connection="J0001", station=u.m(0))
    far = view.select(station=wire.span).select(connection="J0001")
    for scene, station in ((near, 0.0), (far, wire.span.si)):
        subset = unpack(scene.glb())
        assert len(occurrences(subset)) == 40
        assert {p["station"] for p in occurrences(subset).values()} == {station}
        assert {j["station"] for j in connections(subset)} == {station}
        (pivot,) = [j for j in connections(subset) if j["mark"] == "J0001"]
        assert pivot["point"][1] == pytest.approx(
            PATAGOTITAN.connections[0].point.along.si + station
        )


def test_analytic_wires_preserve_knots_and_meet_chord_budget(
    installed_span: geometry.Assembly,
) -> None:
    for wire in (installed_span.wires[0], installed_span.wires[-1]):
        shape = next(i.shape for i in installed_span.items if i.mark == wire.mark)
        assert isinstance(shape, Tube)
        path = wire_path(wire, shape, 0.00025)
        assert len(path) > len(shape.path)
        assert {p.along.si for p in shape.path} <= set(path[:, 1])
        for a, b in pairwise(path):
            along = (a[1] + b[1]) / 2 - wire.start.along.si
            error = (a[2] + b[2]) / 2 - wire.at(u.m(float(along))).height.si
            assert abs(error) <= 0.00025


def test_all_spatial_catalog_entries_export() -> None:
    for structure in catalog.of(Structure):
        model = geometry.assemble(structure)
        expected = {i.mark for i in model.items if i.face is None}
        if not expected:
            with pytest.raises(Missing, match="spatial"):
                drawing.scene(model)
        else:
            data = unpack(drawing.scene(model).glb())
            assert {p["mark"] for p in occurrences(data).values()} == expected


def test_all_fasteners_and_connections_retain_identity(tower_scene: drawing.Scene) -> None:
    data = unpack(tower_scene.glb())
    nodes = data["nodes"]
    assert nodes[0]["rotation"] == pytest.approx([-math.sqrt(0.5), 0, 0, math.sqrt(0.5)])
    parts = occurrences(data)
    assert len(parts) == len(set(p["mark"] for p in parts.values()))
    for k, part in parts.items():
        if part["mark"] in PATAGOTITAN.components:
            count = len(PATAGOTITAN.components[part["mark"]].shapes)
            assert len(nodes[k].get("children", ())) == (count if count > 1 else 0)
    bolts = {k for k, p in parts.items() if p["name"] == "bolt"}
    assert len(bolts) == 2912
    assert len({nodes[n]["mesh"] for k in bolts for n in nodes[k]["children"]}) <= 20
    assert {parts[k]["material"] for k in bolts} == {"FrameSteel"}
    assert {round(parts[k]["pitch"] * 1000, 2) for k in bolts} == {
        round(s.pitch.si * 1000, 2)
        for c in PATAGOTITAN.components.values()
        for s in c.shapes
        if isinstance(s, Bolt) and s.pitch is not None
    }
    for k in bolts:
        grip, _head, _nut, _tip = nodes[k]["children"]
        matrix = np.array(nodes[grip]["matrix"]).reshape(4, 4).T
        assert np.linalg.norm(matrix[:3, 2]) == pytest.approx(parts[k]["grip"])
        assert np.linalg.norm(matrix[:3, 0]) * 2 == pytest.approx(parts[k]["diameter"])
    joints = connections(data)
    assert len(joints) == 704
    stays = [v for v in parts.values() if v["name"] == "insulated stay"]
    assert len(stays) == 12
    assert all(x["terminals"] == pytest.approx(2.09) for x in stays)
    assert all(x["core"]["diameter"] == pytest.approx(0.210) for x in stays)
    assert all(x["core"]["thickness"] == pytest.approx(0.020) for x in stays)
    assert sum(len(i.get("welds", ())) for j in joints for i in j["members"]) == 6208
    assert all(v["stiffness"] == 2e6 for v in stays)
    assert {v["anchor"] for v in stays} <= {j["mark"] for j in joints}
    assert {j["mark"] for j in joints} == {j.mark for j in PATAGOTITAN.connections}
    assert not any(j.get("partial") for j in joints)
    assert Counter(b for j in joints for g in j["boltGroups"] for b in g["bolts"]) == Counter(bolts)
    for joint in joints:
        for end in joint["members"]:
            assert parts[end["node"]]["mark"] in PATAGOTITAN.pieces
            if end["at"] != "through":
                assert end["legs"] == 2
        for plate in joint["parts"]:
            assert parts[plate]["mark"] in PATAGOTITAN.components


def test_selection_intersects_without_mutating_or_dangling_links(
    tower_scene: drawing.Scene,
) -> None:
    data = unpack(tower_scene.select(connection="J0001").glb())
    parts = occurrences(data)
    assert len(parts) == 40
    (joint,) = [j for j in connections(data) if not j.get("partial")]
    assert joint["mark"] == "J0001"
    assert [parts[e["node"]]["mark"] for e in joint["members"]] == ["LE001", "LE002"]
    assert len(joint["parts"]) == 6
    for end in joint["members"]:
        tube = parts[end["reinforcement"]]
        assert tube["diameter"] == pytest.approx(0.355)
        assert tube["thickness"] == pytest.approx(0.014)
        assert tube["mark"] == f"tube-J0001-{parts[end['node']]['mark']}"
    for j in connections(data):
        assert all(e["node"] in parts for e in j["members"])
        assert set(j["parts"]) <= parts.keys()
        for group in j["boltGroups"]:
            assert set(group["members"] + group["parts"] + group["bolts"]) <= parts.keys()
    selected = tower_scene.select(connection="J0001").select(group="Bolts")
    assert len(occurrences(unpack(selected.glb()))) == 32
    with pytest.raises(Missing):
        selected.select(mark="LE001")
    assert len(occurrences(unpack(tower_scene.select(group="Bolts").glb()))) == 2912
    assert (
        tower_scene.select(mark="BR001").glb()
        == drawing.scene(PATAGOTITAN).select(mark="BR001").glb()
    )
    attached = {
        j.mark for j in PATAGOTITAN.connections if any(i.member == "BR001" for i in j.members)
    }
    assert len(attached) == 34
    assert {
        j["mark"] for j in connections(unpack(tower_scene.select(mark="BR001").glb()))
    } == attached


def test_supplied_material_and_owners_reach_the_assembly() -> None:
    model = geometry.assemble(PATAGOTITAN)
    for item in model.items:
        if item.mark in PATAGOTITAN.components:
            component = PATAGOTITAN.components[item.mark]
            assert item.material is component.material
            assert item.owner is component.owner
        if item.mark in PATAGOTITAN.pieces:
            assert item.owner is Owner.TOWER
            assert item.material is not None


def test_save_writes_the_selected_glb(tower_scene: drawing.Scene, tmp_path: Path) -> None:
    part = tower_scene.select(mark="LE001")
    target = tmp_path / "leg.glb"
    part.save(target)
    assert target.read_bytes() == part.glb()
    assert [p["mark"] for p in occurrences(unpack(part.glb())).values()] == ["LE001"]


@pytest.mark.parametrize("suffix", [".html", ".obj", ""])
def test_save_rejects_unsupported_formats(
    tower_scene: drawing.Scene, tmp_path: Path, suffix: str
) -> None:
    target = tmp_path / f"tower{suffix}"
    with pytest.raises(ValueError, match="extension"):
        tower_scene.save(target)
    assert not target.exists()


def test_incomplete_or_invalid_scene() -> None:
    with pytest.raises(Missing, match="spatial"):
        drawing.scene(BURIOLESTES)
    with pytest.raises(ValueError, match="already"):
        drawing.scene(geometry.assemble(TRICERATOPS), temperature=u.celsius(25))
    for value in (0.0, -1.0, math.inf, math.nan):
        with pytest.raises(ValueError, match="tolerance"):
            drawing.scene(TRICERATOPS, tolerance=u.mm(value))


def test_a_reentrant_profile_has_outward_faces_and_no_collapsed_triangles() -> None:
    # A disc with a recessed underside and an overhanging rim.
    profile = np.array([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)])
    mesh = revolve(profile, 32)
    assert mesh.triangles is not None
    assert mesh.normals is not None
    a, b, c = mesh.points[mesh.triangles].transpose(1, 0, 2)
    cross = np.cross(b - a, c - a)
    assert np.all((cross * mesh.normals[mesh.triangles[:, 0]]).sum(axis=1) > 0)
    assert len(mesh.triangles) == 32 * (2 * (len(profile) - 2))
    # Volume of the regular 32-gon section times the signed meridian integral.
    area = 16 * math.sin(math.tau / 32)
    assert (cross * a).sum() / 6 == pytest.approx(area * (1 - 7 / 3 + 8))


@pytest.mark.parametrize("reverse", [False, True])
def test_angles_have_closed_nonoverlapping_caps_and_outward_faces(reverse: bool) -> None:
    profile = np.array(
        [
            [0.0, 0.0, 0.0],
            [4.0, 0.0, 0.0],
            [4.0, 1.0, 0.0],
            [1.0, 1.0, 0.0],
            [1.0, 4.0, 0.0],
            [0.0, 4.0, 0.0],
        ]
    )
    mesh = prism(profile[::-1] if reverse else profile, np.array([0.0, 0.0, 5.0]))
    assert mesh.triangles is not None
    assert mesh.normals is not None
    triangles = mesh.points[mesh.triangles]
    a, b, c = triangles.transpose(1, 0, 2)
    crosses = np.cross(b - a, c - a)
    assert np.all((crosses * mesh.normals[mesh.triangles[:, 0]]).sum(axis=1) > 0)
    assert np.linalg.norm(crosses[:8], axis=1).sum() / 2 == pytest.approx(14.0)
    assert (a * np.cross(b, c)).sum() / 6 == pytest.approx(35.0)


def test_sweeps_and_radial_error() -> None:
    for radius in (0.011, 0.4, 1.0):
        count = sides(radius, 0.0005)
        assert radius * (1 - math.cos(math.pi / count)) <= 0.0005
    path = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [-1.0, 0.0, 0.1], [0.0, -1.0, 0.0]])
    for closed in (False, True):
        mesh = sweep(path, np.array([0.07, 0.08, 0.09, 0.08]), 12, closed)
        assert mesh.normals is not None
        assert mesh.triangles is not None
        np.testing.assert_allclose(np.linalg.norm(mesh.normals, axis=1), 1.0)
        if closed:
            counts = Counter(
                tuple(sorted((a, b)))
                for t in mesh.triangles
                for a, b in zip(t, np.roll(t, 1), strict=True)
            )
            assert set(counts.values()) == {2}
        else:
            assert len(mesh.points) == 72
