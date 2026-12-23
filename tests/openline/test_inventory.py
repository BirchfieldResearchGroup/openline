"""Physical inventory, shared solid geometry and still-air distances."""

from collections import Counter
from dataclasses import replace

import pytest
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from openline import drawing, geometry, mechanical
from openline import units as u
from openline.catalog.structures.tower import PATAGOTITAN
from openline.geometry._brep import place
from openline.hardware import Armour, Clamp, Damper, Ring
from openline.materials import Concrete, Steel
from openline.records import Missing
from openline.structures.connections import Inventory


def test_marked_fittings_keep_engineering_properties(tower_scene: drawing.Scene) -> None:
    fittings = [
        part.fitting for part in PATAGOTITAN.components.values() if part.fitting is not None
    ]
    assert Counter(type(f) for f in fittings) == {Clamp: 20, Ring: 12, Armour: 216, Damper: 32}
    rings = [f for f in fittings if isinstance(f, Ring)]
    assert {r.tube_diameter for r in rings} == {u.mm(60), u.mm(56)}
    assert {r.purpose for r in rings} == {"grading", "shielding"}
    armour = next(a for a in fittings if isinstance(a, Armour))
    assert armour.diameter == u.mm(27)
    assert armour.rod_diameter == u.mm(8.6)
    assert tower_scene.select(fitting=Clamp, phase="B").glb()
    with pytest.raises(Missing):
        tower_scene.select(fitting=Ring, mark="bolt-1")
    with pytest.raises(ValueError, match="rod diameter"):
        replace(armour, rod_diameter=u.mm(-1))


@pytest.fixture(scope="module")
def bill() -> mechanical.Takeoff:
    return mechanical.takeoff(PATAGOTITAN)


def test_a_purchased_mass_covers_all_solids_of_one_mark() -> None:
    bolt = PATAGOTITAN.components["bolt-1"]
    assert len(bolt.shapes) > 1
    purchased = replace(bolt, mass=u.kg(0.53))
    tower = replace(
        PATAGOTITAN, supports=(), mountings=(), inventory=Inventory(components=(purchased,))
    )
    bill = mechanical.takeoff(tower, densities={Steel: u.kg_per_m3(7800)})
    assert bill.select(group=bolt.group).mass == purchased.mass
    with pytest.raises(ValueError, match="mass"):
        replace(bolt, mass=u.kg(0))


def test_takeoff_does_not_treat_unknowns_as_zero(bill: mechanical.Takeoff) -> None:
    t = PATAGOTITAN
    assert len(bill.items) == len({i.mark for i in bill.items}) == len(t.pieces) + len(t.components)
    assert not bill.unresolved
    assert t.components["clamp-1"].mass == u.kg(5)
    assert t.components["disc-1"].mass == u.kg(8.5)
    unknown = replace(t.components["disc-1"], mass=None)
    without_mass = mechanical.takeoff(
        replace(
            t,
            inventory=Inventory(
                components=tuple(
                    unknown if i.mark == unknown.mark else i for i in t.components.values()
                ),
                connections=t.connections,
            ),
        )
    )
    assert without_mass.unresolved == ("disc-1",)
    with pytest.raises(Missing, match="1"):
        _ = without_mass.mass
    steel = bill.select(material=Steel)
    assert len(steel.items) == 5307
    assert steel.mass.si == pytest.approx(steel.volume.si * 7850)
    members = {i.mark: i for i in steel.items if i.mark in t.pieces}
    assert members.keys() == t.pieces.keys()
    for schedule in t.schedules:
        for piece in schedule.pieces:
            mass = members[piece.mark].mass
            assert mass is not None
            assert mass.si == pytest.approx(piece.mass(schedule.density).si, rel=1e-9)
    assert sum(i.mass.si for i in members.values() if i.mass is not None) == pytest.approx(
        sum(schedule.mass.si for schedule in t.schedules), rel=1e-10
    )
    assert len(steel.select(group="Bolts").items) == 2912
    concrete = bill.select(material=Concrete)
    assert concrete.mass.si == pytest.approx(concrete.volume.si * 2400)
    material = t.components["drilled-pier-1"].material
    assert material is not None
    supplied = mechanical.takeoff(t, densities={material: u.kg_per_m3(2420)})
    piers = supplied.select(material=Concrete)
    assert len(piers.items) == 4
    assert piers.mass.si == pytest.approx(piers.volume.si * 2420)
    assert supplied.known_mass.si == pytest.approx(bill.mass.si - concrete.mass.si + piers.mass.si)
    with pytest.raises(ValueError, match="densities"):
        mechanical.takeoff(t, densities={Concrete: u.kg_per_m3(-1)})


def test_quantities_match_the_cad_solids(bill: mechanical.Takeoff) -> None:
    selected = {
        "LE001",
        "tube-J0001-LE001",
        "stay-A-1",
        "BO001",
        "grading-ring-1",
        "armour-rod-1",
        "step-bolt-1",
        "clamp-1",
        "bolt-1",
        "disc-1",
    }
    volumes = dict.fromkeys(selected, 0.0)
    for item in geometry.assemble(PATAGOTITAN).items:
        if item.mark in selected:
            props = GProp_GProps()
            body = place(item).build()
            BRepGProp.VolumePropertiesGK_s(body, props, 1e-9, IsUseSpan=True)
            volumes[item.mark] += props.Mass() * 1e-9
    for row in bill.items:
        if row.mark in volumes:
            assert row.volume.si == pytest.approx(volumes.pop(row.mark), rel=1e-8)
    assert not volumes


@pytest.mark.parametrize(
    ("phase", "gap", "live", "steel"),
    [
        ("A", 5.145218, "grading-ring-2", "FO077"),
        ("B", 5.237232, "grading-ring-4", "FO128"),
        ("C", 5.145218, "grading-ring-5", "FO141"),
    ],
)
def test_strike_witnesses(phase: str, gap: float, live: str, steel: str) -> None:
    found = geometry.strike(PATAGOTITAN, phase)
    assert found.live == live
    assert found.steel == steel
    assert found.gap.si == pytest.approx(gap, abs=1e-5)
    assert found.live_point.distance(found.steel_point) == pytest.approx(found.gap.si)


def test_strike_requires_identified_live_solids() -> None:
    with pytest.raises(Missing, match="live solids"):
        geometry.strike(PATAGOTITAN, "unused")
