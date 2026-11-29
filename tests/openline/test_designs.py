"""openline.catalog, behind ``openline.conductors``, ``openline.structures`` and
``openline.hardware``: every design of a class, every design known by a word, each once, in
its collection's order; a module per class at its type's own path; a design by its reference;
and the data sheet a design prints."""

import re

import pytest

from openline import catalog
from openline.catalog.conductors.astm import b231, b856
from openline.catalog.conductors.astm.b232 import DRAKE
from openline.catalog.conductors.csa import c61089
from openline.catalog.hardware.yoke import Y2TT050S1800
from openline.catalog.structures.frame import TRICERATOPS
from openline.catalog.structures.tower import BRACHIOSAURUS
from openline.conductors import ACSR, ASTM, Conductor
from openline.conductors.astm import B231, B232, B779_AW
from openline.conductors.bs import BS_EN50182_AL3
from openline.conductors.iec import A1_Syz
from openline.hardware import DiscString, InsulatorString, Yoke
from openline.records import Design
from openline.structures import Frame, Structure, Tower


def test_of_gives_every_design_of_a_class_and_its_subclasses() -> None:
    assert all(DRAKE in catalog.of(cls) for cls in (B232, ACSR, ASTM, Conductor))


def test_of_gives_conductors_from_the_smallest_up() -> None:
    areas = [conductor.area for conductor in catalog.of(Conductor)]
    assert areas == sorted(areas)


def test_of_gives_structures_by_their_names() -> None:
    names = [structure.name for structure in catalog.of(Structure)]
    assert names == sorted(names)


def test_named_finds_every_design_known_by_a_word() -> None:  # ACSR, ACSS, CSA alike
    assert {DRAKE, b856.DRAKE, c61089.DRAKE} <= set(catalog.named("Drake", Conductor))


def test_named_finds_a_word_in_any_case() -> None:
    assert catalog.named("brachiosaurus", Structure) == (BRACHIOSAURUS,)


def test_named_finds_only_designs_known_by_the_word() -> None:
    assert all("Drake" in drake.code_words for drake in catalog.named("drake", Conductor))
    assert catalog.named("drake", Structure) == ()


def test_a_design_under_two_names_is_listed_once() -> None:  # Bitteroot, printed Bitterroot too
    assert b231.BITTERROOT is b231.BITTEROOT
    assert catalog.of(B231).count(b231.BITTEROOT) == 1


@pytest.mark.parametrize(
    ("cls", "path"),
    [
        (B232, "conductors.astm.b232"),
        (B779_AW, "conductors.astm.b779_aw"),
        (A1_Syz, "conductors.iec.a1_syz"),
        (BS_EN50182_AL3, "conductors.bs.bs_en50182_al3"),
        (Tower, "structures.tower"),
        (Frame, "structures.frame"),
        (DiscString, "hardware.disc_string"),
        (InsulatorString, "hardware.insulator_string"),
        (Yoke, "hardware.yoke"),
    ],
    ids=lambda value: getattr(value, "__name__", None),
)
def test_each_catalog_group_declares_its_kind(cls: type[Design], path: str) -> None:
    assert catalog.group(path).cls is cls


def test_all_catalog_keys_round_trip() -> None:
    for collection in ("conductors", "structures", "hardware"):
        for table in catalog.groups(collection):
            for name, design in table.entries.items():
                assert catalog.reference(design) == f"{table.key}.{name}"
                assert catalog.resolve(catalog.reference(design)) is design


def test_a_reference_names_its_design() -> None:
    assert catalog.resolve("conductors.astm.b232.DRAKE") is DRAKE


@pytest.mark.parametrize(
    "reference",
    ["DRAKE", "conductors.astm.b232.NOT_A_DESIGN", "conductors.astm.b232.__name__"],
    ids=["no module", "no such design", "not a design"],
)
def test_a_reference_to_no_design_is_refused(reference: str) -> None:
    with pytest.raises(ValueError, match=re.escape(reference)):
        catalog.resolve(reference)


def test_a_design_prints_its_title_then_its_values_labeled() -> None:
    title, *rows = str(DRAKE).splitlines()
    assert title == DRAKE.title
    assert ["core", str(DRAKE.core)] in [row.split(None, 1) for row in rows]


def test_a_design_prints_no_value_it_is_not_given() -> None:  # Triceratops gives no line angles
    labels = {row.split()[0] for row in str(TRICERATOPS).splitlines()[1:]}
    assert TRICERATOPS.line_angles == ()
    assert ("voltages" in labels, "line_angles" in labels) == (True, False)


def test_a_design_prints_a_record_it_holds_by_its_own_text() -> None:  # a yoke's bundle
    rows = [row.split(None, 1) for row in str(Y2TT050S1800).splitlines()[1:]]
    assert ["bundle", "2 conductors, 457.2 mm apart"] in rows
