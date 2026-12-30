"""Patagotitan tower geometry, line assembly and catalog matching."""

from collections import Counter
from dataclasses import replace
from math import pi, sin

import numpy as np
import pytest
from numpy.typing import NDArray

from openline import catalog, electrical, geometry, matching, mechanical
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.damper import STOCKBRIDGE_1_2
from openline.catalog.hardware.disc_string import SUSPENSION_765_34, SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V, Y2VS050S1845
from openline.catalog.structures.tower import PATAGOTITAN
from openline.environment import Earth
from openline.hardware import Damper, Spacer, bundled
from openline.lines import At, Circuit, Line, Phase, Shield, Strung
from openline.matching import candidates
from openline.materials import Concrete, Glass, Steel, StructuralSteel
from openline.records import Missing
from openline.structures import Tower
from openline.structures.attachments import OnMember, Stay
from openline.structures.components import Owner
from openline.structures.geometry import Point
from openline.structures.schedule import Schedule
from openline.structures.sections import EqualAngle, Pipe
from openline.structures.solids import Bolt, Cylinder, Prism, Revolution, Tube
from openline.structures.supports import Hold, VSeat
from sources.openline.patagotitan.builder import _drawing, equipment


def test_equipment_design_is_independent_of_drawing_captions() -> None:
    raw = _drawing.inventory("patagotitan")
    renamed = replace(
        raw,
        components=tuple(replace(c, name="New label", group="New group") for c in raw.components),
    )
    original = equipment.components(raw, PATAGOTITAN.supports)
    revised = equipment.components(renamed, PATAGOTITAN.supports)
    assert len(original) == len(raw.components)
    for before, after in zip(original, revised, strict=True):
        assert replace(after, name=before.name, group=before.group) == before


def test_catalog_identity_and_geometry() -> None:
    tower = PATAGOTITAN
    assert type(tower) is Tower
    assert catalog.resolve("structures.tower.PATAGOTITAN") is tower
    assert catalog.reference(tower) == "structures.tower.PATAGOTITAN"
    assert catalog.named("Patagotitan", Tower) == (tower,)
    assert tower in catalog.of(Tower)
    assert tower.voltages == (u.kv(765),)
    assert tower.datum.heights == (u.m(0),)
    assert tower.bases[0].width == u.m(11.2)
    assert tower.envelope is not None
    assert tower.envelope.width.si == pytest.approx(36.53045930182)
    assert tower.envelope.top == u.m(47.414)
    assert [s.point.across.si for s in tower.phases] == [-13.716, 0, 13.716]
    assert [s.point.height.si for s in tower.phases] == pytest.approx([32.685422059] * 3)
    assert [s.point.across.si for s in tower.shields] == [-11, 11]
    assert all(s.point.height == u.m(47.18) for s in tower.shields)
    assert len(tower.legs) == 4
    assert len(tower.peaks) == 2
    assert "BodyBracing, 164 angles" in str(tower)


def test_the_angle_schedule_uses_unrounded_sections_and_cut_faces() -> None:
    schedules = PATAGOTITAN.schedules
    assert [len(s.pieces) for s in schedules] == [2, 2, 2, 2, 164, 144, 176, 44, 44]
    assert all(issubclass(s.material, Steel) and s.density == u.kg_per_m3(7850) for s in schedules)
    pieces = {p.mark: p for s in schedules for p in s.pieces}
    assert len(pieces) == 580
    assert len({p.section for p in pieces.values()}) == 23
    assert Counter(p.role for p in pieces.values()) == {"chord": 44, "brace": 500, "strut": 36}
    assert sum(s.cut_length.si for s in schedules) == pytest.approx(1836.034101567, abs=1e-6)
    assert sum(s.mass.to(u.kg) for s in schedules) == pytest.approx(52774.47335379, abs=1e-5)

    brace = pieces["BO001"]
    assert isinstance(brace.section, EqualAngle)
    assert brace.section.leg == u.mm(180)
    assert brace.section.thickness == u.mm(15)
    assert brace.section.area.si == pytest.approx(0.005175)
    assert brace.cut.si == pytest.approx(1.26623219439)
    assert (brace.working_length - brace.cut).to(u.mm) == pytest.approx(60)
    assert isinstance(brace.solid, Prism)
    assert len(brace.solid.first) == len(brace.solid.last) == 6


def _xyz(p: Point) -> NDArray[np.float64]:
    return np.array([p.across.si, p.along.si, p.height.si])


def test_all_assembled_cuts_carry_the_scheduled_angle_and_centroid() -> None:
    tower = PATAGOTITAN
    installed = {i.mark: i for i in geometry.assemble(tower).items if i.mark in tower.pieces}
    assert installed.keys() == tower.pieces.keys()
    for mark, piece in tower.pieces.items():
        item = installed[mark]
        assert item.axis == geometry.Segment(piece.start, piece.end)
        assert item.shape == piece.solid
        assert isinstance(item.shape, Prism)
        assert isinstance(piece.section, EqualAngle)
        b, t = piece.section.leg.si, piece.section.thickness.si
        start = _xyz(piece.start)
        axis = (_xyz(piece.end) - start) / piece.working_length.si
        # Project the drawn corners into the normal plane. Oblique cuts
        # can change the axial position of a corner.
        corners = np.array([_xyz(p) for p in item.shape.first]) - start
        corners -= np.outer(corners @ axis, axis)
        heel = corners[0]
        legs = (corners[[1, -1]] - heel) / b
        assert np.allclose(legs @ legs.T, np.eye(2), atol=1e-9, rtol=0), mark
        outline = np.array([[0, 0], [b, 0], [b, t], [t, t], [t, b], [0, b]])
        assert np.allclose(heel + outline @ legs, corners, atol=1e-10, rtol=0), mark
        # Add the two rectangles and subtract the overlap at the heel.
        c = (b * b + b * t - t * t) / (2 * (2 * b - t))
        for station in (u.m(0), piece.working_length):
            center = start + axis * station.si + heel + c * legs.sum(axis=0)
            assert np.allclose(_xyz(piece.centroid(station)), center, atol=1e-9, rtol=0), mark


def test_climbing_runs_follow_the_supported_leg_and_fork_stations() -> None:
    tower = PATAGOTITAN
    counts: Counter[str] = Counter()
    for part in tower.components.values():
        if part.name not in ("step bolt", "guard arm", "guard plate"):
            assert not isinstance(part.attachment, OnMember)
            continue
        mount = part.attachment
        assert isinstance(mount, OnMember)
        member = tower.pieces[mount.member]
        assert member.role == "chord"
        counts[member.mark] += 1
        start, end = _xyz(member.start), _xyz(member.end)
        station = start + (end - start) * mount.station.si / member.working_length.si
        shape = part.shapes[0]
        if part.name == "step bolt":
            assert isinstance(shape, Cylinder)
            direction = (_xyz(shape.end) - _xyz(shape.start)) / 0.210
            assert np.allclose(
                station - _xyz(shape.start),
                0.045 * direction + 0.055 * direction[[1, 0, 2]],
                atol=1e-10,
                rtol=0,
            )
        else:
            assert isinstance(shape, Prism)
            if part.name == "guard arm":
                base = _xyz(shape.first[0])
            else:
                base = np.mean([_xyz(p) for p in shape.first], axis=0) + np.array([0, 0, 0.050])
            assert station[2] == pytest.approx(4.4)
            assert sorted(abs(station - base)) == pytest.approx([0, 0.002, 0.100], abs=1e-9)
    assert counts == {
        "LE001": 15,
        "LE003": 4,
        "LE005": 4,
        "LE007": 15,
        "LE002": 32,
        "LE008": 32,
        "FO003": 22,
        "FO015": 22,
        "FO004": 16,
        "FO016": 16,
    }


def test_component_marks_and_shapes() -> None:
    components = PATAGOTITAN.components
    shapes = [shape for part in components.values() for shape in part.shapes]
    assert len(components) == 5283
    assert all(mark == part.mark for mark, part in components.items())
    assert len(shapes) == 15027
    assert Counter(map(type, shapes)) == {
        Bolt: 2912,
        Prism: 10482,
        Cylinder: 202,
        Revolution: 1016,
        Tube: 415,
    }
    names = Counter(i.name for i in components.values())
    assert names["drilled pier"] == 4
    assert names["step bolt"] == 162
    assert names["guard arm"] == 8
    assert names["gusset"] == 500
    assert names["sleeve"] == 334
    assert names["gusset tube"] == 40
    assert names["disc"] == 210
    assert not names["shed envelope"]
    assert not names["string core"]
    assert names["clamp"] == 18
    assert names["armour rod"] == 216
    assert names["grading ring"] == names["bundle shield ring"] == 6
    assert names["damper cable"] == 8
    assert names["damper weight"] == 16
    assert names["wire stub"] == 20
    assert all(len(c.shapes) == 5 for c in components.values() if c.name == "clamp")
    for index, phase in enumerate("ABC", start=2):
        installed = [c for c in components.values() if c.phase == phase]
        assert {c.support for c in installed} == {index}
        assembly = Counter(i.name for i in installed)
        assert assembly.total() == 197
        assert assembly["insulated stay"] == 4
        assert assembly["bundle yoke"] == assembly["yoke neck"] == 1
        assert assembly["socket clevis"] == assembly["socket barrel"] == 2
        assert assembly["grading ring"] == assembly["bundle shield ring"] == 2
        assert assembly["clamp"] == assembly["wire stub"] == 6
        assert assembly["disc"] == 70
    rings = [s for s in shapes if isinstance(s, Tube) and s.closed]
    assert len(rings) == 12
    assert {s.radii[0] for s in rings} == {u.mm(28), u.mm(30)}
    bolts = [s for s in shapes if isinstance(s, Bolt)]
    assert all(b.grip.si > 0 for b in bolts)
    assert Counter(round(b.diameter.to(u.mm)) for b in bolts) == {
        12: 84,
        16: 2208,
        18: 36,
        20: 456,
        24: 128,
    }


def test_bearing_faces_and_ends_belong_to_one_bolt() -> None:
    def center(face: tuple[Point, ...]) -> Point:
        return Point(
            u.m(sum(p.across.si for p in face) / len(face)),
            u.m(sum(p.along.si for p in face) / len(face)),
            u.m(sum(p.height.si for p in face) / len(face)),
        )

    for mark in ("bolt-1", "bolt-100", "bolt-1600", "bolt-2912"):
        grip, head, nut, tail = PATAGOTITAN.components[mark].shapes
        assert isinstance(grip, Bolt)
        assert isinstance(head, Prism)
        assert isinstance(nut, Prism)
        assert isinstance(tail, Prism)
        diameter = grip.diameter.si
        assert center(head.first).distance(grip.start) < 1e-12
        assert center(nut.first).distance(grip.end) < 1e-12
        assert center(nut.last).distance(center(tail.first)) < 1e-12
        assert center(head.last).distance(center(tail.last)) == pytest.approx(
            grip.grip.si + (0.70 + 1.35) * diameter
        )
        for end, sides, depth, radius in (
            (head, 6, 0.70, 0.89),
            (nut, 6, 0.95, 0.89),
            (tail, 5, 0.40, 0.50),
        ):
            assert len(end.first) == sides
            assert end.first[0].distance(end.last[0]) == pytest.approx(depth * diameter)
            assert end.first[0].distance(center(end.first)) == pytest.approx(radius * diameter)


def test_catalog_damper_reproduces_every_drawn_stub_assembly() -> None:
    def placed(origin: Point, p: Point) -> Point:
        return Point(origin.across + p.across, origin.along + p.along, origin.height + p.height)

    fitting = STOCKBRIDGE_1_2
    clamp, cable, *weights = fitting.shapes
    assert isinstance(clamp, Prism)
    assert isinstance(cable, Tube)
    stubs = [p for p in PATAGOTITAN.components.values() if p.owner is Owner.DAMPER]
    assert len(stubs) == 32
    assert all(p.fitting is fitting for p in stubs)
    for i, station in enumerate((-0.95, -1.75, 0.95, 1.75) * 2, start=1):
        drawn_clamp, drawn_cable, *drawn_weights = (p.shapes[0] for p in stubs[4 * i - 4 : 4 * i])
        assert isinstance(drawn_clamp, Prism)
        assert isinstance(drawn_cable, Tube)
        origin = drawn_cable.path[2].raised(u.mm(85))
        assert origin.along.si == pytest.approx(station)
        assert cable.radii == drawn_cable.radii
        local = clamp.first + clamp.last + cable.path
        drawn = drawn_clamp.first + drawn_clamp.last + drawn_cable.path
        for a, b in zip(local, drawn, strict=True):
            assert placed(origin, a).distance(b) < 1e-9
        for weight, trace in zip(weights, drawn_weights, strict=True):
            assert isinstance(weight, Revolution)
            assert isinstance(trace, Tube)
            sign = 1 if weight.end.along > weight.start.along else -1
            assert tuple(r for r, _ in weight.profile[1:-1]) == trace.radii
            for (_, offset), p in zip(weight.profile[1:-1], trace.path, strict=True):
                center = replace(weight.start, along=weight.start.along + sign * offset)
                assert placed(origin, center).distance(p) < 1e-9


def test_joint_inventory_retains_documented_incidences_and_unique_bolt_groups() -> None:
    tower = PATAGOTITAN
    joints = tower.connections
    assert len(joints) == 704
    assert sum(j.mark.startswith("J") for j in joints) == 680
    pieces = {p.mark: p for s in tower.schedules for p in s.pieces}
    participants = {i.member for j in joints for i in j.members}
    assert set(pieces) == participants
    assert all((i.station is not None) == (i.at == "through") for j in joints for i in j.members)
    for i, (x, z) in enumerate(
        ((-1.655, 22.48), (-1.655, 22.08), (1.655, 22.48), (1.655, 22.08)), start=25
    ):
        strut = pieces[f"BO{i:03}"]
        assert strut.role == "strut"
        assert strut.start == Point(u.m(x), u.m(-1.68), u.m(z))
        assert strut.end == Point(u.m(x), u.m(1.68), u.m(z))
    bolts = [mark for j in joints for mark in j.bolts]
    assert len(bolts) == len(set(bolts)) == 2912
    assert set(bolts) == {
        c.mark for c in tower.components.values() if any(isinstance(s, Bolt) for s in c.shapes)
    }
    from openline.structures.drilling import conflicts

    assert sum(len(j.holes) for j in joints) == 5988
    assert not conflicts(tower)
    for j in joints:
        bored = {(h.bolt, h.part) for h in j.holes}
        intended = {
            (key, name) for g in j.bolt_groups for key in g.bolts for name in (*g.parts, *g.members)
        }
        assert bored == intended
        assert all(i.welds or any(i.member in g.members for g in j.bolt_groups) for i in j.members)
        for h in j.holes:
            assert h.bolt
            shank = tower.components[h.bolt].shapes[0]
            assert isinstance(shank, Bolt)
            assert h.fits(shank)
            assert h.diameter == shank.diameter + u.mm(2)
        for mark in j.bolts:
            bolt = tower.components[mark].shapes[0]
            assert isinstance(bolt, Bolt)
            axis = _xyz(bolt.end) - _xyz(bolt.start)
            faces = sorted(
                (
                    (float((_xyz(h.start) - _xyz(bolt.start)) @ axis), h)
                    for h in j.holes
                    if h.bolt == mark
                ),
                key=lambda item: item[0],
            )
            point = bolt.start
            for _, hole in faces:
                assert point.distance(hole.start) < 1e-8
                point = hole.end
            assert point.distance(bolt.end) < 1e-8
    clip = next(j for j in joints if j.mark == "J0029")
    (group,) = clip.bolt_groups
    assert group.members == ("BO001",)
    assert group.parts == ("cleat-J0029-BO001",)
    assert len(group.bolts) == 6
    splice = next(j for j in joints if j.name == "leg splice")
    assert [(i.member, i.at) for i in splice.members] == [("LE001", "end"), ("LE002", "start")]
    assert len(splice.bolts) == 32
    assert [tower.components[p].name for p in splice.parts] == ["splice plate"] * 4 + ["sleeve"] * 2
    for member in splice.members:
        assert splice.offset(pieces[member.member]).to(u.mm) == pytest.approx(2.059, abs=0.001)
    assert splice.station(pieces["LE001"]) == pieces["LE001"].working_length
    assert splice.station(pieces["LE002"]) == u.m(0)
    assert splice.eccentricity(pieces["LE001"]).to(u.mm) == pytest.approx(84.764619)
    assert splice.eccentricity(pieces["LE002"]).to(u.mm) == pytest.approx(92.570705, abs=0.001)
    crossings = [j for j in joints if j.name == "crossing"]
    assert len(crossings) == 36
    for joint in crossings:
        assert [i.at for i in joint.members] == ["through", "through"]
        assert all(joint.offset(pieces[i.member]).si < 1e-9 for i in joint.members)
        assert all(joint.eccentricity(pieces[i.member]).si > 0 for i in joint.members)
        assert len(joint.bolts) == 1
        assert tower.components[joint.parts[0]].name == "ring filler"


def test_each_footing_and_its_ground_bond_are_attached_to_one_leg() -> None:
    tower = PATAGOTITAN
    footings = [j for j in tower.connections if j.name == "footing"]
    bonds = [j for j in tower.connections if j.name == "leg bond"]
    assert len(footings) == len(bonds) == 4
    for leg, footing, bond in zip(tower.legs, footings, bonds, strict=True):
        assert isinstance(leg.construction, Schedule)
        start = leg.construction.pieces[0].mark
        assert [(i.member, i.at) for i in footing.members] == [(start, "start")]
        assert [(i.member, i.at) for i in bond.members] == [(start, "through")]
        pier = tower.components[footing.parts[0]]
        assert pier.owner is Owner.FOUNDATION
        assert pier.material is not None
        assert issubclass(pier.material, Concrete)
        assert len(bond.bolts) == 3
        assert all(
            tower.components[mark].owner is Owner.FOUNDATION for mark in (*bond.parts, *bond.bolts)
        )


def test_string_legs_terminate_at_their_own_pins() -> None:
    string, yoke = SUSPENSION_765_35, SIX_381_V
    assert catalog.reference(string) == "hardware.disc_string.SUSPENSION_765_35"
    assert catalog.reference(yoke) == "hardware.yoke.SIX_381_V"
    assert string.material is Glass
    assert string.discs == 35
    assert string.pitch is not None
    assert string.pitch.to(u.mm) == pytest.approx(170)
    assert string.span.si == pytest.approx(0.72 + 35 * 0.17 + 0.27)
    assert yoke.bundle.count == 6
    assert yoke.bundle.spacing == u.mm(381)
    for s in PATAGOTITAN.phases:
        assert s.seat == VSeat(u.mm(600), u.mm(900))
        assert [p.across.si - s.point.across.si for p in s.mounts] == pytest.approx(
            [-4.37922965, 4.37922965]
        )
        assert [p.across.si - s.point.across.si for p in s.pins] == pytest.approx([-0.3, 0.3])
        assert [p.height.si for p in s.pins] == pytest.approx([33.585422059] * 2)
        assert [leg.si for leg in s.legs] == pytest.approx([6.94, 6.94])
        assert string.fits(s)
        assert yoke.fits(s)
        assert string.fits(s.spread(-1))
        assert yoke.fits(s.raised(u.m(1)))
        assert not string.fits(s.spread(1.1))
        held = s.held(string, yoke)
        assert sum(p.height.si for p in held) / 6 == pytest.approx(s.point.height.si)
        assert min(p.height.si for p in held) == pytest.approx(
            s.point.height.si - 0.381 * sin(pi / 3)
        )


def test_drawn_and_installed_disc_poses_agree_on_all_six_legs() -> None:
    # Rebuild solely from the selected string and support pins. The inventory
    # coordinates come independently from the drawing's envelope stations.
    bare = replace(PATAGOTITAN, inventory=None)
    installed = [i.shape for i in geometry.assemble(bare).items if i.name == "disc"]
    drawn = [p for p in PATAGOTITAN.components.values() if p.name == "disc"]
    assert len(installed) == 6 * 35 * 3
    assert len(drawn) == 6 * 35
    assert all(p.material is None for p in drawn)
    for a, b in zip(installed, (s for p in drawn for s in p.shapes), strict=True):
        assert isinstance(a, Revolution)
        assert isinstance(b, Revolution)
        assert a.profile == b.profile
        assert a.start.distance(b.start) < 1e-9
        assert a.end.distance(b.end) < 1e-9


def test_incompatible_assemblies_cannot_be_strung_or_matched() -> None:
    tower = PATAGOTITAN
    support = tower.phases[0]
    assert not SUSPENSION_765_34.fits(support)
    assert not SUSPENSION_765_35.fits(replace(support, seat=None))
    assert not Y2VS050S1845.fits(support)
    assert not replace(SIX_381_V, pin_spacing=u.mm(605)).fits(support)
    assert not replace(SIX_381_V, drop=u.mm(600)).fits(support)
    assert bundled(tower.phases, (Y2VS050S1845, SIX_381_V)) == ((SIX_381_V,) * 3,)
    with pytest.raises(ValueError, match="fixed seat"):
        support.held(SUSPENSION_765_35)
    with pytest.raises(ValueError, match="fixed seat"):
        Phase(conductor=TERN, supports=(support,), strung=Strung(u.kn(17.7), u.celsius(15)))
    with pytest.raises(Missing, match="no compatible yokes"):
        candidates.held_with(tower, (SUSPENSION_765_35,), ())
    with pytest.raises(Missing, match="no insulator"):
        candidates.held_with(tower, (SUSPENSION_765_34,), (SIX_381_V,))


def test_tern_midspan_clearance() -> None:
    strung = Strung(u.kn(17.7), u.celsius(15))
    sag = mechanical.sag(TERN, strung, u.m(426.72), strung.temperature)
    assert sag.si == pytest.approx(16.8592839842)
    held = [p for s in PATAGOTITAN.phases for p in s.held(SUSPENSION_765_35, SIX_381_V)]
    assert len(held) == 18
    clearance = min(p.height for p in held) - sag - TERN.diameter / 2
    assert clearance.si == pytest.approx(15.4826797560)


def test_line_chooses_conductors_and_accessories_independently_of_the_tower() -> None:
    tower = PATAGOTITAN
    temperature = u.celsius(15)
    span = u.m(426.72)
    spacers: tuple[At[Spacer], ...] = tuple(
        At(span * ((i + 0.5 + 0.1 * (-1) ** i) / 7)) for i in range(7)
    )
    dampers: tuple[At[Damper], ...] = tuple(
        At(x) for x in (u.m(0.95), u.m(1.75), span - u.m(1.75), span - u.m(0.95))
    )
    circuit = Circuit.uniform(
        TERN,
        tower.phases,
        Strung(u.kn(17.7), temperature),
        insulator=SUSPENSION_765_35,
        yoke=SIX_381_V,
        voltage=u.kv(765),
        spacers=spacers,
    )
    shields = Shield.each(
        a475_hs.IN_1_2, tower.shields, Strung(u.kn(9.5), temperature), dampers=dampers
    )
    line = Line(
        structure=tower,
        height=u.m(0),
        span=span,
        circuits=(circuit,),
        shields=shields,
        earth=Earth(u.ohm_m(100), 10),
    )
    for degrees in (15, 35):
        assembly = geometry.assemble(line, temperature=u.celsius(degrees))
        rods = [
            i.shape
            for i in assembly.items
            if i.name == "armour rod" and i.station == u.m(0) and isinstance(i.shape, Tube)
        ]
        assert len(rods) == 216
        paths = np.array([[_xyz(p) for p in rod.path] for rod in rods])
        for group in paths.reshape(18, 12, -1, 3):
            centers = group.mean(axis=0)
            seat = centers[len(centers) // 2]
            wire = min(assembly.wires, key=lambda w: np.linalg.norm(_xyz(w.start) - seat))
            for points, center in zip(group.transpose(1, 0, 2), centers, strict=True):
                target = _xyz(wire.at(u.m(abs(center[1]))))
                assert np.allclose(center[[0, 2]], target[[0, 2]], atol=1e-10, rtol=0)
                radii = np.linalg.norm(points - center, axis=1)
                assert np.allclose(radii, wire.radius.si + rods[0].radii[0].si, atol=1e-10, rtol=0)

    assert all(p.spacers == spacers for p in circuit.phases)
    assert all(s.dampers == dampers for s in line.shields)
    placed = [p for phase in circuit.phases for p in phase.held]
    assert placed == [
        p.transverse for s in tower.phases for p in s.held(SUSPENSION_765_35, SIX_381_V)
    ]
    wires = electrical.wires(line, temperature)
    assert [w.conductor for w in wires] == [TERN] * 18 + [a475_hs.IN_1_2] * 2
    with pytest.raises(ValueError, match="accessory"):
        replace(line, shields=(replace(shields[0], dampers=(At(span),)),))
    reversed_spacers = replace(circuit.phases[0], spacers=spacers[::-1])
    with pytest.raises(ValueError, match="accessory"):
        replace(line, circuits=(replace(circuit, phases=(reversed_spacers, *circuit.phases[1:])),))


def test_matching_finds_patagotitan_without_a_structure_filter() -> None:
    assert PATAGOTITAN in candidates.by_voltage()[u.kv(765)]
    results = matching.matches(
        u.ohms(4.2),
        u.Reactance.of(u.ohms(27.5)),
        u.Susceptance.of(u.siemens(300e-6)),
        u.siemens(0),
        voltage=u.kv(765),
        conductors=(TERN,),
    )
    (line,) = (m.line for m in results if m.line.structure is PATAGOTITAN)
    for phase in line.circuits[0].phases:
        assert phase.insulator is SUSPENSION_765_35
        assert phase.yoke is SIX_381_V


def test_reject_inconsistent_drawings_and_hardware() -> None:
    schedule = PATAGOTITAN.schedules[0]
    piece = schedule.pieces[0]
    assert isinstance(piece.section, EqualAngle)
    with pytest.raises(ValueError, match="thickness"):
        replace(piece.section, thickness=piece.section.leg)
    assert isinstance(piece.solid, Prism)
    with pytest.raises(Missing, match="matching installed section"):
        # A catalog correction does not authorize reshaping a user-supplied cut.
        replace(piece, section=EqualAngle(u.mm(200), u.mm(25))).centroid(u.m(0))
    with pytest.raises(ValueError, match="extrusion"):
        replace(piece.solid, last=piece.solid.last[::-1])
    with pytest.raises(ValueError, match="density"):
        replace(schedule, density=u.kg_per_m3(0))
    with pytest.raises(ValueError, match="piece marks"):
        replace(schedule, pieces=(piece, piece))
    with pytest.raises(ValueError, match="piece marks"):
        replace(PATAGOTITAN, legs=PATAGOTITAN.legs * 2)
    with pytest.raises(ValueError, match="seat"):
        replace(PATAGOTITAN.phases[0], hold=Hold.CLAMP)
    with pytest.raises(ValueError, match="seat"):
        replace(PATAGOTITAN.phases[0], mounts=PATAGOTITAN.phases[0].mounts[::-1])
    with pytest.raises(ValueError, match="rise"):
        VSeat(u.m(0), u.m(1))
    with pytest.raises(ValueError, match="V-string"):
        replace(SUSPENSION_765_35, design_length=u.m(7))
    with pytest.raises(ValueError, match="pin spacing"):
        replace(SIX_381_V, strings=1)


def test_proposed_framing_retains_the_marked_members_and_plates() -> None:
    from sources.openline.patagotitan.builder import _drawing

    tower = PATAGOTITAN
    original = _drawing.inventory("patagotitan")
    installed = {j.mark: j for j in tower.connections}
    assert len(original.connections) == 680
    assert sum(len(j.members) for j in original.connections) == 1736
    assert sum(len(j.members) for j in installed.values()) == 1876
    for joint in original.connections:
        actual = installed[joint.mark]
        parts = tuple(i.reinforcement for i in actual.members if i.reinforcement)
        cleats = tuple(
            name
            for group in actual.bolt_groups
            for name in group.parts
            if name.startswith("cleat-")
        )
        assert actual.parts == (*joint.parts, *parts, *cleats)
        assert all(
            set(group.members) <= {i.member for i in actual.members} for group in actual.bolt_groups
        )
        assert {(i.member, i.at) for i in joint.members} <= {
            (i.member, i.at) for i in actual.members
        }
        if joint.name not in ("hanger", "footing", "leg bond"):
            assert actual.point == joint.point
    for support in tower.supports:
        assert tuple(installed[j].point for j in support.joints) == (
            support.mounts or (support.point,)
        )
    for schedule in tower.schedules:
        assert schedule.material is StructuralSteel


def test_sleeves_fit_their_members_without_sharing_steel() -> None:
    from sources.openline.patagotitan.builder import _drawing

    tower = PATAGOTITAN
    _, schedules = _drawing.steel("patagotitan", material=StructuralSteel)
    original = {p.mark: p for s in schedules.values() for p in s.pieces}
    assert sum(s.mass.si for s in schedules.values()) == pytest.approx(30132.18520985)
    assert sum(original[k].section != p.section for k, p in tower.pieces.items()) == 398
    for mark, piece in tower.pieces.items():
        raw = original[mark]
        assert (piece.start, piece.end, piece.cut) == (raw.start, raw.end, raw.cut)
    tubes: list[Revolution] = []
    assigned = set()
    for j in tower.connections:
        for end in j.members:
            if not end.reinforcement:
                continue
            assert end.reinforcement in j.parts
            assert end.reinforcement not in assigned
            assigned.add(end.reinforcement)
            part = tower.components[end.reinforcement]
            (sleeve,) = part.shapes
            p = tower.pieces[end.member]
            assert isinstance(sleeve, Revolution)
            assert isinstance(sleeve.section, Pipe)
            assert isinstance(p.solid, Prism)
            tubes.append(sleeve)
            if part.name == "gusset tube":
                continue
            start = _xyz(sleeve.start)
            axis = (_xyz(sleeve.end) - start) / sleeve.start.distance(sleeve.end)
            width = sleeve.start.distance(sleeve.end)
            bore = sleeve.section.diameter.si / 2 - sleeve.section.thickness.si
            for face, side in ((p.solid.first, -1), (p.solid.last, 1)):
                for point in face:
                    offset = _xyz(point) - start
                    assert float(offset @ axis) * side >= (width if side > 0 else 0)
                    assert np.linalg.norm(np.cross(offset, axis)) < bore
    assert len(assigned) == 374
    assert assigned == {k for k, c in tower.components.items() if c.group == "Reinforcement"}
    # Prove separation of the outer cylinders by projecting onto their
    # two axes and the line of centers. One clear projection suffices.
    starts = np.array([_xyz(t.start) for t in tubes])
    ends = np.array([_xyz(t.end) for t in tubes])
    mid = (starts + ends) / 2
    half = np.linalg.norm(ends - starts, axis=1) / 2
    axes = (ends - starts) / (2 * half[:, None])
    radius = np.array([t.profile[1][0].si for t in tubes])
    delta = mid[:, None, :] - mid
    bound = np.hypot(half, radius)
    for left, right in zip(
        *np.where(np.triu(np.linalg.norm(delta, axis=2) <= bound[:, None] + bound, 1)), strict=True
    ):
        d = delta[left, right]
        directions = np.array([axes[left], axes[right], d / np.linalg.norm(d)])
        cos = np.clip(np.abs(directions @ axes[[left, right]].T), 0, 1)
        span = cos @ half[[left, right]] + np.sqrt(1 - cos**2) @ radius[[left, right]]
        assert np.any(abs(directions @ d) > span)
    splice = tower.connections[0]
    with pytest.raises(ValueError, match="reinforcement"):
        replace(splice, parts=splice.parts[:-1])


def test_each_phase_has_four_distinct_bridge_stays() -> None:
    tower = PATAGOTITAN
    joints = {j.mark: j.point for j in tower.connections}
    for phase in tower.phases:
        anchors = set()
        for c in tower.components.values():
            if not isinstance(c.attachment, Stay) or c.support != tower.supports.index(phase):
                continue
            link = c.attachment
            shape, terminal, shoe = c.shapes
            assert isinstance(shoe, Tube)
            assert isinstance(shape, Revolution)
            assert isinstance(terminal, Tube)
            assert link.terminals is not None
            assert link.terminals.si == pytest.approx(2.09)
            assert shape.start == phase.point
            assert shape.end == joints[link.joint]
            assert c.mass == u.kg(465)
            assert link.ends is not None
            assert [e.path for e in link.ends] == [1, 2]
            assert link.core == Pipe(u.mm(210), u.mm(20))
            anchors.add(link.joint)
        assert len(anchors) == 4
