"""openline.structures and the structures openline.structures lists: records that refuse
what no structure is; where every listed structure holds its wires, and where a support holds a
conductor on the hardware a line hangs there; how a structure groups its circuits and stands at
its heights; and each source's structures as its drawings give them: TenneT's masts, RUS's wood
frames, and LCRA's 765 kV tower."""

import math
from dataclasses import replace
from typing import Any

import pytest

from openline import catalog, limits
from openline.catalog.conductors.astm.b232 import DRAKE
from openline.catalog.hardware.composite_string import STRAIN_110_3650, STRAIN_380_6500
from openline.catalog.hardware.disc_string import (
    SUSPENSION_765_34,
    TM_1A_69,
    TM_1A_161,
    TM_1A_230_12,
    TM_2B_69,
)
from openline.catalog.hardware.insulator_string import SUSPENSION_110_2150, SUSPENSION_400_4060
from openline.catalog.structures.frame import (
    ACHELOUSAURUS,
    CENTROSAURUS,
    DIABLOCERATOPS,
    EINIOSAURUS,
    KOSMOCERATOPS,
    NASUTOCERATOPS,
    PACHYRHINOSAURUS,
    PENTACERATOPS,
    PROTOCERATOPS,
    STYRACOSAURUS,
    TRICERATOPS,
    UTAHCERATOPS,
)
from openline.catalog.structures.pole import (
    AGILISAURUS,
    ANKYLOSAURUS,
    BURIOLESTES,
    EORAPTOR,
    EUOPLOCEPHALUS,
    GARGOYLEOSAURUS,
    PANPHAGIA,
    PINACOSAURUS,
    SATURNALIA,
)
from openline.catalog.structures.tower import (
    APATOSAURUS,
    BRACHIOSAURUS,
    BRACHYTRACHELOPAN,
    CAMARASAURUS,
    DEINONYCHUS,
    DIPLODOCUS,
    DREADNOUGHTUS,
    GALLIMIMUS,
    SALTASAURUS,
    THERIZINOSAURUS,
    UTAHRAPTOR,
)
from openline.catalog.structures.tower import TYRANNOSAURUS as LCRA
from openline.environment import Earth
from openline.hardware import DiscString
from openline.lines import Circuit, Line, Strung
from openline.materials import Concrete, Steel, Wood
from openline.records import Missing
from openline.structures import (
    Frame,
    Ground,
    LineAngle,
    LowestCrossarm,
    LowestPhase,
    Pole,
    PoleTop,
    Structure,
    Tower,
)
from openline.structures.geometry import Face, Point, TransversePoint
from openline.structures.members import Bar, Beam, Chord, Davit, Role, Truss
from openline.structures.panels import Base, Bracing, Edge, Panel, PanelRun
from openline.structures.sections import Rectangle
from openline.structures.supports import Hold, Support, Wire
from openline.units import Length, celsius, degrees, ft, ft_in, inch, kn, kv, m, mm, ohm_m

ORIGIN = Point(m(0), m(0), m(0))
UP = Point(m(0), m(0), m(1))
WIRE = Point(m(0), m(0), m(-2))


def joints(tower: Tower[Any]) -> set[Point]:
    """Where a tower's bars meet, over all its parts."""
    trusses = (part.construction for part in tower.parts if isinstance(part.construction, Truss))
    return {joint for truss in trusses for joint in truss.joints}


TRUSSED = [tower for tower in catalog.of(Tower) if joints(tower)]  # drawn as bars


def test_centrosaurus_pole_tops_double_crossarm_and_suspended_conductors() -> None:
    frame = CENTROSAURUS
    assert frame.poles == (Point(-ft_in(7, 9), ft(0), ft(0)), Point(ft_in(7, 9), ft(0), ft(0)))
    (arm,) = frame.crossarms
    assert (arm.start, arm.end) == (
        Point(-ft(16), ft(0), -ft_in(7, 9)),
        Point(ft(16), ft(0), -ft_in(7, 9)),
    )
    assert (arm.count, arm.section, arm.material) == (2, Rectangle(inch(3.625), inch(9.375)), Wood)
    positions = [phase.end(TM_1A_161) for phase in frame.phases]
    assert [point.across.to(ft) for point in positions] == pytest.approx([-15.5, 0, 15.5])
    assert [isinstance(p, Point) and p.along.to(ft) for p in positions] == [0, 0, 0]
    assert [point.height.to(inch) for point in positions] == pytest.approx([-157] * 3)


def test_a_point_is_finite() -> None:
    with pytest.raises(ValueError, match="finite"):
        Point(m(math.nan), m(0), m(0))


def test_a_member_s_ends_are_apart() -> None:
    with pytest.raises(ValueError, match="two ends apart"):
        Bar(ORIGIN, ORIGIN, role=Role.CHORD)


@pytest.mark.parametrize("points", [(), (ORIGIN,)])
def test_a_chord_has_at_least_two_joints(points: tuple[Point, ...]) -> None:
    with pytest.raises(ValueError, match="two joints"):
        Chord(points)


def test_successive_chord_joints_are_apart() -> None:
    with pytest.raises(ValueError, match="joints must be apart"):
        Chord((ORIGIN, UP, UP))


def test_a_truss_keeps_its_chords_and_lists_their_bars_in_order() -> None:
    tip = Point(m(2), m(0), m(1))
    chord = Chord((WIRE, ORIGIN, UP))
    brace = Bar(ORIGIN, tip, role=Role.DIAGONAL_BRACE)
    truss = Truss(material=Steel, members=(brace, chord))
    bars = (brace, Bar(WIRE, ORIGIN, role=Role.CHORD), Bar(ORIGIN, UP, role=Role.CHORD))
    assert truss.members == (brace, chord)
    assert truss.bars == bars
    assert truss.joints == (ORIGIN, tip, WIRE, UP)
    assert replace(truss, members=(brace,)).bars == (brace,)


def test_a_section_s_sides_are_positive() -> None:
    with pytest.raises(ValueError, match="positive"):
        Rectangle(inch(3.625), inch(0))


def test_a_crossarm_has_a_beam() -> None:
    with pytest.raises(ValueError, match="needs a beam"):
        Beam(ORIGIN, UP, material=Wood, section=Rectangle(inch(3.625), inch(9.375)), count=0)


@pytest.mark.parametrize(
    ("voltage", "names", "a", "b", "c", "d", "rise_a", "rise_b"),
    [
        (69, ("Agilisaurus", "Hypsilophodon", "Lesothosaurus"), 4, 5, 7, 4.5, 14, 19),
        (115, ("Dryosaurus", "Parksosaurus", "Scutellosaurus"), 6, 7, 9, 6.5, 23, 28),
        (138, ("Orodromeus", "Thescelosaurus", "Heterodontosaurus"), 7, 8, 10, 7.5, 28, 33),
        (161, ("Zephyrosaurus", "Gasparinisaura", "Fruitadens"), 8, 9, 12, 9, 33, 38),
    ],
)
def test_rus_davit_arrangements_at_the_published_minimums(
    voltage: int,
    names: tuple[str, str, str],
    a: int,
    b: int,
    c: int,
    d: float,
    rise_a: int,
    rise_b: int,
) -> None:
    arrangements = [
        [(a, d, rise_a), (-b, d + c / 2, rise_b), (b, d + c, rise_b)],
        [(a, d, rise_a), (-b, d + c, rise_b), (b, d + c, rise_b)],
        [(a, d, rise_a), (b, d + c, rise_b), (a, d + 2 * c, rise_a)],
    ]
    for name, dimensions in zip(names, arrangements, strict=True):
        (pole,) = catalog.named(name, Structure)
        assert isinstance(pole, Pole)
        assert pole.voltages == tuple(kv(v) for v in (69, 115, 138, 161) if v <= voltage)
        assert pole.datum == PoleTop(())
        assert pole.phases == ()
        for arm, (reach, drop, rise) in zip(pole.crossarms, dimensions, strict=True):
            assert isinstance(arm, Davit)
            assert arm.reach.to(ft) == pytest.approx(reach)
            assert arm.height.to(ft) == pytest.approx(-drop)
            assert arm.minimum_rise.to(inch) == pytest.approx(rise)
            mount = arm.mount(face_radius=inch(6))
            assert mount.wire is Wire.PHASE
            assert mount.hold is Hold.SUSPENSION
            assert mount.point.across.to(ft) == pytest.approx(reach + math.copysign(0.5, reach))
            assert mount.point == Point(mount.point.across, m(0), arm.height)


@pytest.mark.parametrize("radius", [0, -1, math.inf, math.nan])
def test_a_davit_requires_a_physical_pole_radius(radius: float) -> None:
    arm = Davit(reach=ft(4), height=-ft(5), minimum_rise=inch(14))
    with pytest.raises(ValueError, match="finite and positive"):
        arm.mount(face_radius=inch(radius))


@pytest.mark.parametrize(("reach", "height", "rise"), [(0, 0, 1), (1, 0, 0), (1, math.nan, 1)])
def test_a_davit_requires_finite_dimensions_and_a_reach_and_rise(
    reach: float, height: float, rise: float
) -> None:
    with pytest.raises(ValueError, match="davit"):
        Davit(reach=ft(reach), height=ft(height), minimum_rise=inch(rise))


def test_a_truss_has_bars() -> None:
    with pytest.raises(ValueError, match="needs members"):
        Truss(material=Steel, members=())


def test_a_panel_has_a_bay() -> None:
    with pytest.raises(ValueError, match="a bay"):
        Panel(Edge(ORIGIN, UP), Bracing.CROSS, 0)


def test_an_outline_has_panels() -> None:
    with pytest.raises(ValueError, match="needs panels"):
        PanelRun(face=Face.TRANSVERSE, start=Edge(ORIGIN, UP), panels=())


@pytest.mark.parametrize(("low", "high"), [(30, 10), (-10, 10), (10, 190)])
def test_line_angles_run_from_the_smaller_within_a_half_turn(low: float, high: float) -> None:
    with pytest.raises(ValueError, match="ordered"):
        LineAngle(degrees(low), degrees(high))


@pytest.mark.parametrize(
    ("hold", "mounts", "refused"),
    [
        (Hold.V_STRING, 1, "mounts of its two strings"),
        (Hold.SUSPENSION, 2, "hangs from one string"),
        (Hold.CLAMP, 1, "clamp support fixes no strings"),
        (Hold.STRAIN, 1, "strain support fixes no strings"),
    ],
)
def test_a_support_fixes_the_strings_its_hold_takes(hold: Hold, mounts: int, refused: str) -> None:
    fixed = tuple(Point(m(i), m(0), m(1)) for i in range(mounts))
    with pytest.raises(ValueError, match=refused):
        Support(Wire.PHASE, WIRE, hold, mounts=fixed)


def test_a_support_s_strings_run_from_mounts_apart() -> None:
    with pytest.raises(ValueError, match="mounts apart"):
        Support(Wire.PHASE, WIRE, Hold.V_STRING, mounts=(UP,) * 2)


def test_a_support_s_circuits_are_numbered_from_1() -> None:
    with pytest.raises(ValueError, match="numbered from 1"):
        Support(Wire.PHASE, ORIGIN, Hold.STRAIN, circuit=0)


def test_a_suspension_support_holds_its_wire_a_string_s_design_length_below() -> None:
    hung = Support(Wire.PHASE, UP, Hold.SUSPENSION)
    assert hung.hangs
    assert hung.end(TM_1A_230_12) == UP.raised(-ft_in(6, 4))  # RUS 1728F-811, table 1


def test_a_wire_hung_from_a_suspension_support_needs_its_string_s_length() -> None:
    drawn = DiscString(hold=Hold.SUSPENSION, discs=12, diameter=mm(254), length=mm(1750))
    for string in (None, drawn):
        with pytest.raises(ValueError, match="needs its string's length"):
            Support(Wire.PHASE, UP, Hold.SUSPENSION).end(string)


def test_a_strain_string_runs_along_the_line_from_its_pin() -> None:
    pin = Support(Wire.PHASE, UP, Hold.STRAIN)
    assert pin.end(STRAIN_380_6500) == Point(m(0), m(6.5), m(1))
    assert pin.end() == UP
    across = Support(Wire.PHASE, TransversePoint(m(5), m(1)), Hold.STRAIN)
    assert across.end(STRAIN_380_6500) == across.point  # its place along the line unknown


def test_a_v_and_a_clamp_hold_their_wire_where_the_structure_does() -> None:
    v = Support(
        Wire.PHASE, WIRE, Hold.V_STRING, mounts=(Point(m(-1), m(0), m(0)), Point(m(1), m(0), m(0)))
    )
    assert (v.end(TM_1A_69), Support(Wire.SHIELD, UP, Hold.CLAMP).end()) == (WIRE, UP)
    assert v.legs == (m(math.sqrt(5)), m(math.sqrt(5)))
    assert not v.hangs


def test_a_structure_lists_its_attachments_from_the_top_down_then_left_to_right() -> None:
    with pytest.raises(ValueError, match="from the top down"):
        replace(LCRA, supports=LCRA.supports[::-1])


def test_every_listed_structure_clamps_its_shields_and_insulates_its_phases() -> None:
    astray = [
        (structure.name, str(a))
        for structure in catalog.of(Structure)
        for a in structure.supports
        if (a.hold is Hold.CLAMP) != (a.wire is Wire.SHIELD)
    ]
    assert astray == []


@pytest.mark.parametrize("tower", TRUSSED, ids=[tower.name for tower in TRUSSED])
def test_a_trussed_tower_is_steel_bars_all_joined(tower: Tower[Any]) -> None:
    graph: dict[Point, set[Point]] = {}
    for part in tower.parts:
        assert isinstance(part.construction, Truss)
        assert part.construction.material is Steel
        for bar in part.construction.bars:
            graph.setdefault(bar.start, set()).add(bar.end)
            graph.setdefault(bar.end, set()).add(bar.start)
    first = next(iter(graph))
    seen, pending = {first}, [first]
    while pending:
        for other in graph[pending.pop()] - seen:
            seen.add(other)
            pending.append(other)
    assert seen == joints(tower)


@pytest.mark.parametrize(("side", "mount_joint", "brace_joint"), [(0, 1, 2), (1, -2, -3)])
def test_a_tennet_crossarm_carries_its_strain_mount_on_the_lower_chord(
    side: int, mount_joint: int, brace_joint: int
) -> None:
    tower = APATOSAURUS
    truss = tower.crossarms[side].construction
    assert isinstance(truss, Truss)
    lower, upper = (member for member in truss.members if isinstance(member, Chord))
    assert tower.phases[side].point == lower.joints[mount_joint]
    assert Bar(upper.joints[1], lower.joints[brace_joint], role=Role.TRANSVERSE_BRACE) in truss.bars


@pytest.mark.parametrize(
    ("tower", "levels", "base_width", "height"),
    [
        (SALTASAURUS, [(8000, 40570), (11200, 30870), (9200, 21920)], 12291, 52520),
        (CAMARASAURUS, [(9100, 40570), (11900, 30870), (10500, 21920)], 14265, 54020),
    ],
    ids=["Saltasaurus", "Camarasaurus"],
)
def test_nominal_ssen_transverse_trusses_match_the_dimensioned_steelwork(
    tower: Tower[Ground], levels: list[tuple[int, int]], base_width: int, height: int
) -> None:
    assert all(
        isinstance(part.construction, Truss) and part.construction.face is Face.TRANSVERSE
        for part in tower.parts
    )
    tips = []
    for arm in tower.crossarms:
        assert isinstance(arm.construction, Truss)
        upper, lower = (member for member in arm.construction.members if isinstance(member, Chord))
        assert upper.joints[-1] == lower.joints[-1]
        tips.append(upper.joints[-1])
    assert tips == [Point(mm(x), mm(0), mm(z)) for reach, z in levels for x in (-reach, reach)]
    assert [(a.point.across, a.point.height) for a in tower.phases] == [
        (p.across, p.height) for p in tips
    ]
    assert len(tower.phases) == 6
    assert [(a.point.across, a.point.height) for a in tower.shields] == [(mm(0), mm(height))]
    assert tower.tension
    assert tower.bases == (Base(mm(0), mm(base_width)),)
    points = joints(tower)
    heels = sorted(p.across for p in points if p.height == mm(0))
    assert heels == [mm(-base_width / 2), mm(base_width / 2)]
    assert max(p.height for p in points) == mm(height)


def test_a_structure_built_higher_raises_its_supports_and_their_mounts_alike() -> None:
    for before, after in zip(LCRA.supports, LCRA.at(m(50)), strict=True):
        assert after.point == before.point.raised(m(50))
        assert after.mounts == tuple(mount.raised(m(50)) for mount in before.mounts)


def test_a_support_spread_moves_its_point_and_mounts_across_alike() -> None:
    for before in LCRA.supports:
        after = before.spread(2)
        held = zip((before.point, *before.mounts), (after.point, *after.mounts), strict=True)
        assert all(now == replace(was, across=2 * was.across) for was, now in held)


@pytest.mark.parametrize(
    "name",
    [
        "Protoceratops",
        "Centrosaurus",
        "Chasmosaurus",
        "Torosaurus",
        "Triceratops",
        "Minmi",
        "Jakapil",
        "Agilisaurus",
        "Dryosaurus",
        "Orodromeus",
        "Zephyrosaurus",
        "Hypsilophodon",
        "Parksosaurus",
        "Thescelosaurus",
        "Gasparinisaura",
        "Lesothosaurus",
        "Scutellosaurus",
        "Heterodontosaurus",
        "Fruitadens",
        "Camptosaurus",
        "Iguanodon",
        "Tenontosaurus",
        "Mantellisaurus",
        "Dysalotosaurus",
        "Leaellynasaura",
        "Rhabdodon",
        "Zalmoxes",
        "Gargoyleosaurus",
        "Pinacosaurus",
        "Euoplocephalus",
        "Ankylosaurus",
        "Eoraptor",
        "Panphagia",
    ],
)
def test_rus_frames_and_poles_are_wood_hung_below_their_pole_tops(name: str) -> None:
    (structure,) = catalog.named(name, Structure)
    assert isinstance(structure, (Frame, Pole))
    assert structure.material is Wood
    assert structure.datum == PoleTop(())
    assert all(s.point.height <= ft(0) for s in structure.supports)


@pytest.mark.parametrize(
    ("pole", "apart", "arms"),
    [(GARGOYLEOSAURUS, 6, 1), (PINACOSAURUS, 6, 2), (EUOPLOCEPHALUS, 7, 1), (ANKYLOSAURUS, 7, 2)],
    ids=lambda value: getattr(value, "name", None),
)
def test_rus_tsd_hangs_a_circuit_each_side_of_three_crossarms_a_apart(
    pole: Pole[Wood, PoleTop], apart: int, arms: int
) -> None:
    west, east = pole.circuits
    assert [a.point.across.to(ft) for a in west] == pytest.approx([-3.5, -4.5, -3.5])
    assert [a.point.height.to(ft) for a in west] == pytest.approx(
        [-0.75 - k * apart for k in range(3)]
    )
    assert [replace(a.point, across=-a.point.across) for a in east] == [a.point for a in west]
    assert {a.hold for a in pole.phases} == {Hold.SUSPENSION}
    assert pole.shields == ()
    beams = [arm for arm in pole.crossarms if isinstance(arm, Beam)]
    assert [(arm.end.across - arm.start.across, arm.count) for arm in beams] == [
        (ft(8), arms),
        (ft(10), arms),
        (ft(8), arms),
    ]
    assert len(beams) == len(pole.crossarms)
    assert pole.voltages == (kv(34.5), kv(46), kv(69))


@pytest.mark.parametrize(
    ("pole", "voltages", "apart", "reach"),
    [(EORAPTOR, (115,), 8, 4), (PANPHAGIA, (115, 138), 9, 4.5)],
    ids=lambda value: getattr(value, "name", None),
)
def test_rus_tp_holds_its_phases_on_posts_on_alternate_sides_a_apart(
    pole: Pole[Wood, PoleTop], voltages: tuple[int, ...], apart: int, reach: float
) -> None:
    (circuit,) = pole.circuits
    assert [a.hold for a in circuit] == [Hold.POST] * 3
    assert [a.point.across.to(ft) for a in circuit] == pytest.approx([reach, -reach, reach])
    assert [a.point.height.to(ft) for a in circuit] == pytest.approx(
        [-9.5 - k * apart for k in range(3)]
    )
    (shield,) = pole.shields
    assert (shield.hold, shield.point) == (Hold.CLAMP, TransversePoint(ft(0), -inch(5)))
    assert pole.voltages == tuple(kv(v) for v in voltages)


@pytest.mark.parametrize(
    ("pole", "voltage", "a", "b", "c", "d", "e", "f"),
    [
        (SATURNALIA, 69, 1.1, 1.2, 1.2, 0.7, 0.8, 1.0),
        (BURIOLESTES, 138, 1.2, 1.7, 1.3, 1.1, 1.2, 1.5),
    ],
    ids=["Saturnalia", "Buriolestes"],
)
def test_copel_post_and_ground_wire_centers_from_table_1(
    pole: Pole[Concrete, LowestPhase],
    voltage: int,
    a: float,
    b: float,
    c: float,
    d: float,
    e: float,
    f: float,
) -> None:
    assert pole.material is Concrete
    assert pole.voltages == (kv(voltage),)
    assert pole.datum == LowestPhase(())
    (circuit,) = pole.circuits
    assert [phase.hold for phase in circuit] == [Hold.POST] * 3
    assert [phase.end() for phase in circuit] == [
        TransversePoint(m(f), m(z)) for z in (2 * b, b, 0)
    ]
    upper, lower = pole.shields
    assert upper.hold == lower.hold == Hold.CLAMP
    assert upper.point.across == m(d)
    assert upper.point.height.si == pytest.approx(2 * b + c)
    assert lower.point == TransversePoint(m(e), -m(a))


@pytest.mark.parametrize(
    ("tower", "reaches", "height"),
    [
        (BRACHIOSAURUS, (-9.95, 9.95, -12.7, -7.2, 7.2, 12.7), 43.5),
        (BRACHYTRACHELOPAN, (-7, 7, -9.5, 9.5, -7.5, 7.5), 58.5),
        (
            THERIZINOSAURUS,
            (-9.95, 9.95, -12.7, -7.2, 7.2, 12.7, -14.3, -10, -5.7, 5.7, 10, 14.3),
            55.5,
        ),
        (APATOSAURUS, (-7.15, 7.15, -10.1, -4.2, 4.2, 10.1), 31.5),
        (DIPLODOCUS, (-14.2, -9.3, -4.4, 4.4, 9.3, 14.2), 28.55),
    ],
    ids=lambda value: getattr(value, "name", None),
)
def test_tennet_masts_reach_and_rise_as_drawn(
    tower: Tower[Any], reaches: tuple[float, ...], height: float
) -> None:
    assert tuple(p.point.across.si for p in tower.phases) == reaches
    bottom = min(joint.height.si for joint in joints(tower))
    top = max(joint.height.si for joint in joints(tower))
    assert bottom == -min(value.si for value in tower.datum.heights)
    assert top - bottom == pytest.approx(height)


def test_a_tennet_mast_stands_26_to_50_m_to_its_lowest_crossarm() -> None:
    datum = BRACHIOSAURUS.datum
    assert isinstance(datum, LowestCrossarm)
    assert (datum.heights[0], datum.heights[-1]) == (m(26), m(50))


def test_a_tennet_angle_mast_takes_its_wires_pull_and_a_tangent_mast_not() -> None:
    assert (DREADNOUGHTUS.tension, BRACHIOSAURUS.tension) == (True, False)


def test_a_tennet_mast_hangs_its_phases_at_their_drawn_heights() -> None:
    heights = [p.point.height.si for p in BRACHIOSAURUS.phases]
    assert heights == [6.55, 6.55, -3.91, -3.91, -3.91, -3.91]


def test_a_tennet_mast_hangs_v_strings_from_its_joints_above_its_wires() -> None:
    at = joints(BRACHIOSAURUS)
    hung = [
        (phase.hold, mount in at, mount.height > phase.point.height)
        for phase in BRACHIOSAURUS.phases
        for mount in phase.mounts
    ]
    assert hung == [(Hold.V_STRING, True, True)] * 12


def test_a_tennet_mast_hangs_its_lowest_phases_from_its_lowest_crossarm() -> None:
    lowest = THERIZINOSAURUS.phases[-6:]
    assert [(phase.hold, phase.point.height) for phase in lowest] == [(Hold.SUSPENSION, m(0))] * 6
    assert {phase.end(SUSPENSION_110_2150).height for phase in lowest} == {m(-2.15)}


def test_rus_th_230_stands_on_two_poles_19_ft_6_in_apart() -> None:
    assert TRICERATOPS.poles == (
        Point(-ft_in(9, 9), ft(0), ft(0)),
        Point(ft_in(9, 9), ft(0), ft(0)),
    )


def test_rus_th_230_holds_its_phases_on_a_double_wood_crossarm_40_ft_long() -> None:
    (arm,) = TRICERATOPS.crossarms
    assert (arm.material, arm.count, arm.end.across - arm.start.across) == (Wood, 2, ft(40))
    assert (arm.section.width, arm.section.depth) == (inch(3.625), inch(9.375))


@pytest.mark.parametrize(
    ("frame", "voltages", "below", "length", "apart", "x_brace", "knee"),
    [  # USBR Transmission Line Design Manual, figures 59 and 60: A, L, Z and P
        (STYRACOSAURUS, (69,), ft_in(6, 6), 21, 10, 4, None),
        (PACHYRHINOSAURUS, (115,), ft_in(6, 6), 25, 12, 6, None),
        (PENTACERATOPS, (138,), ft(7), 29, 14, 9, None),
        (EINIOSAURUS, (161,), ft(8), 35, 17, 9, None),
        (KOSMOCERATOPS, (69, 115), ft_in(8, 2), 25, 12, 6, 6),
        (NASUTOCERATOPS, (138,), ft(7), 29, 14, 9, 7),
        (DIABLOCERATOPS, (161,), ft(8), 35, 17, 9, 8),
    ],
    ids=lambda value: getattr(value, "name", None),
)
def test_usbr_h_frames_take_their_table_s_dimensions(
    frame: Frame[Wood, PoleTop],
    voltages: tuple[int, ...],
    below: Length,
    length: int,
    apart: int,
    x_brace: int,
    knee: int | None,
) -> None:
    assert frame.voltages == tuple(kv(v) for v in voltages)
    (arm,) = frame.crossarms
    assert (arm.end.across - arm.start.across, arm.start.height, arm.count) == (
        ft(length),
        -below,
        2,
    )
    assert frame.poles == (Point(-ft(apart) / 2, ft(0), ft(0)), Point(ft(apart) / 2, ft(0), ft(0)))
    assert [s.point.across for s in frame.phases] == [-ft(apart), ft(0), ft(apart)]  # figs. 73, 74
    assert {s.point.height for s in frame.phases} == {-below}
    assert {s.point for s in frame.shields} == set(frame.poles)
    crossing = [b for b in frame.braces if abs(b.end.across - b.start.across) == ft(apart)]
    assert {b.start.height for b in crossing} == {-below - ft(x_brace)}
    assert {b.start.height - b.end.height for b in crossing} == {ft(apart)}  # at 45°
    knees = [b for b in frame.braces if b not in crossing]
    assert {b.start.height + below for b in knees} == (set() if knee is None else {ft(knee)})
    assert {b.end for b in knees} <= {s.point for s in frame.phases}


def test_usbr_230_kv_h_frames_hang_their_outer_phases_11_ft_past_their_poles() -> None:
    for frame in (UTAHCERATOPS, ACHELOUSAURUS):  # pp. 214-219, figures 95 to 97
        assert frame.phases[-1].point.across - frame.poles[-1].across == ft(11)
        (arm,) = frame.crossarms
        assert (arm.section, arm.count, arm.start.height) == (
            Rectangle(inch(3.125), inch(10.5)),
            2,
            -ft(10),
        )
        assert {s.point.height for s in frame.shields} == {ft_in(0, 6)}
    knees = [b for b in ACHELOUSAURUS.braces if abs(b.end.across - b.start.across) == ft(11)]
    rises = [math.degrees(math.atan2((b.start.height - b.end.height).si, ft(11).si)) for b in knees]
    assert rises == pytest.approx([37 + 41 / 60] * 4, abs=0.02)  # figure 97: 2.591 m over 3.353 m
    assert all(b.end in {s.point for s in ACHELOUSAURUS.phases} for b in knees)
    assert UTAHCERATOPS.braces == ACHELOUSAURUS.braces[4:]


def test_lcra_crossarms_end_70_ft_10_in_out() -> None:
    tips = {
        arm.construction.panels[-1].edge.start.across
        for arm in LCRA.crossarms
        if isinstance(arm.construction, PanelRun)
    }
    assert tips == {-ft_in(70, 10), ft_in(70, 10)}


def test_lcra_peaks_end_at_its_shield_wires() -> None:
    peaks = {
        peak.construction.panels[-1].edge.start
        for peak in LCRA.peaks
        if isinstance(peak.construction, PanelRun)
    }
    assert peaks == {a.point for a in LCRA.shields}


def test_lcra_hangs_its_phases_19_ft_6_in_below_its_datum() -> None:
    assert {a.point.height for a in LCRA.phases} == {-ft_in(19, 6)}


def test_lcra_hangs_each_phase_on_a_v_its_34_disc_strings_fit() -> None:
    assert [(phase.hold, len(phase.mounts)) for phase in LCRA.phases] == [(Hold.V_STRING, 2)] * 3
    assert SUSPENSION_765_34.length is not None
    assert all(SUSPENSION_765_34.length <= leg for phase in LCRA.phases for leg in phase.legs)


def test_each_catalog_structure_has_one_unique_genus() -> None:
    for structure in catalog.of(Structure):
        assert structure.names == (structure.name,) == (structure.title,)
        assert structure.name.isalpha()
        assert structure.name.istitle()
        assert catalog.named(structure.name.lower(), Structure) == (structure,)


def test_a_structure_of_one_circuit_groups_all_its_phases() -> None:
    assert TRICERATOPS.circuits == (TRICERATOPS.phases,)


def test_a_two_circuit_mast_has_a_circuit_each_side_of_its_centerline() -> None:
    west, east = BRACHIOSAURUS.circuits
    assert [a.point.across < m(0) for a in west] == [True] * 3
    assert [a.point.across > m(0) for a in east] == [True] * 3


def test_a_mast_whose_drawing_does_not_settle_its_circuits_has_none() -> None:
    tower = replace(
        BRACHIOSAURUS,
        supports=tuple(replace(a, circuit=None) for a in BRACHIOSAURUS.supports),
    )
    with pytest.raises(Missing, match="does not settle its circuits"):
        _ = tower.circuits


def test_a_structure_s_circuits_are_numbered_without_gaps() -> None:
    first, *rest = TRICERATOPS.phases
    with pytest.raises(ValueError, match="numbered from 1 without gaps"):
        replace(TRICERATOPS, supports=(*TRICERATOPS.shields, replace(first, circuit=3), *rest))


def test_eirgrid_intermediate_wire_axes_follow_the_dimensioned_insulator_arrangement() -> None:
    left, right = DEINONYCHUS.shields
    centre, west, east = DEINONYCHUS.phases
    assert right.point.across - left.point.across == mm(13500)
    assert east.point.across - west.point.across == mm(19000)
    assert centre.point.across == mm(0)
    assert (left.point.height - centre.point.height).to(mm) == pytest.approx(3650)
    assert east.point.height == west.point.height
    assert (left.point.height - west.end(SUSPENSION_400_4060).height).to(mm) == pytest.approx(9650)
    assert (centre.hold, len(centre.mounts)) == (Hold.V_STRING, 2)
    assert (west.hold, west.mounts) == (Hold.SUSPENSION, ())


def test_utahraptor_takes_its_outer_phases_pull_and_holds_three_jumpers() -> None:
    assert [a.hold for a in UTAHRAPTOR.shields] == [Hold.CLAMP, Hold.CLAMP]
    assert [(p.hold, p.point.across) for p in UTAHRAPTOR.phases] == [
        (Hold.STRAIN, m(-9.5)),
        (Hold.STRAIN, m(9.5)),
    ]
    jumpers = UTAHRAPTOR.jumpers
    assert [(j.hold, len(j.mounts)) for j in jumpers] == [
        (Hold.V_STRING, 2),
        (Hold.SUSPENSION, 1),
        (Hold.SUSPENSION, 1),
    ]
    assert [j.end().height for j in jumpers] == [m(29.15), m(24.40), m(24.40)]


def test_a_davit_pole_fitted_to_a_pole_holds_each_phase_its_reach_from_the_face() -> None:
    davits = [arm for arm in AGILISAURUS.crossarms if isinstance(arm, Davit)]
    fitted = AGILISAURUS.fitted(inch(4))
    found = [(a.point.across, a.point.height, a.hold) for a in fitted.phases]
    expected = [
        (arm.reach + (inch(4) if arm.reach.si > 0 else -inch(4)), arm.height, Hold.SUSPENSION)
        for arm in davits
    ]
    assert found == sorted(expected, key=lambda p: (-p[1].si, p[0].si))
    assert {arm: radius.si for arm, radius in fitted.davit_radii.items()} == pytest.approx(
        {arm: inch(4).si for arm in davits}
    )
    assert fitted.fitted(inch(6)) == fitted  # its davits are located


def test_changing_a_vertical_string_lowers_all_three_wires_together() -> None:
    short = [phase.end(TM_1A_69) for phase in PROTOCERATOPS.phases]
    long = [phase.end(TM_2B_69) for phase in PROTOCERATOPS.phases]
    assert [(a.height - b.height).to(inch) for a, b in zip(short, long, strict=True)] == (
        pytest.approx([3, 3, 3])
    )
    assert [a.across for a in short] == [b.across for b in long]


def test_a_davit_pole_holds_its_phases_once_fitted_to_a_pole() -> None:
    profile = AGILISAURUS.reference_pole
    assert profile is not None
    assert profile.radius(ft(0)).to(inch) == pytest.approx(27 / math.tau)
    assert profile.radius(ft(54)).to(inch) == pytest.approx(48 / math.tau)
    assert AGILISAURUS.phases == ()
    assert len(AGILISAURUS.unlocated) == 3
    pole = AGILISAURUS.fitted(profile)
    assert (len(pole.phases), pole.unlocated) == (3, ())
    assert AGILISAURUS.reference_installation == pole


def test_every_catalog_installation_holds_three_six_or_twelve_phases() -> None:
    for design in catalog.of(Structure):
        stand = design.reference_installation
        held = max(len(stand.phases), len(stand.jumpers))
        assert held in (3, 6, 12), design.name


def test_structure_ratings_use_one_based_circuit_numbers() -> None:
    assert GALLIMIMUS.rated() == GALLIMIMUS.voltages
    assert GALLIMIMUS.rated(3) == (kv(110),)
    assert TRICERATOPS.rated(1) == TRICERATOPS.voltages
    for structure, invalid in ((GALLIMIMUS, 0), (GALLIMIMUS, 5), (TRICERATOPS, 2)):
        with pytest.raises(ValueError, match=f"no circuit {invalid}"):
            structure.rated(invalid)


def test_a_mixed_voltage_mast_s_circuits_take_the_strings_of_their_voltages() -> None:
    assert tuple(len(c) for c in THERIZINOSAURUS.circuits) == (3, 3, 3, 3)
    assert GALLIMIMUS.circuit_voltages == (kv(380), kv(380), kv(110), kv(110))

    def line(*strings: DiscString | object) -> Line:
        circuits = tuple(
            Circuit.uniform(
                DRAKE,
                at=supports,
                strung=Strung(kn(28), celsius(15)),
                insulator=string,  # type: ignore[arg-type]
                voltage=voltage,
            )
            for supports, string, voltage in zip(
                GALLIMIMUS.circuits, strings, GALLIMIMUS.circuit_voltages, strict=True
            )
        )
        return Line(
            structure=GALLIMIMUS,
            height=GALLIMIMUS.datum.heights[0],
            span=m(300),
            circuits=circuits,
            shields=(),
            earth=Earth(ohm_m(100), 10),
        )

    matched = line(STRAIN_380_6500, STRAIN_380_6500, STRAIN_110_3650, STRAIN_110_3650)
    high, _, low, _ = matched.circuits
    crossed = replace(
        high, phases=(*high.phases[:2], replace(high.phases[2], supports=low.phases[2].supports))
    )
    (violation,) = limits.voltage_violations(replace(matched, circuits=(crossed,)))
    assert "circuit 3 is rated for 110 kV" in violation
    assert "380 kV" in violation

    assert limits.voltage_violations(matched) == ()
    assert (
        len(
            limits.voltage_violations(
                line(STRAIN_110_3650, STRAIN_380_6500, STRAIN_110_3650, STRAIN_110_3650)
            )
        )
        == 1
    )
