"""Connections follow the marks of the scheduled pieces and joint hardware."""

from dataclasses import replace

import pytest

from openline import structures
from openline.catalog.structures.tower import CAMARASAURUS, PATAGOTITAN
from openline.records import Missing
from openline.structures import Ground, Tower
from openline.structures.connections import Connection, Incidence, Inventory
from sources.openline.patagotitan.builder import _drawing


@pytest.fixture(scope="module")
def drawing() -> Tower[Ground]:
    """Read the original drawing before adding the supplementary connections."""
    return replace(
        PATAGOTITAN,
        supports=tuple(replace(s, joints=()) for s in PATAGOTITAN.supports),
        mountings=(),
        inventory=_drawing.inventory("patagotitan"),
    )


def test_unassigned_ends_are_distinct_from_isolated_members(drawing: Tower[Ground]) -> None:
    tower = drawing
    graph = structures.connectivity(tower)
    assert graph.unconnected == ("BO025", "BO026", "BO027", "BO028")
    assert len(graph.open_ends) == 76
    assert Incidence("LE002", "end") in graph.open_ends
    assert Incidence("LE002", "start") not in graph.open_ends
    assert graph.unattached == tuple(j.mark for j in tower.connections if j.name == "hanger")
    assert len(graph.unattached) == 6
    assert len(graph.groups) == 38
    marks = [mark for group in graph.groups for mark in group]
    assert len(marks) == len(tower.pieces)
    assert set(marks) == tower.pieces.keys()
    with pytest.raises(Missing, match="scheduled"):
        structures.connectivity(replace(CAMARASAURUS, inventory=None))


def test_only_shared_parts_link_joints_at_the_same_point(drawing: Tower[Ground]) -> None:
    tower = drawing
    plate, other = (tower.components[m] for m in tower.connections[0].parts[:2])
    joint = Connection(
        mark="A",
        name="joint",
        point=tower.connections[0].point,
        members=(Incidence("LE001", "end"),),
        parts=(plate.mark,),
    )
    second = replace(joint, mark="B", members=(Incidence("LE002", "through"),))
    inventory = Inventory(components=(plate, other), connections=(joint, second))
    joined = structures.connectivity(replace(tower, inventory=inventory))
    assert ("LE001", "LE002") in joined.groups
    assert "LE002" not in joined.unconnected
    assert Incidence("LE002", "end") in joined.open_ends
    assert Incidence("LE002", "start") in joined.open_ends
    apart = replace(inventory, connections=(joint, replace(second, parts=(other.mark,))))
    separate = structures.connectivity(replace(tower, inventory=apart))
    assert ("LE001",) in separate.groups
    assert ("LE002",) in separate.groups


def test_complete_drawing_has_one_group_and_no_missing_ends() -> None:
    graph = structures.connectivity(PATAGOTITAN)
    assert graph.groups == (tuple(PATAGOTITAN.pieces),)
    assert len(graph.groups[0]) == 580
    assert not graph.unconnected
    assert not graph.unattached
    assert not graph.open_ends


def test_gap_drawing_locates_unassigned_ends(drawing: Tower[Ground]) -> None:
    from xml.etree import ElementTree

    from openline.drawing import gaps

    svg = ElementTree.fromstring(gaps(drawing).svg())
    titles = [node.text for node in svg.findall(".//{*}circle/{*}title")]
    assert titles.count("LE002 end") == 2
    assert "LE002 start" not in titles


def test_endpoint_inventory_leaves_single_ends_open() -> None:
    first, second = tuple(PATAGOTITAN.pieces.values())[:2]
    second = replace(first, mark=second.mark)
    assert len(Inventory.at_ends([first, second]).connections) == 2
    assert not Inventory.at_ends([first]).connections
    (mount,) = Inventory.at_ends([first], terminals=[first.start]).connections
    assert mount.members == (Incidence(first.mark, "start"),)
    with pytest.raises(ValueError, match="endpoint"):
        Inventory.at_ends([first], terminals=[first.centroid(first.working_length / 2)])
    with pytest.raises(ValueError, match="duplicate"):
        Inventory.at_ends([first, first])
    with pytest.raises(ValueError, match="piece"):
        Inventory.at_ends([])


def test_spatial_truss_needs_no_sections_to_trace_its_working_ends() -> None:
    from openline import drawing
    from openline.catalog.structures.tower import BRACHIOSAURUS

    frame = replace(BRACHIOSAURUS, inventory=None)
    assert not frame.pieces
    graph = structures.connectivity(frame)
    assert len(graph.groups) == 1
    assert set(graph.groups[0]) == frame.working_lines.keys()
    assert "bar/1/1" in drawing.gaps(frame).svg()
