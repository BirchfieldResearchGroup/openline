"""Hardware dimensions, compatibility and catalog designations."""

import math
import re
from dataclasses import replace

import pytest

from openline import catalog
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import DRAKE, MM2_50_12_7, TERN
from openline.catalog.hardware import damper, disc_string, spacer, yoke
from openline.hardware import Bundle, CompositeString, DiscString, Hardware, InsulatorString, Yoke
from openline.structures.geometry import Point
from openline.structures.schedule import Cylinder, Prism, Revolution, Tube
from openline.structures.supports import Hold, Support, Wire
from openline.units import Length, degrees, ft_in, inch, kv, m, mm

TANGENT = ("TM-1A", "TM-1B", "TM-2A", "TM-2B")
AT = Point(m(0), m(0), m(0))
SUSPENSION = Support(Wire.PHASE, AT, Hold.SUSPENSION)
STRAIN = Support(Wire.PHASE, AT, Hold.STRAIN)
V = Support(
    Wire.PHASE,
    AT,
    Hold.V_STRING,
    mounts=(Point(m(-3), m(0), m(3)), Point(m(3), m(0), m(3))),
)


def places(bundle: Bundle) -> list[tuple[float, float]]:
    return [(round(x.si, 9), round(y.si, 9)) for x, y in bundle.offsets()]


def test_one_conductor_lies_at_the_bundle_s_center() -> None:
    assert places(Bundle(1)) == [(0, 0)]


def test_two_lie_level_their_spacing_apart() -> None:
    (a, b) = places(Bundle(2, mm(400)))
    assert (a[1], b[1]) == (0, 0)
    assert abs(a[0] - b[0]) == pytest.approx(0.4)


def test_three_lie_two_level_above_the_third() -> None:  # as a plate holds its top row
    heights = sorted(y for _, y in places(Bundle(3, inch(18))))
    assert heights[1] == heights[2] > heights[0]


def test_four_lie_on_a_square_with_level_sides() -> None:
    heights = sorted(y for _, y in places(Bundle(4, mm(400))))
    assert heights[0] == heights[1] == pytest.approx(-0.2)
    assert heights[2] == heights[3] == pytest.approx(0.2)


def test_each_neighbor_lies_the_spacing_away() -> None:
    six = places(Bundle(6, inch(16)))
    apart = [math.dist(a, b) for a, b in zip(six, six[1:] + six[:1], strict=True)]
    assert apart == pytest.approx([inch(16).si] * 6)


def test_a_turned_bundle_turns_its_conductors_about_its_center() -> None:
    turned = places(Bundle(2, mm(400), degrees(90)))
    assert sorted(x for x, _ in turned) == pytest.approx([0, 0], abs=1e-12)


def test_spacer_clamps_follow_the_identified_bundle() -> None:
    fitting = spacer.SIX_381
    bundle = Bundle(6, mm(381))
    assert catalog.resolve("hardware.spacer.SIX_381") is fitting
    assert fitting.diameter == mm(27)
    assert fitting.fits(TERN, bundle)
    assert not fitting.fits(DRAKE, bundle)
    assert not fitting.fits(TERN, Bundle(6, mm(400)))
    assert not fitting.fits(TERN, replace(bundle, rotation=degrees(30)))
    assert len(fitting.shapes) == 19
    ring = fitting.shapes[0]
    assert isinstance(ring, Tube)
    assert ring.closed
    assert len(ring.path) == 48
    assert set(ring.radii) == {mm(17)}
    assert ring.path[0].across.si == pytest.approx(0.66 * 0.381)
    for i, (x, z) in enumerate(bundle.offsets()):
        arm, bushing, clamp = fitting.shapes[1 + 3 * i : 4 + 3 * i]
        assert isinstance(arm, Tube)
        assert arm.radii == (mm(20), mm(14))
        assert isinstance(bushing, Cylinder)
        assert bushing.radius == mm(30)
        assert bushing.start.distance(bushing.end) == pytest.approx(0.060)
        assert isinstance(clamp, Tube)
        assert clamp.path == tuple(Point(x, mm(y), z) for y in (-32, -24, 24, 32))
        assert clamp.radii == (mm(22), mm(27), mm(27), mm(22))
    with pytest.raises(ValueError, match="subconductors"):
        replace(fitting, bundle=Bundle(1))


def test_damper_is_sized_for_the_drawn_shield_diameter() -> None:
    fitting = damper.STOCKBRIDGE_11_5
    assert catalog.resolve("hardware.damper.STOCKBRIDGE_11_5") is fitting
    assert fitting.diameter == mm(11.5)
    assert fitting.fits(MM2_50_12_7)
    assert not fitting.fits(a475_hs.IN_1_2)
    clamp, cable, *weights = fitting.shapes
    assert isinstance(clamp, Prism)
    assert clamp.first[0] == Point(mm(16), mm(-22.5), mm(-85))
    assert isinstance(cable, Tube)
    assert cable.path[1] == Point(mm(0), mm(-100), mm(-91))
    assert set(cable.radii) == {mm(6)}
    for weight, sign in zip(weights, (-1, 1), strict=True):
        assert isinstance(weight, Revolution)
        assert weight.start == Point(mm(0), mm(sign * 215), mm(-85))
        assert weight.end == Point(mm(0), mm(sign * 270), mm(-85))
        assert weight.profile[0] == (mm(0), mm(-50))
        assert weight.profile[2:4] == ((mm(27), mm(-35)), (mm(27), mm(45)))
    with pytest.raises(ValueError, match="diameter"):
        replace(fitting, diameter=mm(-1))


def test_cap_and_pin_profile_matches_one_unit_in_the_stack() -> None:
    stack = disc_string.SUSPENSION_765_35
    profile = stack.profile
    assert profile is not None
    assert profile.pitch == mm(170)
    assert profile.diameter == mm(280)
    assert (len(profile.shed), len(profile.cap), len(profile.pin)) == (25, 16, 10)
    assert profile.shed[7] == (mm(70.5), mm(25.5))
    assert profile.shed[17] == (mm(140), mm(44))
    assert profile.cap[12] == (mm(34), mm(170))
    assert profile.pin[0] == (mm(0), mm(-12))
    short = DiscString(hold=Hold.SUSPENSION, discs=4, profile=profile)
    assert short.length == mm(680)
    assert short.diameter == mm(280)
    with pytest.raises(ValueError, match="placement"):
        profile.shapes(AT, AT.raised(mm(160)))
    with pytest.raises(ValueError, match="profile pitch"):
        replace(stack, discs=34)
    with pytest.raises(ValueError, match="diameter"):
        replace(stack, diameter=mm(275))


@pytest.mark.parametrize(
    "points",
    [
        ((0, 0), (0, 1), (0, 2)),
        ((0, 0), (-1, 1), (0, 2)),
        ((0, 2), (1, 1), (0, 0)),
        ((0, 0), (1, 1), (1, 1), (0, 2)),
        ((0, 0), (2, 0), (1, 0), (0, 2)),
        ((0, 0), (2, 2), (2, 0), (0, 2)),
    ],
)
def test_a_meridian_must_be_a_simple_boundary(points: tuple[tuple[int, int], ...]) -> None:
    with pytest.raises(ValueError, match="meridian"):
        Revolution(AT, AT.raised(mm(2)), profile=tuple((mm(r), mm(z)) for r, z in points))


@pytest.mark.parametrize(("count", "spacing"), [(0, None), (2, None), (1, mm(400)), (2, mm(0))])
def test_a_bundle_s_conductors_take_a_positive_spacing_and_one_none(
    count: int, spacing: Length | None
) -> None:
    with pytest.raises(ValueError, match="bundle"):
        Bundle(count, spacing)


def test_a_bundle_is_written_by_its_conductors() -> None:
    assert (str(Bundle(1)), str(Bundle(2, inch(18)))) == (
        "1 conductor",
        "2 conductors, 457.2 mm apart",
    )


@pytest.mark.parametrize(
    ("discs", "diameter", "length"), [(0, 254, 2000), (12, 0, 2000), (12, 254, 0)]
)
def test_a_disc_string_has_discs_of_a_size_over_a_length(
    discs: int, diameter: float, length: float
) -> None:
    with pytest.raises(ValueError, match="needs discs"):
        DiscString(hold=Hold.SUSPENSION, discs=discs, diameter=mm(diameter), length=mm(length))


def test_a_disc_string_s_design_length_includes_its_discs() -> None:
    with pytest.raises(ValueError, match="design length includes its discs"):
        DiscString(
            hold=Hold.SUSPENSION,
            discs=12,
            diameter=mm(254),
            length=mm(1750),
            design_length=mm(1700),
        )


def test_a_string_hangs_a_wire_or_takes_its_pull() -> None:
    with pytest.raises(ValueError, match="hangs a wire or takes its pull"):
        InsulatorString(hold=Hold.CLAMP, design_length=m(2))


def test_a_hanging_string_suits_suspension_and_v_supports_and_a_strain_string_strain() -> None:
    hanging = InsulatorString(hold=Hold.SUSPENSION, design_length=m(2))
    pulling = CompositeString(hold=Hold.STRAIN, design_length=m(3.65))
    assert [hanging.suits(s) for s in (SUSPENSION, V, STRAIN)] == [True, True, False]
    assert [pulling.suits(s) for s in (SUSPENSION, V, STRAIN)] == [False, False, True]


@pytest.mark.parametrize(
    ("string", "voltage", "discs", "design_length"),
    [  # RUS 1728F-810 and 1728F-811, p. 10, tables 1 and 2
        (disc_string.TM_1A_34, 34.5, 3, ft_in(2, 0)),
        (disc_string.TM_2B_46, 46, 3, ft_in(2, 3)),
        (disc_string.TM_1B_69, 69, 4, ft_in(2, 7)),
        (disc_string.TM_1A_115, 115, 7, ft_in(3, 11)),
        (disc_string.TM_2A_138, 138, 8, ft_in(4, 7)),
        (disc_string.TM_1B_161, 161, 10, ft_in(5, 5)),
        (disc_string.TM_1A_230_12, 230, 12, ft_in(6, 4)),
        (disc_string.TM_2B_230_14, 230, 14, ft_in(7, 6)),
    ],
    ids=lambda value: value.title if isinstance(value, DiscString) else None,
)
def test_a_rus_tangent_string_matches_its_table(
    string: DiscString, voltage: float, discs: int, design_length: Length
) -> None:
    assert (string.voltage, string.discs, string.design_length, string.hold) == (
        kv(voltage),
        discs,
        design_length,
        Hold.SUSPENSION,
    )


def test_rus_strings_stack_units_of_5_3_4_by_10_3_4_in() -> None:  # drawings TM-1 and TM-2
    astray = [
        string.title
        for name in TANGENT
        for string in catalog.named(name, Hardware)
        if not isinstance(string, DiscString)
        or string.length != string.discs * inch(5.75)
        or string.diameter != inch(10.75)
    ]
    assert astray == []


def test_a_usbr_345_kv_string_stacks_18_units_of_5_3_4_by_10_1_2_in() -> None:  # p. 113
    string = disc_string.SUSPENSION_345_18
    assert (string.voltage, string.hold, string.discs) == (kv(345), Hold.SUSPENSION, 18)
    assert (string.length, string.diameter, string.design_length) == (
        18 * inch(5.75),
        inch(10.5),
        inch(122),
    )


def test_of_gives_every_voltage_class_s_four_tangent_strings() -> None:
    listed = [string for string in catalog.of(DiscString) if string.name in TANGENT]
    assert len(listed) == 32  # eight rows of four
    assert {string.name for string in listed} == set(TANGENT)


def test_of_gives_strings_from_the_shortest_up() -> None:
    lengths = [string.order for string in catalog.of(InsulatorString)]
    assert lengths == sorted(lengths)


def test_named_finds_a_string_at_every_voltage_class() -> None:
    found = catalog.named("tm-1a", Hardware)
    assert len(found) == 8
    assert all(isinstance(string, DiscString) and string.name == "TM-1A" for string in found)


def test_a_string_is_titled_by_its_name_discs_and_voltage() -> None:
    assert disc_string.TM_1A_230_12.title == "TM-1A, 12 discs, 230 kV"


def test_a_string_without_a_name_is_titled_by_its_discs() -> None:
    drawn = DiscString(hold=Hold.SUSPENSION, discs=34, diameter=inch(8), length=ft_in(15, 4))
    assert (drawn.title, drawn.names) == ("34 discs", ())


def test_a_string_of_its_discs_and_length_alone_gives_no_stack_or_diameter() -> None:
    suspension, tension = disc_string.SUSPENSION_400_24, disc_string.STRAIN_400_22
    for string, count, length in ((suspension, 24, 6.0), (tension, 22, 7.6)):
        assert (string.discs, string.span.si) == (count, length)
        assert string.voltage == kv(400)
        assert (string.length, string.diameter) == (None, None)
    assert (suspension.hold, tension.hold) == (Hold.SUSPENSION, Hold.STRAIN)


def test_a_yoke_holds_two_conductors_or_more() -> None:
    with pytest.raises(ValueError, match="two conductors or more"):
        Yoke(bundle=Bundle(1), hold=Hold.SUSPENSION, drop=m(0))


@pytest.mark.parametrize(
    ("hold", "drop"), [(Hold.SUSPENSION, None), (Hold.STRAIN, m(0.1)), (Hold.SUSPENSION, -m(1))]
)
def test_a_suspension_yoke_hangs_its_bundle_a_drop_and_a_strain_yoke_none(
    hold: Hold, drop: Length | None
) -> None:
    with pytest.raises(ValueError, match="drop"):
        Yoke(bundle=Bundle(2, mm(400)), hold=hold, drop=drop)


def test_a_yoke_suits_the_support_its_strings_hang_from_or_pull_on() -> None:
    single, at_v = yoke.Y2TT050S1800, yoke.Y2VS050S1845
    assert [single.suits(s) for s in (SUSPENSION, V, STRAIN)] == [True, False, False]
    assert [at_v.suits(s) for s in (SUSPENSION, V, STRAIN)] == [False, True, False]
    assert [yoke.Y2DT060S1800.suits(s) for s in (SUSPENSION, V, STRAIN)] == [False, False, True]


def test_maclean_s_yokes_hold_their_conductors_18_in_apart() -> None:
    maclean = [y for y in catalog.of(Yoke) if y.name]
    assert {y.bundle.spacing for y in maclean} == {inch(18)}
    assert {y.bundle.count for y in maclean} == {2, 3}


def test_of_gives_yokes_by_their_conductors_then_spacing() -> None:
    listed = [(y.bundle.count, y.bundle.spacing and y.bundle.spacing.si) for y in catalog.of(Yoke)]
    assert listed == sorted(listed)


def test_named_finds_a_yoke_by_its_catalog_number() -> None:
    assert catalog.named("y2tt050s1800", Hardware) == (yoke.Y2TT050S1800,)


def test_a_yoke_is_titled_by_its_number_and_bundle() -> None:
    assert yoke.Y2TT050S1800.title == "Y2TT050S1800, 2 conductors, 457.2 mm apart, suspension"
    assert yoke.QUAD_400_V.title == "4 conductors, 400 mm apart, v-string"


def test_catalog_hardware_is_named_only_by_a_printed_designation() -> None:
    # RUS's tangent assemblies and MacLean's catalog numbers; the rest are unnamed.
    named = {name for design in catalog.of(Hardware) for name in design.names}
    numbers = {y.name for y in catalog.of(Yoke) if y.name}
    assert named == {*TANGENT, *numbers}
    assert all(re.fullmatch(r"Y\d[A-Z]{2}\d{3}[SD]\d{4}", number) for number in numbers)
