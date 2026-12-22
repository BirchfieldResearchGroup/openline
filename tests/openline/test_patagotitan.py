"""Patagotitan tower geometry, line assembly and catalog matching."""

from collections import Counter
from dataclasses import replace
from math import pi, sin

import pytest

from openline import catalog, electrical, matching, mechanical
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.disc_string import SUSPENSION_765_34, SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V, Y2VS050S1845
from openline.catalog.structures.tower import PATAGOTITAN
from openline.environment import Earth
from openline.hardware import bundled
from openline.lines import Circuit, Line, Phase, Shield, Strung
from openline.matching import candidates
from openline.materials import Concrete, Glass, Steel
from openline.records import Missing
from openline.structures import Tower
from openline.structures.connections import Incidence
from openline.structures.schedule import Bolt, Cylinder, Owner, Prism, Schedule, Tube
from openline.structures.supports import Hold, VSeat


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
    assert all(s.material is Steel and s.density == u.kg_per_m3(7850) for s in schedules)
    pieces = {p.mark: p for s in schedules for p in s.pieces}
    assert len(pieces) == 580
    assert len({p.section for p in pieces.values()}) == 16
    assert Counter(p.role for p in pieces.values()) == {"chord": 44, "brace": 500, "strut": 36}
    assert sum(s.cut_length.si for s in schedules) == pytest.approx(1836.034101567, abs=1e-6)
    assert sum(s.mass.to(u.kg) for s in schedules) == pytest.approx(30132.18520985, abs=1e-5)

    brace = pieces["BO001"]
    assert brace.section.leg == u.mm(64)
    assert brace.section.thickness == u.mm(6.4)
    assert brace.section.area.si == pytest.approx(0.00077824)
    assert brace.cut.si == pytest.approx(1.26623219439)
    assert (brace.working_length - brace.cut).to(u.mm) == pytest.approx(60)
    assert len(brace.solid.first) == len(brace.solid.last) == 6


def test_detail_inventory_distinguishes_geometry_from_parts() -> None:
    items = PATAGOTITAN.details
    components = PATAGOTITAN.components
    assert len(items) == 6699
    assert len(components) == 6135
    assert items[0] is PATAGOTITAN.details[0]
    assert all(components[i.mark] is i.component and i.shape in i.component.shapes for i in items)
    assert Counter(type(i.shape) for i in items) == {
        Bolt: 4600,
        Prism: 1290,
        Cylinder: 418,
        Tube: 391,
    }
    names = Counter(i.name for i in components.values())
    assert names["drilled pier"] == 4
    assert names["step bolt"] == 162
    assert names["guard arm"] == 8
    assert names["gusset"] == 500
    assert names["shed envelope"] == 210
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
        assert assembly.total() == 195
        assert assembly["bundle yoke"] == assembly["yoke neck"] == 1
        assert assembly["socket clevis"] == assembly["socket barrel"] == 2
        assert assembly["grading ring"] == assembly["bundle shield ring"] == 2
        assert assembly["clamp"] == assembly["wire stub"] == 6
        assert assembly["shed envelope"] == 70
    rings = [s for item in items if isinstance(s := item.shape, Tube) and s.closed]
    assert len(rings) == 12
    assert {s.radii[0] for s in rings} == {u.mm(28), u.mm(30)}
    bolts = [i.shape for i in items if isinstance(i.shape, Bolt)]
    assert all(b.grip.si > 0 for b in bolts)
    assert Counter(round(b.diameter.to(u.mm)) for b in bolts) == {
        12: 8,
        16: 1008,
        18: 1284,
        20: 1652,
        22: 648,
    }


def test_joint_inventory_retains_documented_incidences_and_unique_bolt_groups() -> None:
    tower = PATAGOTITAN
    joints = tower.connections
    assert len(joints) == 680
    pieces = {p.mark: p for s in tower.schedules for p in s.pieces}
    participants = {i.member for j in joints for i in j.members}
    # The four side struts at the waist have no documented connections.
    assert set(pieces) - participants == {"BO025", "BO026", "BO027", "BO028"}
    bolts = [mark for j in joints for mark in j.bolts]
    assert len(bolts) == len(set(bolts)) == 4600
    assert set(bolts) == {d.mark for d in tower.details if isinstance(d.shape, Bolt)}
    assert not any(j.holes for j in joints)
    # Six bolts fasten this brace to its gusset. The first three also pass
    # through the flange. Fourteen other bolts belong to the gusset and leg.
    first = next(j for j in joints if "gusset-1" in j.parts)
    assert [g.members for g in first.bolt_groups] == [("BO030", "LE003"), ("BO030",), ("LE003",)]
    assert [len(g.bolts) for g in first.bolt_groups] == [3, 3, 14]
    assert all(g.parts == ("gusset-1",) for g in first.bolt_groups)
    splice = next(j for j in joints if j.name == "leg splice")
    assert splice.members == (Incidence("LE001", "end"), Incidence("LE002", "start"))
    assert len(splice.bolts) == 24
    assert [tower.components[p].name for p in splice.parts] == ["splice plate"] * 4
    for member in splice.members:
        assert splice.offset(pieces[member.member]).to(u.mm) == pytest.approx(2.059, abs=0.001)
    crossings = [j for j in joints if j.name == "crossing"]
    assert len(crossings) == 36
    for joint in crossings:
        assert [i.at for i in joint.members] == ["through", "through"]
        assert all(joint.offset(pieces[i.member]).si < 1e-9 for i in joint.members)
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
        assert footing.members == (Incidence(start, "start"),)
        assert bond.members == (Incidence(start, "through"),)
        pier = tower.components[footing.parts[0]]
        assert pier.owner is Owner.FOUNDATION
        assert pier.material is Concrete
        assert len(bond.bolts) == 2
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


def test_midspan_clearance_at_the_specified_unit_weights() -> None:
    span = u.m(426.72)
    sag = mechanical.catenary(u.n_per_m(13.07), u.kn(17.7), span)
    assert sag.si == pytest.approx(16.8421088805)
    assert mechanical.catenary(u.n_per_m(3.9), u.kn(9.5), span).si == pytest.approx(9.3500654786)
    held = [p for s in PATAGOTITAN.phases for p in s.held(SUSPENSION_765_35, SIX_381_V)]
    assert len(held) == 18
    lowest = min(p.height for p in held)
    clearance = lowest - sag - u.mm(27) / 2
    assert clearance.si == pytest.approx(15.499857499682)


def test_line_chooses_conductors_and_accessories_independently_of_the_tower() -> None:
    tower = PATAGOTITAN
    temperature = u.celsius(15)
    span = u.m(426.72)
    spacers = tuple(span * ((i + 0.5 + 0.1 * (-1) ** i) / 7) for i in range(7))
    dampers = (u.m(0.95), u.m(1.75), span - u.m(1.75), span - u.m(0.95))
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
    assert all(p.spacers == spacers for p in circuit.phases)
    assert all(s.dampers == dampers for s in line.shields)
    placed = [p for phase in circuit.phases for p in phase.held]
    assert placed == [
        p.transverse for s in tower.phases for p in s.held(SUSPENSION_765_35, SIX_381_V)
    ]
    wires = electrical.wires(line, temperature)
    assert [w.conductor for w in wires] == [TERN] * 18 + [a475_hs.IN_1_2] * 2
    with pytest.raises(ValueError, match="accessory"):
        replace(line, shields=(replace(shields[0], dampers=(span,)),))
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
    with pytest.raises(ValueError, match="thickness"):
        replace(piece.section, thickness=piece.section.leg)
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
