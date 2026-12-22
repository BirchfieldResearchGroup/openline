"""Connections follow the marks of the scheduled pieces and joint hardware."""

from dataclasses import replace

import pytest

from openline import mechanical
from openline import units as u
from openline.catalog.structures import _drawing
from openline.catalog.structures.tower import CAMARASAURUS, PATAGOTITAN
from openline.records import Missing
from openline.structures import Ground, Tower
from openline.structures.connections import Connection, Incidence, Inventory, Restraint
from openline.structures.schedule import AxialCapacity


@pytest.fixture(scope="module")
def drawing() -> Tower[Ground]:
    """The drawing alone has no proposed attachments or foundation restraints."""
    return replace(
        PATAGOTITAN,
        supports=tuple(replace(s, joints=()) for s in PATAGOTITAN.supports),
        mountings=(),
        assumptions=(),
        inventory=_drawing.inventory("patagotitan"),
    )


def test_unassigned_ends_are_distinct_from_isolated_members(drawing: Tower[Ground]) -> None:
    tower = drawing
    graph = mechanical.connectivity(tower)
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
        mechanical.connectivity(CAMARASAURUS)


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
    joined = mechanical.connectivity(replace(tower, inventory=inventory))
    assert ("LE001", "LE002") in joined.groups
    assert "LE002" not in joined.unconnected
    assert Incidence("LE002", "end") in joined.open_ends
    assert Incidence("LE002", "start") in joined.open_ends
    apart = replace(inventory, connections=(joint, replace(second, parts=(other.mark,))))
    separate = mechanical.connectivity(replace(tower, inventory=apart))
    assert ("LE001",) in separate.groups
    assert ("LE002",) in separate.groups


def test_a_load_needs_a_path_to_a_restraint_in_its_direction(drawing: Tower[Ground]) -> None:
    # Supply restraints and ratings for this test alone. The drawing gives neither.
    tower = drawing
    splice, base = tower.connections[:2]
    assert splice.name == "leg splice"
    assert base.name == "footing"
    assert base.restraint is None
    fixed = replace(base, restraint=Restraint(up=True))
    rating = AxialCapacity(tension=u.kn(20))
    end = replace(splice.members[0], capacity=rating)
    joint = replace(splice, members=(end, *splice.members[1:]))
    inventory = Inventory(components=tuple(tower.components.values()), connections=(joint, fixed))
    restrained = replace(tower, inventory=inventory)
    load = mechanical.Load(joint=splice.mark, up=u.kn(-2))
    case = mechanical.LoadCase(name="Vertical", loads=(load,))
    assert mechanical.connectivity(tower, case).unrestrained == (splice.mark,)
    graph = mechanical.connectivity(restrained, case)
    assert not graph.unrestrained
    assert Incidence(end.member, end.at) not in graph.open_ends
    assert joint.members[0].capacity == rating
    assert tower.pieces[end.member].capacity is None
    side = replace(load, along=u.kn(3))
    combined = mechanical.LoadCase(name="Combined", loads=(load, side))
    assert mechanical.connectivity(restrained, combined).unrestrained == (splice.mark,)
    with pytest.raises(ValueError, match="unknown joint"):
        mechanical.connectivity(restrained, replace(case, loads=(replace(load, joint="J0"),)))


def test_structural_inputs_have_explicit_directions_and_units() -> None:
    with pytest.raises(ValueError, match="direction"):
        Restraint()
    with pytest.raises(ValueError, match="finite"):
        mechanical.Load(joint="J1", up=u.kn(float("inf")))
    with pytest.raises(ValueError, match="forces"):
        mechanical.LoadCase(name="Empty", loads=())
    with pytest.raises(ValueError, match="limit"):
        AxialCapacity()
    with pytest.raises(ValueError, match="nonnegative"):
        AxialCapacity(compression=u.kn(-2))
