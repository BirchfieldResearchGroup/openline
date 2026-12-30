"""Physical inventory, shared solid geometry and still-air distances."""

from collections import Counter
from dataclasses import replace

import pytest

from openline import drawing, geometry
from openline import units as u
from openline.catalog.structures.tower import PATAGOTITAN
from openline.hardware import Armour, Clamp, Damper, Ring
from openline.records import Missing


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


def test_specified_mass_is_per_mark() -> None:
    components = PATAGOTITAN.components
    assert components["clamp-1"].mass == u.kg(5)
    disc = components["disc-1"]
    assert len(disc.shapes) == 3
    assert disc.mass == u.kg(8.5)
    with pytest.raises(ValueError, match="mass"):
        replace(disc, mass=u.kg(0))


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
    pair = geometry.separation(PATAGOTITAN, (live,), (steel,))
    assert (pair.first, pair.second) == (live, steel)
    assert pair.gap.si == pytest.approx(found.gap.si)
    assert pair.first_point.distance(pair.second_point) == pytest.approx(pair.gap.si)


def test_distance_queries_require_known_distinct_solids() -> None:
    with pytest.raises(Missing, match="live solids"):
        geometry.strike(PATAGOTITAN, "unused")
    with pytest.raises(Missing, match="unused"):
        geometry.separation(PATAGOTITAN, ("unused",), ("LE001",))
    with pytest.raises(ValueError, match="disjoint"):
        geometry.separation(PATAGOTITAN, ("LE001",), ("LE001",))
