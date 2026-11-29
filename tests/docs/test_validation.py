"""The catalog against what each listing gives, within bounds: the validation the documentation
tabulates. Every listing's wires agree with its design's within 1%, every design is listed by
the names its listings print, each local copy of a document is the one pinned, and a document
with no public address is cited without a link.

Reported-resistance ampacity must agree within 2.5 A (half the published rounding step) or 1%.
Solar flux must agree within 0.05 W/ft².
"""

import hashlib
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from docutils import nodes

from openline import catalog
from openline.catalog.conductors.astm import b231, b232, b779
from openline.conductors import Conductor, Surface
from openline.conductors.astm import B779
from openline.units import celsius, w_per_ft2
from openline_sphinx import provenance, validation
from openline_sphinx.directives import citation
from openline_sphinx.listings import listings

type Comparisons = dict[str, list[validation.Comparison]]


@pytest.fixture(scope="module")
def found(sources: Path) -> validation.Compared:
    """Every calculated value beside its published one, by check, computed once."""
    return validation.comparisons(provenance.documents(sources))


@pytest.fixture(scope="module")
def comparisons(found: validation.Compared) -> Comparisons:
    return {check.label: compared for check, compared in found}


@pytest.mark.parametrize(
    ("conductor", "magnetic"),
    [  # IEEE 738-2023, 4.4.6.3
        (b232.DRAKE, False),  # 26/7: two layers of aluminum
        (b232.CARDINAL, True),  # 54/7: three
        (b232.TURKEY, True),  # 6/1: one
        (b232.BLUEBIRD, False),  # 84/19: four
        (b231.ARBUTUS, False),  # no steel core
    ],
    ids=lambda value: value.title if isinstance(value, Conductor) else None,
)
def test_a_steel_core_under_an_odd_number_of_aluminum_layers_is_left_out_of_ac_checks(
    conductor: Conductor, magnetic: bool
) -> None:
    assert validation._magnetized(conductor) is magnetic


def test_trapezoidal_layers_magnetize_a_core_as_rings_do() -> None:  # B779's tables' layers
    astray = [
        c.title
        for c in catalog.of(B779)
        if c.outer.layers is not None and validation._magnetized(c) != (c.outer.layers % 2 == 1)
    ]
    assert astray == []


def test_a_core_under_layers_no_document_gives_is_taken_as_magnetized() -> None:
    unlayered = replace(b779.DRAKE.outer, layers=None, outside_diameter=None)
    assert validation._magnetized(replace(b779.DRAKE, outer=unlayered))


def test_every_check_compares_some_listing(comparisons: Comparisons) -> None:
    assert all(comparisons.values())


@pytest.mark.parametrize("check", validation.CHECKS, ids=lambda check: check.label)
def test_most_come_within_their_bound(comparisons: Comparisons, check: validation.Check) -> None:
    assert validation.summary(comparisons[check.label]).percentile <= check.bound


def test_each_rating_from_reported_resistances_meets_its_own(comparisons: Comparisons) -> None:
    far = [
        each.where
        for each in comparisons["Ampacity, from reported resistances"]
        if abs(each.ours - each.theirs) > max(2.5, 0.01 * each.theirs)
    ]
    assert far == []


def test_each_sun_is_as_given(comparisons: Comparisons) -> None:
    near = w_per_ft2(0.05).si
    assert all(abs(each.ours - each.theirs) <= near for each in comparisons["Sun's heat flux"])


@pytest.fixture
def surfaces(tmp_path: Path) -> provenance.Document:
    """A source rating Drake for two surfaces, one rating left blank."""
    path = tmp_path / "conductors.astm.B232.csv"
    path.write_text(
        "locator,design,code_word,designation,reported.ampacity.standard.75°C[A],"
        "reported.ampacity.E3X.75°C[A],reported.ampacity.E3X.200°C[A]\n"
        "row Drake,DRAKE,Drake,795 kcmil,910,1040,\n",
        encoding="utf-8",
    )
    ampacity = {
        "air[°C]": 25,
        "wind[ft/s]": 2,
        "angle[°]": 90,
        "sun[W/ft²]": 96,
        "elevation[ft]": 0,
        "surfaces": {
            "standard": {"emissivity": 0.5, "absorptivity": 0.5},
            "E3X": {"emissivity": 0.9, "absorptivity": 0.2},
        },
    }
    return provenance.Document(
        files=(path,),
        title="Surface observations",
        publisher="Example",
        url="",
        sha256="",
        retrieved=date(2026, 10, 26),
        published=(),
        tables=(provenance.Table(path, b232.group),),
        cited_by=(),
        conditions={"frequency[Hz]": 60, "ampacity": ampacity},
    )


def test_each_rating_is_of_its_surface(surfaces: provenance.Document) -> None:
    ((standard, coated),) = (row.ratings for row in listings([surfaces]))
    assert standard.surface == Surface(emissivity=0.5, absorptivity=0.5)
    assert coated.surface == Surface(emissivity=0.9, absorptivity=0.2)
    assert standard.environment == coated.environment
    assert standard.temperature == coated.temperature == celsius(75)
    assert (standard.current.si, coated.current.si) == (910, 1040)
    assert coated.where == "Surface observations, row Drake, E3X surface"


def test_ampacity_column_requires_a_current_unit(surfaces: provenance.Document) -> None:
    path = surfaces.tables[0].path
    path.write_text(path.read_text(encoding="utf-8").replace("[A]", "[Hz]"), encoding="utf-8")
    with pytest.raises(TypeError, match="Current uses A, Frequency uses Hz"):
        list(listings([surfaces]))


def test_a_surface_sets_apart_only_its_own_ratings(surfaces: provenance.Document) -> None:
    surfaces.conditions["ampacity"]["surfaces"]["E3X"]["apart"] = ["row Drake"]
    ((standard,),) = (row.ratings for row in listings([surfaces]))
    assert standard.current.si == 910


def test_a_rating_needs_its_surface(surfaces: provenance.Document) -> None:
    del surfaces.conditions["ampacity"]["surfaces"]["E3X"]
    with pytest.raises(ValueError, match=r"row Drake: ampacity\.E3X has no surface"):
        list(listings([surfaces]))


def test_every_listing_gives_its_design_s_wires_within_1_percent(
    comparisons: Comparisons,
) -> None:
    far = [each.where for each in comparisons["Construction"] if abs(each.difference) > 0.01]
    assert far == []


def test_every_design_is_listed_by_the_names_its_listings_print(sources: Path) -> None:
    printed: dict[int, set[str]] = {}
    for row in listings(provenance.documents(sources)):
        printed.setdefault(id(row.design), set()).update({row.code_word} - {""})
    for design in catalog.of(Conductor):
        assert printed.get(id(design)) == set(design.code_words), design.title


def test_a_document_without_a_public_address_gives_no_url(tmp_path: Path) -> None:
    folder = tmp_path / "library" / "delivered"
    folder.mkdir(parents=True)
    (folder / "document.toml").write_text(
        'title = "Delivered"\npublisher = "Library"\nsha256 = "0"\n'
        'retrieved = 2026-11-27\npending = ["p. 1"]\n',
        encoding="utf-8",
    )
    (document,) = provenance.documents(tmp_path)
    assert document.url is None


def test_a_document_without_its_citation_is_refused(tmp_path: Path) -> None:
    folder = tmp_path / "library" / "untitled"
    folder.mkdir(parents=True)
    (folder / "document.toml").write_text(
        'publisher = "Library"\nsha256 = "0"\nretrieved = 2026-11-27\npending = ["p. 1"]\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="gives title wrongly, or not"):
        provenance.documents(tmp_path)


@pytest.mark.parametrize(
    ("url", "linked"),
    [("https://doi.org/10.1000/182", ["10.1000/182"]), (None, [])],
    ids=["address", "none"],
)
def test_a_citation_links_a_document_only_at_its_address(
    surfaces: provenance.Document, url: str | None, linked: list[str]
) -> None:
    cited = citation(surfaces._replace(url=url))
    assert [node.astext() for node in cited if isinstance(node, nodes.reference)] == linked
    text = "".join(node.astext() for node in cited)
    assert text.startswith("Example, \u201cSurface observations.\u201d")
    assert text.endswith("Accessed: Oct. 26, 2026.")


def test_each_local_copy_is_the_document_pinned(root: Path, sources: Path) -> None:
    """``documents/``, kept out of Git, holds a copy of a document where one is at hand."""
    for document in provenance.documents(sources):
        key = document.files[0].parent.relative_to(sources).as_posix()
        copies = list((root / "documents").glob(f"{key}.*"))
        assert len(copies) == (1 if (root / "documents").exists() else 0), key
        for copy in copies:
            assert hashlib.sha256(copy.read_bytes()).hexdigest() == document.sha256, copy
