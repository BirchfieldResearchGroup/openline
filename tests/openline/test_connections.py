"""Physical item identity, connection participants and explicitly drilled holes."""

from dataclasses import replace

import pytest

from openline.catalog.structures.tower import PATAGOTITAN
from openline.structures.components import Component, Owner
from openline.structures.connections import BoltGroup, Connection, Hole, Incidence, Inventory
from openline.structures.geometry import Point
from openline.structures.solids import Bolt, Prism
from openline.units import mm

# These fixtures replace the entire joint schedule, including the wire mounts.
FRAME = replace(
    PATAGOTITAN, supports=tuple(replace(s, joints=()) for s in PATAGOTITAN.supports), mountings=()
)


def point(x: int, y: int, z: int) -> Point:
    return Point(mm(x), mm(y), mm(z))


def hardware() -> tuple[Component, Component]:
    corners = (-25, -25), (-25, 25), (25, 25), (25, -25)
    plate = Prism(*(tuple(point(x, y, z) for x, y in corners) for z in (0, 10)))
    bolt = Bolt(point(0, 0, -10), point(0, 0, 10), diameter=mm(16))
    return (
        Component(mark="P", group="Clips", name="clip plate", shapes=(plate,)),
        Component(mark="B", group="Bolts", name="fastener", shapes=(bolt,)),
    )


def clip() -> Connection:
    return Connection(
        mark="J",
        name="clip",
        point=point(0, 0, 0),
        members=(Incidence("BO001", "end"),),
        parts=("P",),
        bolt_groups=(BoltGroup(bolts=("B",), members=("BO001",), parts=("P",)),),
        holes=(
            Hole(point(0, 0, 10), point(0, 0, 0), part="P", diameter=mm(18), bolt="B"),
            Hole(point(0, 0, -10), point(0, 0, 0), part="BO001", diameter=mm(18), bolt="B"),
        ),
    )


def test_user_inventory_and_holes_resolve_to_one_physical_item_each() -> None:
    joint = clip()
    plate, bolt = hardware()
    inventory = Inventory(components=(plate, bolt), connections=(joint,))
    tower = replace(FRAME, inventory=inventory)
    assert tower.connections == (joint,)
    assert tower.components["P"] is plate
    assert tower.components["B"] is bolt
    assert tuple(tower.components.values()) == (plate, bolt)
    assert "2 components, 1 connection" in str(tower)
    assert not replace(tower, inventory=None).components
    with pytest.raises(ValueError, match="participate"):
        joint.offset(tower.schedules[0].pieces[0])


def test_validate_member_marks_and_ownership_even_when_loaded_lazily() -> None:
    plate, _ = hardware()
    with pytest.raises(ValueError, match="support"):
        replace(plate, owner=Owner.YOKE)
    for owner in (Owner.STRING, Owner.YOKE, Owner.SPACER):
        with pytest.raises(ValueError, match="phase support"):
            replace(
                FRAME,
                inventory=Inventory(components=(replace(plate, owner=owner, support=0),)),
            )
    with pytest.raises(ValueError, match="support index"):
        replace(plate, support=-1)
    with pytest.raises(ValueError, match="piece marks"):
        replace(FRAME, inventory=Inventory(components=(replace(plate, mark="LE001"),)))
    alternate = replace(clip(), members=(Incidence("NEW", "end"),), bolt_groups=(), holes=())
    with pytest.raises(ValueError, match="unknown piece"):
        replace(FRAME, inventory=Inventory(components=hardware(), connections=(alternate,)))

    def load(structure: object, height: object) -> Inventory:
        return Inventory(components=(replace(plate, support=5),))

    tower = replace(FRAME, inventory=load)
    with pytest.raises(ValueError, match="unknown support"):
        _ = tower.components


def test_invalid_part_and_fastener_references() -> None:
    plate, bolt = hardware()
    joint = clip()
    with pytest.raises(ValueError, match="component marks"):
        Inventory(components=(plate, plate))
    with pytest.raises(ValueError, match="connection marks"):
        Inventory(components=(plate, bolt), connections=(joint, joint))
    with pytest.raises(ValueError, match="multiple connections"):
        Inventory(components=(plate, bolt), connections=(joint, replace(joint, mark="J2")))
    with pytest.raises(ValueError, match="unknown component"):
        Inventory(components=(plate,), connections=(joint,))
    with pytest.raises(ValueError, match="bolt assignment"):
        Inventory(
            components=(plate, bolt),
            connections=(replace(joint, parts=("B",), bolt_groups=(), holes=()),),
        )
    with pytest.raises(ValueError, match="distinct marks"):
        replace(joint, parts=("BO001",))
    with pytest.raises(ValueError, match="at least two"):
        replace(joint, members=())
    with pytest.raises(ValueError, match="bolt group needs"):
        BoltGroup(bolts=("B",))
    with pytest.raises(ValueError, match="distinct marks"):
        replace(joint, bolt_groups=joint.bolt_groups * 2)
    with pytest.raises(ValueError, match="own connection"):
        replace(joint, bolt_groups=(BoltGroup(bolts=("B",), parts=("unknown",)),))
    with pytest.raises(ValueError, match="assigned bolt group"):
        replace(joint, bolt_groups=(BoltGroup(bolts=("B",), parts=("P",)),))


def test_holes_must_belong_to_the_connection_and_fit_any_assigned_bolt() -> None:
    joint = clip()
    hole = joint.holes[0]
    with pytest.raises(ValueError, match="hole diameter"):
        replace(hole, diameter=mm(0))
    with pytest.raises(ValueError, match="duplicate hole"):
        replace(joint, holes=(hole, replace(hole, start=hole.end, end=hole.start)))
    with pytest.raises(ValueError, match="own connection"):
        replace(joint, holes=(replace(hole, part="other"),))
    with pytest.raises(ValueError, match="own connection"):
        replace(joint, holes=(replace(hole, bolt="other"),))
    for invalid in (
        replace(hole, diameter=mm(15)),
        replace(hole, start=point(0, 0, 11)),
        replace(hole, end=point(0, 1, 0)),
    ):
        with pytest.raises(ValueError, match="does not fit"):
            Inventory(components=hardware(), connections=(replace(joint, holes=(invalid,)),))
    # A bore can be explicitly vacant.
    reported = replace(joint, holes=(replace(hole, bolt=None),), bolt_groups=())
    Inventory(components=hardware(), connections=(reported,))
