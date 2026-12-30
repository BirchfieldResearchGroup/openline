"""Partial user drawings retain their schematic axes without a physical inventory."""

import math
from dataclasses import replace
from typing import Any

import pytest

from openline import catalog, drawing, geometry
from openline import units as u
from openline.catalog.structures.frame import TRICERATOPS
from openline.catalog.structures.pole import (
    AGILISAURUS,
    BURIOLESTES,
    CAMPTOSAURUS,
    DYSALOTOSAURUS,
    EORAPTOR,
    EUOPLOCEPHALUS,
    GARGOYLEOSAURUS,
    JAKAPIL,
    MINMI,
    PANPHAGIA,
    RHABDODON,
    SATURNALIA,
    TENONTOSAURUS,
)
from openline.catalog.structures.tower import (
    ALAMOSAURUS,
    AMARGASAURUS,
    CAMARASAURUS,
    RAPETOSAURUS,
    SALTASAURUS,
)
from openline.drawing import _elevation
from openline.environment import Earth
from openline.lines import Line
from openline.materials import Steel, Wood
from openline.records import Missing
from openline.structures import Ground, Pole, Structure, Tower
from openline.structures.geometry import Face, Point
from openline.structures.members import Beam, Davit, Truss
from openline.structures.panels import Base
from openline.structures.solids import Prism, Tube


def installed(structure: Structure[Any], height: u.Length) -> geometry.Assembly:
    return geometry.assemble(
        Line(
            structure=structure,
            height=height,
            span=u.m(250),
            circuits=(),
            shields=(),
            earth=Earth(u.ohm_m(100), 10),
        )
    )


@pytest.mark.parametrize(
    ("tower", "width"),
    [
        (AMARGASAURUS, 10323),
        (SALTASAURUS, 12291),
        (CAMARASAURUS, 14265),
        (RAPETOSAURUS, 22507),
        (ALAMOSAURUS, 22507),
    ],
)
def test_square_over_heels_locates_only_the_ground_points(tower: Tower[Any], width: int) -> None:
    model = geometry.assemble(replace(tower, inventory=None))
    half = u.mm(width) / 2
    heels = [i.shape for i in model.items if i.group == "Bases" and i.face is None]
    assert len(heels) == 4
    assert set(heels) == {Point(x, y, u.m(0)) for x in (-half, half) for y in (-half, half)}
    if tower in (SALTASAURUS, CAMARASAURUS):
        assert all(i.face is Face.TRANSVERSE for i in model.items if i.group != "Bases")


def test_base_variants_are_selected_at_the_installed_height() -> None:
    base = Base(u.m(3), u.m(16))
    tower = replace(
        SALTASAURUS,
        inventory=None,
        datum=Ground((u.m(0), u.m(3), u.m(6))),
        bases=(*SALTASAURUS.bases, base),
    )
    assert all(p.height == u.m(-3) for p in base.heels)
    model = installed(tower, u.m(3))
    heels = [i.shape for i in model.items if i.group == "Bases" and i.station == u.m(0)]
    assert heels == [p.raised(u.m(3)) for p in base.heels]
    assert not any(i.group == "Bases" for i in installed(tower, u.m(6)).items)


def test_planar_masts_retain_one_working_plane_for_members_and_supports() -> None:
    planar = [
        t
        for t in catalog.of(Tower)
        if t.parts
        and all(isinstance(p.construction, Truss) and p.construction.face is None for p in t.parts)
    ]
    assert len(planar) == 19
    for tower in planar:
        for item in geometry.assemble(replace(tower, inventory=None)).items:
            if isinstance(item.shape, Point):
                assert item.shape.along == u.m(0)
            elif isinstance(item.shape, geometry.Segment):
                assert item.shape.start.along == item.shape.end.along == u.m(0)


@pytest.mark.parametrize(("pole", "a", "b"), [(MINMI, 42, 72), (JAKAPIL, 54, 84)])
def test_ts_pair_locations_follow_the_bolt_dimensions(pole: Pole[Any, Any], a: int, b: int) -> None:
    for member, depth, length in zip(pole.crossarms, (a, a + b), (8, 10), strict=True):
        assert isinstance(member, Beam)
        assert member.count == 2
        assert member.spacing is None
        assert member.start.distance(member.end) == pytest.approx(u.ft(length).si)
        assert member.start.height.to(u.inch) == pytest.approx(-depth)
    assert [brace.start.across.to(u.inch) for brace in pole.braces] == pytest.approx([-42, -30, 30])
    assert [(br.start.height - br.end.height).to(u.inch) for br in pole.braces] == pytest.approx(
        [28, 18, 18]
    )


def test_reference_tapers_and_davit_reaches_use_their_documented_levels() -> None:
    poles = [replace(s, inventory=None) for s in catalog.of(Pole) if s.reference_pole]
    assert len(poles) == 12
    for pole in poles:
        profile = pole.reference_pole
        assert profile is not None
        assert pole.profile is None
        fitted = pole.fitted(profile)
        assert fitted.profile == profile
        assert fitted.reference_pole is None
        assembly = geometry.assemble(pole)
        assert assembly.items == geometry.assemble(fitted).items
        (shaft,) = [i for i in assembly.items if i.group == "Poles"]
        assert shaft.material is Wood
        assert isinstance(shaft.shape, Tube)
        assert [p.height for p in shaft.shape.path] == [u.ft(0), -u.ft(54)]
        assert [r.to(u.inch) * math.tau for r in shaft.shape.radii] == pytest.approx([27, 48])
        davits = [i for i in assembly.items if i.name == "davit"]
        for arm, item in zip(pole.crossarms, davits, strict=True):
            assert isinstance(arm, Davit)
            assert isinstance(item.shape, geometry.Segment)
            assert item.material is Steel
            root, tip = item.shape.start, item.shape.end
            assert tip.height == arm.height
            assert root.height == arm.height - arm.minimum_rise
            assert abs(root.across) == profile.radius(-root.height)
            assert abs(tip.across) == profile.radius(-arm.height) + abs(arm.reach)
        (front,) = _elevation.plan(fitted).views
        assert front.bounds.bottom == profile.depth.si
        assert front.ground is None


def test_local_radius_alone_does_not_specify_a_shaft() -> None:
    local = replace(AGILISAURUS, inventory=None).fitted(u.inch(5))
    assert local.profile is local.reference_pole is None
    assert all(not isinstance(i.shape, Tube) for i in geometry.assemble(local).items)
    profile = AGILISAURUS.reference_pole
    assert profile is not None
    with pytest.raises(ValueError, match="pole-top"):
        SATURNALIA.fitted(profile)
    with pytest.raises(ValueError, match="tabulated"):
        AGILISAURUS.fitted(replace(profile, depth=u.ft(7)))


@pytest.mark.parametrize("feet", [40, 54, 56])
def test_installed_profile_stops_at_grade_or_last_measurement(feet: int) -> None:
    pole = replace(AGILISAURUS, inventory=None).reference_installation
    profile = pole.profile
    assert profile is not None
    height = u.ft(feet)
    model = installed(pole, height)
    depth = min(height, profile.depth)
    shapes = [i.shape for i in model.items if i.group == "Poles" and i.station == u.m(0)]
    (shaft,) = [s for s in shapes if isinstance(s, Tube)]
    assert [p.height for p in shaft.path] == [height, height - depth]
    assert shaft.radii == (profile.radius(u.m(0)), profile.radius(depth))
    if height > depth:
        (axis,) = [s for s in shapes if isinstance(s, geometry.Segment)]
        assert axis.start.height == u.m(0)
        assert axis.end == shaft.path[1]
    else:
        assert shapes == [shaft]


def test_a_specified_pair_has_distinct_axes_and_each_section_has_its_own_width() -> None:
    (arm,) = TRICERATOPS.crossarms
    with pytest.raises(ValueError, match="spacing"):
        replace(arm, spacing=arm.section.width / 2)
    frame = replace(TRICERATOPS, inventory=None, crossarms=(replace(arm, spacing=u.m(0.4)),))
    beams = [i for i in geometry.assemble(frame).items if i.name == "beam"]
    for item, offset in zip(beams, (-0.2, 0.2), strict=True):
        assert item.axis is not None
        assert item.axis.start.along == item.axis.end.along == u.m(offset)
        assert isinstance(item.shape, Prism)
        p, q, r, _ = item.shape.first
        assert p.distance(q) == pytest.approx(arm.section.width.si)
        assert q.distance(r) == pytest.approx(arm.section.depth.si)
        assert p.distance(item.shape.last[0]) == pytest.approx(arm.start.distance(arm.end))
    _, side = _elevation.plan(frame).views
    assert side.bounds.width == pytest.approx(0.4 + arm.section.width.si)


@pytest.mark.parametrize(
    "pole",
    [
        CAMPTOSAURUS,
        TENONTOSAURUS,
        DYSALOTOSAURUS,
        RHABDODON,
        EORAPTOR,
        PANPHAGIA,
        GARGOYLEOSAURUS,
        EUOPLOCEPHALUS,
    ],
)
def test_upright_axis_is_known_but_pole_face_offsets_are_not(pole: Pole[Any, Any]) -> None:
    pole = replace(pole, inventory=None)
    model = geometry.assemble(pole)
    (shaft,) = [i for i in model.items if i.face is None]
    assert isinstance(shaft.shape, geometry.Segment)
    assert shaft.group == "Poles"
    assert shaft.shape.end.height == u.m(0)
    assert shaft.shape.start.height <= min(p.point.height for p in pole.phases)
    assert drawing.elevation(pole).svg()
    with pytest.raises(Missing, match="spatial"):
        drawing.plan(pole)


@pytest.mark.parametrize("pole", [SATURNALIA, BURIOLESTES])
def test_post_levels_alone_locate_no_longitudinal_offset(pole: Pole[Any, Any]) -> None:
    pole = replace(pole, inventory=None)
    model = geometry.assemble(pole)
    assert all(i.face is Face.TRANSVERSE for i in model.items)
    (axis,) = [i.shape for i in model.items if i.group == "Poles"]
    assert isinstance(axis, geometry.Segment)
    assert axis.start.height == pole.phases[-1].point.height
    assert axis.end.height == pole.phases[0].point.height
