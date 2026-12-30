"""Structure figures and tables: every catalog tower's elevations keep its supports; bars in both
planes, strings and yokes where a line holds its wires, a frame from its pole tops down, the
ground line; and a specification's tables."""

import math
import xml.etree.ElementTree as ET
from dataclasses import astuple, replace
from typing import Any

import pytest

from openline import catalog
from openline.catalog.hardware.composite_string import STRAIN_380_6500
from openline.catalog.hardware.disc_string import SUSPENSION_765_35, TM_1A_69
from openline.catalog.hardware.yoke import SIX_381_V, Y2DT060S1800, Y2TT050S1800
from openline.catalog.structures.frame import CENTROSAURUS, TRICERATOPS
from openline.catalog.structures.pole import (
    AGILISAURUS,
    CAMPTOSAURUS,
    HYPSILOPHODON,
    IGUANODON,
    LESOTHOSAURUS,
)
from openline.catalog.structures.tower import (
    AMARGASAURUS,
    BRACHIOSAURUS,
    CAMARASAURUS,
    DEINONYCHUS,
    PATAGOTITAN,
    RAPETOSAURUS,
)
from openline.catalog.structures.tower import TYRANNOSAURUS as LCRA
from openline.drawing import _elevation as schematic
from openline.drawing._svg import XY
from openline.hardware import DiscString
from openline.materials import Steel
from openline.structures import Frame, Pole, Structure, Tower
from openline.structures.geometry import Face, Point
from openline.structures.members import Bar, Beam, Davit, Role, Truss
from openline.structures.panels import Body, PanelRun
from openline.structures.supports import Hold, Support, Wire
from openline.units import ft, ft_in, inch, kv, m
from openline_sphinx.figures import elevation
from openline_sphinx.presentation import Choice
from openline_sphinx.presentation import structures as pages

DRAWN = [tower for tower in catalog.of(Tower) if tower.body]  # towers drawn by their parts


def barred() -> Tower[Any]:
    """LCRA's tower, its parts one steel chord, and no wires."""
    chord = Bar(Point(m(0), m(0), m(0)), Point(m(2), m(1), m(10)), role=Role.CHORD)
    return replace(
        LCRA,
        supports=(),
        body=(Body(construction=Truss(material=Steel, members=(chord,))),),
        legs=(),
        head=(),
        crossarms=(),
        peaks=(),
        bases=(),
    )


def test_bars_are_drawn_in_both_planes() -> None:
    drawing = schematic.plan(barred())
    assert [view.name for view in drawing.views] == ["Front", "Side"]
    assert drawing.views[0].path == "M0,0L2,-10"
    assert drawing.views[1].path == "M0,0L1,-10"
    for interactive in (False, True):
        ET.fromstring(elevation.draw(drawing, interactive=interactive, occurrence=""))


def test_scheduled_tower_draws_the_envelope_and_both_pins_of_every_leg() -> None:
    tower = PATAGOTITAN
    front, side = schematic.plan(tower).views
    assert front.bounds.width == pytest.approx(36.53045930182)
    assert front.bounds.height == side.bounds.height == pytest.approx(47.414)
    assert front.ground == side.ground == 0
    for face in Face:
        lines = [edge for s in tower.schedules for edge in schematic.construction(s, face)]
        assert len(lines) == 580

    strings = pages.string_choices(tower)
    bundles = pages.bundle_choices(tower)
    assert len(strings) == len(bundles) == 1
    front_option, side_option = elevation.options(tower, strings, bundles)
    assert len(front_option.discs) == len(side_option.discs) == 210
    (bundle,) = front_option.within
    assert len(bundle.conductors) == 18
    assert bundle.conductors == tuple(
        schematic.point(p, Face.TRANSVERSE)
        for support in tower.phases
        for p in support.held(SUSPENSION_765_35, SIX_381_V)
    )

    for support in tower.phases:
        for mount, pin in zip(support.mounts, support.pins, strict=True):
            a, b = (schematic.point(p, Face.TRANSVERSE) for p in (mount, pin))
            assert (a, b) in front_option.lines
    (view,) = elevation.hung(SUSPENSION_765_35).views
    assert view.discs[0].center.y == pytest.approx(6.94 - 0.27 - 0.085)
    assert view.discs[-1].center.y == pytest.approx(0.72 + 0.085)


def test_schedule_totals_group_the_four_legs_and_two_peaks_once() -> None:
    sheet = pages.sheet(PATAGOTITAN)
    blocks = {b.title: b for b in sheet.blocks}
    assert blocks["Member schedule"].rows == [
        ["Legs", "8", "92.566", "7376.38"],
        ["BodyBracing", "164", "595.769", "11512.09"],
        ["Fork", "144", "488.466", "17529.55"],
        ["Bridge", "176", "513.479", "14555.64"],
        ["Peaks", "88", "145.754", "1800.82"],
    ]
    assert len(blocks["V-string pins"].rows) == 6
    assert len(blocks["Bundle centers"].rows) == 3
    parts = blocks["Component inventory"].rows
    assert sum(int(row[1]) for row in parts) == len(PATAGOTITAN.components)
    assert sum(int(row[2]) for row in parts) == sum(
        len(c.shapes) for c in PATAGOTITAN.components.values()
    )
    joints = blocks["Physical connections"].rows
    assert sum(int(row[1]) for row in joints) == len(PATAGOTITAN.connections)
    assert sum(int(row[2]) for row in joints) == 2912


def test_independently_documented_truss_faces_keep_their_own_members() -> None:
    (front,) = schematic.plan(CAMARASAURUS).views
    chord = Bar(Point(m(0), m(-1), m(0)), Point(m(0), m(1), m(3)), role=Role.CHORD)
    side = Body(construction=Truss(material=Steel, members=(chord,), face=Face.LONGITUDINAL))
    side_only = replace(CAMARASAURUS, body=(side,), crossarms=(), peaks=(), legs=(), supports=())
    (alone,) = schematic.plan(side_only).views
    assert (alone.name, alone.path) == ("Side", "M-1,0L1,-3")
    mixed = replace(CAMARASAURUS, body=(*CAMARASAURUS.body, side))
    assert schematic.plan(mixed).views == (front, alone)


@pytest.mark.parametrize("discs", [False, True])
def test_a_strain_string_runs_along_the_line_and_is_seen_end_on_across_it(discs: bool) -> None:
    pin = Support(Wire.PHASE, Point(m(0), m(0), m(5)), Hold.STRAIN)
    string = (
        DiscString(hold=Hold.STRAIN, discs=20, diameter=m(0.25), length=m(8), design_length=m(9))
        if discs
        else replace(STRAIN_380_6500, design_length=m(9))
    )
    side = schematic.hanging(pin, string, Face.LONGITUDINAL)
    assert side.lines == [(XY(0, -5), XY(9, -5))]
    front = schematic.hanging(pin, string, Face.TRANSVERSE)
    xs = [p.x for line in front.lines for p in line]
    xs += [corner.x for disc in front.discs for corner in disc.corners]
    assert max(xs) - min(xs) == pytest.approx(0.25 if discs else 0)
    assert all(math.isfinite(v) for disc in front.discs for p in disc.corners for v in p)


def test_a_frame_is_drawn_from_its_pole_tops_down() -> None:
    (view,) = schematic.plan(TRICERATOPS).views
    assert view.bounds.left == pytest.approx(-ft_in(20, 0).si)
    assert view.bounds.right == pytest.approx(ft_in(20, 0).si)
    assert view.bounds.top == pytest.approx(0)
    assert pages.StructureFigure(TRICERATOPS).heading == "Upper structure"
    assert pages.StructureFigure(LCRA).heading == "Elevation"


@pytest.mark.parametrize(
    ("pole", "reaches", "drops"),
    [
        (AGILISAURUS, [4, 5, 5], [4.5, 7, 8]),
        (HYPSILOPHODON, [4, 5, 5], [4.5, 7]),
        (LESOTHOSAURUS, [4, 5, 4], [4.5, 7, 7]),
    ],
)
def test_davit_dimensions_start_at_the_face_and_share_repeated_levels(
    pole: Pole[Any, Any], reaches: list[int], drops: list[float]
) -> None:
    (front,) = schematic.plan(pole).views
    assert front.ground is None
    assert [a.wire for a in front.anchors] == ["shield"]
    assert [d.label for d in front.dimensions] == [f"{v:g}\u202fft" for v in (*reaches, *drops)]
    for dim, reach in zip(front.dimensions[:3], reaches, strict=True):
        assert dim.start.x * dim.end.x > 0
        assert abs(dim.end.x - dim.start.x) == pytest.approx(ft(reach).si)
    assert all(dim.vertical for dim in front.dimensions[3:])


@pytest.mark.parametrize("design", [AGILISAURUS, HYPSILOPHODON, LESOTHOSAURUS])
def test_a_fitted_davit_reaches_its_string_mount_in_a_pole_with_beams(
    design: Pole[Any, Any],
) -> None:
    arms = [a for a in design.crossarms if isinstance(a, Davit)]
    mounts = tuple(a.mount(face_radius=inch(6 + i)) for i, a in enumerate(arms))
    pole = replace(design, crossarms=(*arms, *TRICERATOPS.crossarms), supports=mounts)
    (front,) = schematic.plan(pole).views
    for dim, mount in zip(front.dimensions[:3], mounts, strict=True):
        assert dim.end == schematic.point(mount.point, Face.TRANSVERSE)
    assert [a.wire for a in front.anchors] == ["mount"] * 3
    blocks = {b.title: b for b in pages.sheet(pole).blocks}
    assert {"Crossarms", "Steel davits", "Supports", "Insulators"} <= blocks.keys()


def test_the_sheet_lists_davit_dimensions_and_the_reference_pole_s_supports() -> None:
    blocks = {b.title: b for b in pages.sheet(AGILISAURUS).blocks}
    assert blocks["Steel davits"].rows == [
        ["Right", "4", "-4.5", "14"],
        ["Left", "5", "-8", "19"],
        ["Right", "5", "-11.5", "19"],
    ]
    assert len(blocks["Supports"].rows) == 4  # its shield, and a davit's end each
    assert dict(pages.sheet(AGILISAURUS).facts)["Reference pole"].startswith("60 ft class 1")


def test_conductor_positions_are_where_each_support_holds_its_string_s_conductor() -> None:
    pole = AGILISAURUS.reference_installation
    positions = pages.conductor_positions(pole)
    assert positions is not None
    rows = [r[1:] for r in positions.rows if r[0] == TM_1A_69.name]
    assert rows == [pages.point(support.end(TM_1A_69)) for support in pole.phases]
    raised = [s.end(TM_1A_69).height.to(ft) for s in pole.at(ft(60)) if s.wire is Wire.PHASE]
    assert raised == pytest.approx([53, 49.5, 46])


def test_frame_string_choices_use_the_supports_ends() -> None:
    options = pages.conductor_positions(TRICERATOPS)
    assert options is not None
    for choice, strings in pages.string_choices(TRICERATOPS):
        assert [r[1:] for r in options.rows if r[0] == choice.label] == [
            pages.point(support.end(string))
            for support, string in zip(TRICERATOPS.phases, strings, strict=True)
        ]


@pytest.mark.parametrize(
    "structure", [AGILISAURUS, CENTROSAURUS, TRICERATOPS, CAMPTOSAURUS, IGUANODON, AMARGASAURUS]
)
def test_each_string_has_selectable_phase_markers_matching_its_table_rows(
    structure: Structure[Any],
) -> None:
    block = pages.conductor_positions(structure.reference_installation)
    assert block is not None
    (figure,) = pages.figures(structure)
    root = ET.fromstring(figure.svg(interactive=True, occurrence="test-"))
    groups = root.findall(".//*[@data-ol-option='Insulator string']")
    assert [g.get("data-ol-value") for g in groups] == list(
        dict.fromkeys(choice.key for choice in block.choices)
    )
    assert [g.get("display") for g in groups] == [None, *(["none"] * (len(groups) - 1))]
    assert not any(group.findall("{*}text") for group in groups)
    markers = [n for group in groups for n in group.findall('./*[@role="button"]')]
    assert [n.get("data-ol-key") for n in markers] == list(block.keys)
    assert all(n.get("data-ol-wire") == "phase" for n in markers)
    if structure is AGILISAURUS:
        assert "1.335 m across, -2.134 m up" in markers[0].get("aria-label", "")


def test_ground_follows_the_datum_or_tower_feet_without_inventing_pole_heights() -> None:
    assert schematic.ground(RAPETOSAURUS) == 0
    assert schematic.ground(LCRA) == pytest.approx(ft_in(154, 9).si)
    assert schematic.ground(TRICERATOPS) is None
    assert schematic.ground(barred()) is None
    for structure in (LCRA, RAPETOSAURUS, DEINONYCHUS):
        drawing = schematic.plan(structure)
        assert all(view.ground == schematic.ground(structure) for view in drawing.views)
        for interactive in (False, True):
            root = ET.fromstring(elevation.draw(drawing, interactive=interactive, occurrence=""))
            ground = [node for node in root.iter() if node.get("class") == "ol-ground"]
            assert len(ground) == 1  # Both elevations share one grade line and label.
            assert all("Nominal ground" in "".join(node.itertext()) for node in ground)
            assert all(node.get("tabindex") is None for group in ground for node in group.iter())
    root = ET.fromstring(
        elevation.draw(schematic.plan(TRICERATOPS), interactive=False, occurrence="")
    )
    assert not any(node.get("class") == "ol-ground" for node in root.iter())


def test_the_sheet_tabulates_bars_poles_and_crossarms() -> None:
    blocks = {block.title: block for block in pages.sheet(barred()).blocks}
    assert blocks["Bars"].rows == [["Body 1", "Steel", "1", "0", "0"]]
    frame = {block.title: block for block in pages.sheet(TRICERATOPS).blocks}
    assert frame["Pole tops"].rows == [["1", "-2.972", "0", "0"], ["2", "2.972", "0", "0"]]
    assert frame["Crossarms"].rows == [
        ["Wood", "-6.096, 0, -2.896", "6.096, 0, -2.896", "92.07 \u00d7 238.1", "2"]
    ]
    assert all(block.rows for block in frame.values())
    (grid,) = pages.grids([("unwired", barred())])
    (_, cells), *_ = grid.rows
    assert cells[2:4] == ["\u2014", "\u2014"]  # no wires: no phase or shield points


def test_all_catalog_poles_and_frames_count_the_phases_each_string_places() -> None:
    for structure in (*catalog.of(Pole), *catalog.of(Frame)):
        (grid,) = pages.grids([(structure.name, structure)])
        installed = structure.reference_installation
        phases = len(installed.phases)
        assert phases in (3, 6)
        assert grid.rows[0][1][3] == str(phases)
        block = pages.conductor_positions(installed)
        choices = pages.string_choices(installed)
        assert (block is None) == (not choices), structure.name  # a post holds no string
        assert all(
            block is not None and sum(row[0] == choice.label for row in block.rows) == phases
            for choice, _ in choices
        )


def test_a_davit_a_support_locates_keeps_its_place_and_the_rest_take_the_reference_pole() -> None:
    first = AGILISAURUS.crossarms[0]
    assert isinstance(first, Davit)
    mount = first.mount(face_radius=ft(0.5))
    pole = replace(AGILISAURUS, supports=(*AGILISAURUS.supports, mount))
    assert pole.unlocated == AGILISAURUS.crossarms[1:]
    (grid,) = pages.grids([("pole", pole)])
    assert grid.rows[0][1][3] == "3"
    installed = pole.reference_installation
    assert installed.phases[0] == mount
    option = pages.conductor_positions(installed)
    assert option is not None
    rows = [row[1:] for row in option.rows if row[0] == TM_1A_69.name]
    assert rows[0][0] == format(ft(4.5).to(m), ".4g")


def test_structure_tables_order_by_lowest_voltage_then_name_with_unknown_last() -> None:
    records = [
        replace(LCRA, name=name, voltages=voltages)
        for name, voltages in [
            ("A", ()),
            ("D", (kv(230), kv(69))),
            ("C", (kv(138),)),
            ("B", (kv(69),)),
        ]
    ]
    (grid,) = pages.grids([(r.name, r) for r in records])
    assert [cells[:2] for _, cells in grid.rows] == [
        ["B", "69"],
        ["D", "69, 230"],
        ["C", "138"],
        ["A", "\u2014"],
    ]


@pytest.mark.parametrize("tower", DRAWN, ids=[tower.name for tower in DRAWN])
def test_a_tower_s_elevations_keep_every_support_and_draw_as_svg(tower: Tower[Any]) -> None:
    drawing = schematic.plan(tower)
    anchors = [a for view in drawing.views if view.name == "Front" for a in view.anchors]
    assert [(a.key, a.point, a.wire) for a in anchors] == [
        (str(i), schematic.point(support.point, Face.TRANSVERSE), schematic.role(support))
        for i, support in enumerate(tower.supports)
    ]
    for view in drawing.views:
        assert view.path
        assert view.bounds.width > 0
        assert view.bounds.bottom > view.bounds.top
        assert all(math.isfinite(v) for v in astuple(view.bounds))
    for interactive in (False, True):
        root = ET.fromstring(elevation.draw(drawing, interactive=interactive, occurrence="one-"))
        assert root.get("role") == ("group" if interactive else "img")
        if not interactive:
            assert all(n.get("tabindex") is None for n in root.iter())


def test_a_fitting_offset_from_the_steel_has_one_location_in_its_table_and_elevation() -> None:
    mount = Support(Wire.PHASE, Point(m(1.5), m(0.3), m(8.75)), Hold.STRAIN, circuit=None)
    tower = replace(barred(), supports=(mount,))
    (block,) = (block for block in pages.sheet(tower).blocks if block.title == "Supports")
    assert block.rows == [["phase", "strain", "1.5", "0.3", "8.75"]]
    front, side = schematic.plan(tower).views
    (anchor,) = front.anchors
    assert (anchor.key,) == block.keys
    assert anchor.point == schematic.point(mount.point, Face.TRANSVERSE)
    assert not side.anchors


def test_side_view_uses_the_same_physical_scale() -> None:
    drawing = schematic.plan(DEINONYCHUS)
    assert [view.name for view in drawing.views] == ["Front", "Side"]
    root = ET.fromstring(elevation.draw(drawing, interactive=False, occurrence=""))
    scales = [
        n.get("transform", "").split("scale(")[1]
        for n in root.iter()
        if "scale(" in n.get("transform", "")
    ]
    assert len(scales) == 2
    assert scales[0] == scales[1]
    assert not drawing.views[1].anchors


def test_changing_a_panel_changes_generated_members_without_source_files() -> None:
    part = RAPETOSAURUS.body[0]
    run = part.construction
    assert isinstance(run, PanelRun)
    first, *rest = run.panels
    changed = replace(
        RAPETOSAURUS,
        body=(
            replace(
                part, construction=replace(run, panels=(replace(first, bays=first.bays + 1), *rest))
            ),
            *RAPETOSAURUS.body[1:],
        ),
    )
    assert schematic.plan(changed).views[0].path != schematic.plan(RAPETOSAURUS).views[0].path


def test_every_structure_with_a_drawing_has_a_figure() -> None:
    for structure in catalog.of(Structure):
        drawn = pages.figures(structure)
        for figure in drawn:
            root = ET.fromstring(figure.svg(interactive=False, occurrence="static-"))
            assert root.get("role") == "img"
            assert not any(n.get("role") == "button" or n.get("tabindex") for n in root.iter())
        if not drawn:
            assert not isinstance(structure, Tower) or not structure.body, structure.name


@pytest.mark.parametrize(
    ("names", "offsets", "depths"),
    [
        (("Camptosaurus", "Iguanodon"), (72, -84, 84), (72, 204, 204)),
        (("Tenontosaurus", "Mantellisaurus"), (78, -90, 90), (72, 204, 204)),
        (("Dysalotosaurus", "Leaellynasaura"), (-72, 96, -96), (81, 145, 217)),
        (("Rhabdodon", "Zalmoxes"), (-88, 106, -106), (107, 175, 253)),
    ],
)
def test_rus_tangent_framing_and_each_string_offered(
    names: tuple[str, str], offsets: tuple[int, ...], depths: tuple[int, ...]
) -> None:
    for count, name in enumerate(names, 1):
        (pole,) = catalog.named(name, Structure)
        assert isinstance(pole, Pole)
        assert all(isinstance(a, Beam) and a.count == count for a in pole.crossarms)
        assert len(pole.braces) == (4 if len(pole.crossarms) == 2 else 1)
        assert (
            schematic.plan(pole).views[0].path
            != schematic.plan(replace(pole, braces=())).views[0].path
        )
        assert len(pole.shields) == 1
        assert len(pages.offered(pole)) == 4 * len(pole.voltages)  # TM-1A to TM-2B of each
        block = pages.conductor_positions(pole)
        assert block is not None
        for choice, strings in pages.string_choices(pole):
            ends = [s.end(string) for s, string in zip(pole.phases, strings, strict=True)]
            (string,) = set(strings)
            assert string is not None
            assert [end.across.to(inch) for end in ends] == pytest.approx(offsets)
            assert [end.height.to(inch) for end in ends] == pytest.approx(
                [-depth - string.span.to(inch) for depth in depths]
            )
            rows = [row for row in block.rows if row[0] == choice.label]
            assert [row[2] for row in rows] == (["\u2014"] if count == 1 else ["0"]) * 3


def test_a_spatial_suspension_mount_shows_the_selected_string_in_both_views() -> None:
    mount = Support(Wire.PHASE, Point(m(1), m(2), m(8)), Hold.SUSPENSION)
    tower = replace(barred(), supports=(mount,), voltages=(kv(69),))
    (figure,) = pages.figures(tower)
    root = ET.fromstring(figure.svg(interactive=True, occurrence="two-views-"))
    front, *others = root.findall(".//*[@data-ol-option='Insulator string']")
    side = next(g for g in others if g.get("data-ol-value") == front.get("data-ol-value"))
    assert front.find("{*}path") is not None
    assert side.find("{*}path") is not None
    assert len(front.findall('./*[@role="button"]')) == 1
    assert not side.findall('./*[@role="button"]')


SINGLE = [
    "1 conductor",
    "2 conductors, 400 mm apart",
    "2 conductors, 450 mm apart",
    "2 conductors, 457.2 mm apart",
    "3 conductors, 500 mm apart",
]
V = [
    "1 conductor",
    "2 conductors, 450 mm apart",
    "2 conductors, 457.2 mm apart",
    "3 conductors, 457.2 mm apart",
    "4 conductors, 400 mm apart",
    "6 conductors, 406.4 mm apart",
]


def test_each_string_draws_each_bundle_a_catalog_yoke_holds_at_its_wires() -> None:
    choices = pages.bundle_choices(TRICERATOPS)
    assert [choice.label for choice, _ in choices] == SINGLE
    (figure,) = pages.figures(TRICERATOPS)
    root = ET.fromstring(figure.svg(interactive=True, occurrence="bundles-"))
    strings = root.findall(".//*[@data-ol-option='Insulator string']")
    assert len(strings) == len(pages.offered(TRICERATOPS))
    for group in strings:
        inner = group.findall("./*[@data-ol-option='Bundle']")
        assert [g.get("data-ol-value") for g in inner] == [choice.key for choice, _ in choices]
        assert [g.get("display") for g in inner] == [None, *["none"] * (len(inner) - 1)]
        phases = len(group.findall('./*[@role="button"]'))
        assert [len(g.findall("{*}circle")) for g in inner] == [n * phases for n in (0, 2, 2, 2, 3)]
        assert [g.find("{*}path") is not None for g in inner] == [False, *[True] * 4]  # plates


def test_a_structure_draws_each_bundle_at_the_wires_it_holds_without_strings() -> None:
    (figure,) = pages.figures(BRACHIOSAURUS)  # six V's, no catalog string of 380 kV
    root = ET.fromstring(figure.svg(interactive=False, occurrence="tennet-"))
    groups = root.findall(".//*[@data-ol-option='Bundle']")
    assert [group.get("data-ol-label") for group in groups] == V
    assert [len(group.findall("{*}circle")) for group in groups] == [
        6 * n for n in (0, 2, 2, 3, 4, 6)
    ]


def test_a_bundle_s_conductors_are_drawn_where_the_line_places_them() -> None:
    hung = Support(Wire.PHASE, Point(m(1), m(0), m(10)), Hold.SUSPENSION)
    tower = replace(barred(), supports=(hung,))
    (option,) = elevation.bundle_options(
        tower, (TM_1A_69,), [(Choice("Bundle", "twin", "twin"), (Y2TT050S1800,))]
    )
    assert option.conductors == tuple(
        schematic.point(p, Face.TRANSVERSE) for p in hung.held(TM_1A_69, Y2TT050S1800)
    )
    end = schematic.point(hung.end(TM_1A_69), Face.TRANSVERSE)
    left, right = sorted(option.conductors)
    assert option.lines == ((end, left), (end, right), (left, right))  # the plate


def test_a_strain_yoke_is_a_frame_through_its_conductors() -> None:
    end = XY(0.0, 0.0)
    held = [XY(-0.2, 0.0), XY(0.2, 0.0)]
    frame = schematic.plate(end, held, hangs=False)
    assert {frozenset(line) for line in frame} == {frozenset(held)}  # end to end, closed
    pin = Support(Wire.PHASE, Point(m(0), m(0), m(0)), Hold.STRAIN)
    across = sorted(round(p.across.si, 9) for p in pin.held(None, Y2DT060S1800))
    assert across == [-0.2286, 0.2286]


def test_a_mount_a_phase_hangs_from_is_marked_as_a_mount() -> None:
    (view,) = schematic.plan(TRICERATOPS).views
    held = TRICERATOPS.supports
    marked = [(a.hangs, anc.wire) for a, anc in zip(held, view.anchors, strict=True)]
    assert {wire for hangs, wire in marked if hangs} == {"mount"}
    assert {wire for hangs, wire in marked if not hangs} == {"shield"}
