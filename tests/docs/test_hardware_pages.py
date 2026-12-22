"""The hardware tree, tables, specifications and figures: pages shaped as the structures tree's,
every string and yoke listed once in order, a string drawn alone as on a structure, a yoke with
its plate and conductors, and a structure's strings linked from its specification."""

import xml.etree.ElementTree as ET
from dataclasses import replace

import pytest
from docutils import nodes
from sphinx import addnodes

from openline import catalog
from openline.catalog.hardware import disc_string, yoke
from openline.catalog.structures.frame import TRICERATOPS
from openline.catalog.structures.tower import BRACHIOSAURUS
from openline.drawing import _elevation as schematic
from openline.hardware import DiscString, Yoke
from openline.structures.geometry import Face, Point
from openline.structures.supports import Hold, Support, Wire
from openline.units import ft_in, inch, m
from openline_sphinx import pages, tables
from openline_sphinx.figures import elevation
from openline_sphinx.presentation import Grid, hardware, presenter, structures

STRINGS = [
    (name, design)
    for name, design in catalog.group("hardware.disc_string").entries.items()
    if isinstance(design, DiscString)
]
YOKES = [
    (name, y) for name, y in catalog.group("hardware.yoke").entries.items() if isinstance(y, Yoke)
]
DRAWN = DiscString(  # no name, voltage or design length
    hold=Hold.SUSPENSION, discs=34, diameter=inch(8), length=ft_in(15, 4)
)


def cells(grid: Grid) -> list[list[str]]:
    """A table's rows, without their constants."""
    return [row for _, row in grid.rows]


def test_the_hardware_tree_is_shaped_as_the_structures_tree() -> None:
    written, built = pages.hardware_pages(), pages.structure_pages()
    families = ["composite_string", "damper", "disc_string", "insulator_string", "spacer", "yoke"]
    assert written["index.md"] == "# Hardware\n\n" + pages.toctree(
        [f"{family}/index" for family in families]
    )
    assert built["index.md"].startswith("# Structures\n\n```{toctree}")
    table = written["disc_string/index.md"]
    assert "\n# Disc string\n\n```{openline:catalog} hardware.disc_string\n:links:\n```\n" in table
    assert sorted(name for name in written if name.startswith("yoke/")) == sorted(
        ["yoke/index.md", *(f"yoke/{name.lower()}.md" for name, _ in YOKES)]
    )


def test_a_family_s_table_is_described_by_what_it_lists() -> None:
    written = pages.hardware_pages()
    assert written["disc_string/index.md"].startswith(
        "---\nmyst:\n  html_meta:\n    description: "
        f'"The {len(STRINGS)} insulator strings of the Disc string family the OpenLine catalog '
        'lists, by voltage class."'
    )
    assert f"The {len(YOKES)} yokes of the Yoke family" in written["yoke/index.md"]


def test_strings_and_yokes_are_presented_as_hardware() -> None:
    assert presenter(disc_string.TM_1A_69) is presenter(yoke.Y2TT050S1800) is hardware


def test_the_table_lists_every_string_once() -> None:
    (grid,) = hardware.grids(STRINGS)
    assert sorted(constant for constant, _ in grid.rows) == sorted(name for name, _ in STRINGS)


def test_the_table_runs_by_voltage_class_then_discs_then_design_length() -> None:
    (grid,) = hardware.grids(STRINGS)
    keys = [
        (float(volts), int(discs), float(length) if length != "\u2014" else 0)
        for _, volts, _, discs, _, length in cells(grid)
    ]
    assert keys == sorted(keys)
    assert [row[0] for row in cells(grid)[:4]] == ["TM-1A", "TM-1B", "TM-2A", "TM-2B"]


def test_a_row_gives_a_string_s_name_voltage_hold_discs_diameter_and_design_length() -> None:
    (grid,) = hardware.grids([("TM_1A_230_12", disc_string.TM_1A_230_12)])
    assert grid.headers == [
        ("Name", ""),
        ("Voltage class", "kV"),
        ("Hold", ""),
        ("Discs", ""),
        ("Disc diameter", "mm"),
        ("Design length", "m"),
    ]
    # RUS 1728F-811, table 1: 12 units, 6 ft 4 in; drawing TM-1: 10-3/4 in
    assert grid.rows == [("TM_1A_230_12", ["TM-1A", "230", "suspension", "12", "273.1", "1.93"])]


def test_a_row_shows_a_dash_for_what_a_string_does_not_give() -> None:
    (grid,) = hardware.grids([("DRAWN", DRAWN)])
    assert grid.rows == [("DRAWN", ["\u2014", "\u2014", "suspension", "34", "203.2", "\u2014"])]


def test_a_string_without_a_voltage_class_is_listed_last() -> None:
    (grid,) = hardware.grids([("DRAWN", DRAWN), *STRINGS])
    assert grid.rows[-1][0] == "DRAWN"


def test_a_specification_gives_a_string_s_family_then_each_field_it_has() -> None:
    assert hardware.sheet(disc_string.TM_1A_230_12).facts == [
        ("Family", "Disc string"),
        ("Voltage class", "230\u202fkV"),
        ("Hold", "suspension"),
        ("Discs", "12"),
        ("Disc diameter", "273.1\u202fmm"),
        ("Stacked length", "1.753\u202fm"),
        ("Design length", "1.93\u202fm"),
    ]
    assert hardware.sheet(DRAWN).facts == [
        ("Family", "Disc string"),
        ("Hold", "suspension"),
        ("Discs", "34"),
        ("Disc diameter", "203.2\u202fmm"),
        ("Stacked length", "4.674\u202fm"),
    ]


def test_the_seated_v_lists_the_discs_end_fittings_and_lower_pins() -> None:
    string = dict(hardware.sheet(disc_string.SUSPENSION_765_35).facts)
    assert string["Disc material"] == "Glass"
    assert string["Disc pitch"] == "170\u202fmm"
    assert string["Tower end"] == "720\u202fmm"
    assert string["Line end"] == "270\u202fmm"
    assert string["Pin to pin"] == "6.94\u202fm"
    plate = dict(hardware.sheet(yoke.SIX_381_V).facts)
    assert plate["Pin spacing"] == "600\u202fmm"
    assert plate["Pins above bundle center"] == "900\u202fmm"


def test_a_string_is_drawn_alone_as_it_is_on_a_structure() -> None:
    string = disc_string.TM_1A_230_12
    support = Support(Wire.PHASE, Point(m(0), m(0), m(0)), Hold.SUSPENSION)
    (view,) = elevation.hung(string).views
    drawn = schematic.hanging(support, string, Face.TRANSVERSE)
    assert view.path == schematic.paths(drawn.lines)
    assert view.discs == tuple(drawn.discs)


def test_a_string_s_figure_is_one_elevation_with_its_three_lengths() -> None:
    (figure,) = hardware.figures(disc_string.TM_1A_230_12)
    assert (figure.heading, figure.dimensioned) == ("Elevation", True)
    for interactive in (False, True):
        drawn = ET.fromstring(figure.svg(interactive=interactive, occurrence=""))
        assert drawn.get("class") == "ol-diagram ol-elevation"
        labels = [text.text for text in drawn.iter("{http://www.w3.org/2000/svg}text")]
        assert labels == ["273.1\u202fmm", "1.93\u202fm", "1.753\u202fm"]


def test_a_string_s_discs_are_drawn_over_its_stacked_length_from_the_wire_up() -> None:
    string = disc_string.TM_1A_230_12
    (view,) = elevation.hung(string).views
    design, stacked = string.design_length, string.length
    assert design is not None
    assert stacked is not None
    assert string.diameter is not None
    assert (view.bounds.top, view.bounds.bottom) == (0.0, design.si)
    assert view.bounds.width == string.diameter.si
    assert view.path == "M0,0L0,1.9304"  # the string, mount to wire
    assert len(view.discs) == string.discs  # an ellipse a disc, the string's width across
    assert {disc.radius for disc in view.discs} == {string.diameter.si / 2}
    tops = [disc.center.y - disc.depth for disc in view.discs]
    assert min(tops) > design.si - stacked.si  # hardware above the top disc
    pitch = stacked.si / string.discs
    centers = sorted(disc.center.y for disc in view.discs)
    assert centers == pytest.approx([design.si - (i + 0.5) * pitch for i in range(12)][::-1])


def test_a_string_s_discs_hide_its_line_behind_them() -> None:
    (figure,) = hardware.figures(disc_string.TM_1A_230_12)
    drawn = ET.fromstring(figure.svg(interactive=False, occurrence=""))
    ink, discs = drawn.find(".//{*}path[@class='ol-ink']"), drawn.findall(".//{*}ellipse")
    assert ink is not None
    assert len(discs) == 12
    assert all(disc.get("class") == "ol-disc" for disc in discs)
    order = list(drawn.iter())
    assert all(order.index(disc) > order.index(ink) for disc in discs)  # drawn over it


def test_a_string_given_by_its_discs_alone_is_dimensioned_by_them() -> None:
    (view,) = elevation.hung(DRAWN).views
    assert [dimension.label for dimension in view.dimensions] == ["203.2\u202fmm", "4.674\u202fm"]


def test_the_yoke_table_runs_by_conductors_then_spacing() -> None:
    (grid,) = hardware.grids(YOKES)
    assert grid.headers[1:4] == [("Conductors", ""), ("Spacing", "mm"), ("Hold", "")]
    counts = [(int(row[1]), float(row[2])) for row in cells(grid)]
    assert counts == sorted(counts)
    assert ["Y2TT050S1800", "2", "457.2", "suspension", "1", "162.1", "222.4"] in cells(grid)


def test_a_yoke_s_specification_gives_its_bundle_hold_and_drop() -> None:
    assert hardware.sheet(yoke.Y2VS050S1845).facts == [
        ("Family", "Yoke"),
        ("Conductors", "2"),
        ("Spacing", "457.2\u202fmm"),
        ("Hold", "v-string"),
        ("Strings", "2"),
        ("Drop", "212.9\u202fmm"),
        ("Strength", "222.4\u202fkN"),
    ]


@pytest.mark.parametrize("design", [y for _, y in YOKES], ids=[name for name, _ in YOKES])
def test_a_yoke_is_drawn_with_its_conductors_its_plate_and_its_strings(design: Yoke) -> None:
    (figure,) = hardware.figures(design)
    root = ET.fromstring(figure.svg(interactive=False, occurrence=""))
    assert len(root.findall(".//{*}circle[@class='ol-conductor']")) == design.bundle.count
    assert root.find(".//{*}path[@class='ol-ink']") is not None
    labels = [text.text for text in root.iter("{http://www.w3.org/2000/svg}text")]
    assert labels[0] == f"{design.bundle.spacing.to(m) * 1000:.4g}\u202fmm"  # type: ignore[union-attr]
    assert len(labels) == (2 if design.drop is not None and design.drop.si > 0 else 1)


def test_a_structure_s_specification_lists_the_strings_that_fit_it() -> None:
    (block,) = (
        given for given in structures.sheet(TRICERATOPS).blocks if given.title == "Insulators"
    )
    offered = structures.offered(TRICERATOPS)
    (grid,) = hardware.grids([("", string) for string in offered])
    assert block.headers == grid.headers
    assert sorted(block.rows) == sorted(cells(grid))
    assert block.links[0] == "hardware.disc_string.TM_1A_115"
    assert len(set(block.links)) == len(offered) == 4 * 3 + 8  # its tangent strings, 115-230 kV


def test_a_structure_no_catalog_string_fits_has_no_table_of_them() -> None:
    assert structures.offered(BRACHIOSAURUS) == ()  # its V's, at 380 kV
    assert "Insulators" not in [block.title for block in structures.sheet(BRACHIOSAURUS).blocks]


def test_string_choices_keep_catalog_and_local_keys_and_distinguish_matching_names() -> None:
    shorter = disc_string.TM_1A_230_12
    longer = disc_string.TM_1A_230_14
    local = replace(shorter, name=None, voltage=None)
    choices = hardware.choices((longer, local, shorter, replace(local), DRAWN))
    assert [choice.key for choice, _ in choices] == [
        hardware.reference(shorter),
        hardware.reference(longer),
        "string-2",
        "string-4",
        "string-5",
    ]
    labels = [choice.label for choice, _ in choices]
    assert labels[:2] == ["TM-1A, 12 discs", "TM-1A, 14 discs"]
    assert len(set(labels)) == len(labels)


def test_a_listed_string_links_to_its_page_and_another_does_not() -> None:
    made = tables.block(hardware.listed([disc_string.TM_1A_69, DRAWN]), "structures/pole/ts_1")
    (body,) = made.findall(nodes.tbody)
    first, second = (next(iter(row.findall(nodes.paragraph)))[0] for row in body.children)
    assert isinstance(first, addnodes.pending_xref)
    assert first["reftarget"] == "openline-hardware.disc_string.tm_1a_69"
    assert isinstance(second, nodes.Text)
