"""Catalog shapes, installed equipment and catenaries share one coordinate convention."""

from collections import Counter
from dataclasses import replace

import pytest

from openline import catalog, electrical, geometry, mechanical
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import DRAKE, MM2_50_12_7, TERN
from openline.catalog.hardware.disc_string import SUSPENSION_765_35, TM_1A_230_12
from openline.catalog.hardware.yoke import SIX_381_V
from openline.catalog.structures.frame import TRICERATOPS
from openline.catalog.structures.tower import CAMARASAURUS, DEINONYCHUS, PATAGOTITAN
from openline.environment import Earth
from openline.hardware import Bundle, Clamp, Damper, Mounting, Spacer
from openline.lines import Circuit, Line, Shield, Strung
from openline.structures import Structure
from openline.structures.geometry import Face, Point
from openline.structures.schedule import Bolt, Cylinder, Owner, Prism, Tube


def tower_line() -> Line:
    tower = PATAGOTITAN
    circuit = Circuit.uniform(
        TERN,
        reversed(tower.phases),
        Strung(u.kn(17.7), u.celsius(15)),
        insulator=SUSPENSION_765_35,
        yoke=SIX_381_V,
        spacers=(u.m(36.576), u.m(150)),
        name="west",
        labels=("red", "blue", "green"),
    )
    shields = Shield.each(
        a475_hs.IN_1_2,
        tower.shields,
        Strung(u.kn(9.5), u.celsius(10)),
        dampers=(u.m(0.95), u.m(299.05)),
    )
    return Line(
        structure=tower,
        height=u.m(0),
        span=u.m(300),
        circuits=(circuit,),
        shields=shields,
        earth=Earth(u.ohm_m(100), 10),
    )


def test_catalog_assemblies_respect_partial_elevations() -> None:
    for design in catalog.of(Structure):
        assembly = geometry.assemble(design)
        assert assembly.design is design
        assert assembly.items
        assert not assembly.wires
        assert all(item.mark and item.station is None for item in assembly.items)

    assert all(i.face is Face.TRANSVERSE for i in geometry.assemble(CAMARASAURUS).items)
    sides = geometry.assemble(DEINONYCHUS)
    assert {item.face for item in sides.items} >= set(Face)
    for item in sides.items:
        if isinstance(item.shape, geometry.Segment) and item.face is Face.LONGITUDINAL:
            assert item.shape.start.across == item.shape.end.across == u.m(0)


def test_issued_shapes_and_component_marks() -> None:
    tower = PATAGOTITAN
    assembly = geometry.assemble(tower)
    scheduled = {mark: p.solid for mark, p in tower.pieces.items()}
    assert {i.mark: i.shape for i in assembly.items if i.mark in scheduled} == scheduled
    assert [i.mark for i in assembly.items if i.mark in tower.components] == [
        part.mark for part in tower.components.values() for _ in part.shapes
    ]
    assert sum(isinstance(i.shape, Bolt) for i in assembly.items) == 4600

    raised = replace(tower, supports=tuple(s.raised(u.m(0.7)) for s in tower.supports))
    ring = next(i for i in assembly.items if i.name == "grading ring")
    moved = next(
        i for i in geometry.assemble(raised).items if i.mark == ring.mark and i.name == ring.name
    )
    assert isinstance(moved.shape, Tube)
    assert isinstance(ring.shape, Tube)
    assert moved.shape.path == tuple(p.raised(u.m(0.7)) for p in ring.shape.path)
    assert moved.shape.radii == ring.shape.radii


def test_span_places_the_correct_equipment_at_both_ends() -> None:
    line = tower_line()
    model = geometry.assemble(line)
    assert len(model.wires) == 20
    assert [w.phase for w in model.wires] == [p for p in line.labels for _ in range(6)] + [
        None,
        None,
    ]
    assert model.wires[0].start.across.si > 13
    assert model.wires[-1].start == line.shields[-1].support.point
    assert model.wires[0].tension == line.circuits[0].phases[0].strung.tension
    assert model.wires[-1].tension == line.shields[-1].strung.tension

    for i in model.items:
        part = PATAGOTITAN.components.get(i.mark)
        if part is None:
            continue
        assert part.owner not in (Owner.CONDUCTOR, Owner.ARMOUR, Owner.DAMPER)
        if part.phase == "C":
            assert i.phase == "west.red"
    assert Counter(i.station for i in model.items if i.name == "grading ring") == {
        u.m(0): 6,
        line.span: 6,
    }
    assert len([i for i in model.items if i.name == "drilled pier"]) == 8
    for cls in (Prism, Cylinder, Bolt, Tube):
        first = next(i for i in model.items if isinstance(i.shape, cls) and i.station == u.m(0))
        last = next(i for i in model.items if i.mark == first.mark and i.station == line.span)

        def origin(item: geometry.Item) -> Point:
            p = item.shape
            if isinstance(p, Prism):
                return p.first[0]
            if isinstance(p, Tube):
                return p.path[0]
            assert isinstance(p, (Cylinder, Bolt))
            return p.start

        p, q = origin(first), origin(last)
        assert q == Point(p.across, p.along + line.span, p.height)


def test_the_example_uses_the_same_conductors_for_geometry_and_parameters(
    installed_span: geometry.Assembly,
) -> None:
    line = installed_span.design
    assert isinstance(line, Line)
    temperature = u.celsius(35)
    wires = electrical.wires(line, temperature)
    assert len(wires) == len(installed_span.wires) == 20
    for hanging, wire in zip(wires, installed_span.wires, strict=True):
        expected = TERN if wire.phase else a475_hs.IN_1_2
        assert hanging.conductor is wire.conductor is expected
        assert hanging.phase == wire.phase
        assert hanging.placed.radius == wire.radius == expected.diameter / 2
        assert wire.temperature == temperature
        assert wire.sag == mechanical.sag(expected, wire.strung, line.span, temperature)
        assert wire.tension == mechanical.tension(expected, wire.strung, line.span, temperature)
    parameters = electrical.parameters(line, temperature, u.hz(60))
    assert parameters.positive.impedance.resistance.si > 0
    assert parameters.zero.impedance != parameters.positive.impedance
    assert sum(isinstance(i.fitting, Spacer) for i in installed_span.items) == 21
    assert sum(isinstance(i.fitting, Damper) for i in installed_span.items) == 8


def test_clamps_follow_the_conductor_identified_by_the_drawing() -> None:
    line = tower_line()
    assert all(m.conductor is TERN for m in PATAGOTITAN.mountings[2:])
    assert all(m.conductor is None for m in PATAGOTITAN.mountings[:2])
    assert TERN.diameter != u.mm(27)
    clamps = {
        (i.mark, i.station, i.phase)
        for i in geometry.assemble(line).items
        if isinstance(i.fitting, Clamp)
    }
    assert Counter(station for _, station, _ in clamps) == {u.m(0): 18, line.span: 18}
    assert Counter(phase for _, _, phase in clamps) == dict.fromkeys(line.labels, 12)

    (circuit,) = line.circuits
    phase, *others = circuit.phases
    changed = replace(circuit, phases=(replace(phase, conductor=DRAKE), *others))
    parts = geometry.assemble(replace(line, circuits=(changed,))).items
    assert {(i.mark, i.station, i.phase) for i in parts if isinstance(i.fitting, Clamp)} == {
        clamp for clamp in clamps if clamp[2] != line.labels[0]
    }
    assert any(i.name == "bundle yoke" and i.phase == line.labels[0] for i in parts)


def test_a_diameter_alone_does_not_identify_a_shield_clamp() -> None:
    wire = MM2_50_12_7
    clamp = PATAGOTITAN.components["shield-clamp-1"].fitting
    assert isinstance(clamp, Clamp)
    assert wire.diameter == clamp.diameter
    line = tower_line()
    shields = Shield.each(wire, PATAGOTITAN.shields, line.shields[0].strung)
    span = geometry.assemble(replace(line, shields=shields))
    assert all(i.owner is not Owner.SHIELD for i in span.items)


def test_accessories_lie_on_the_resolved_catenaries() -> None:
    line = tower_line()
    model = geometry.assemble(line, temperature=u.celsius(35))
    curves = {i.mark: i.shape for i in model.items if i.station is None}
    assert len(curves) == len(model.wires) == 20
    for wire in model.wires:
        shape = curves[wire.mark]
        assert isinstance(shape, Tube)
        assert not shape.closed
        assert set(shape.radii) == {wire.conductor.diameter / 2}
        assert shape.path[0] == wire.start
        assert shape.path[-1] == wire.at(line.span)
        assert wire.at(line.span / 2) in shape.path
        assert wire.at(line.span / 2).height == wire.start.height - wire.sag
    spacers = [i for i in model.items if i.name == "spacer"]
    dampers = [i for i in model.items if i.name == "damper"]
    assert len(spacers) == 6
    assert len(dampers) == 4
    for item in spacers:
        assert item.station is not None
        assert isinstance(item.shape, Point)
        center = item.shape
        for w in model.wires:
            if w.phase == item.phase:
                assert w.at(item.station).distance(center) == pytest.approx(0.381)
                tube = curves[w.mark]
                assert isinstance(tube, Tube)
                assert w.at(item.station) in tube.path
    for item in dampers:
        assert item.station is not None
        assert item.shape in [w.at(item.station) for w in model.wires[-2:]]


def test_changing_equipment_replaces_the_whole_drawn_assembly() -> None:
    line = tower_line()
    original = line.circuits[0].phases[0]
    yoke = replace(SIX_381_V, bundle=Bundle(2, u.mm(400)), drop=u.mm(900))
    string = replace(SUSPENSION_765_35, discs=30)
    phase = replace(original, yoke=yoke, insulator=string, conductor=DRAKE)
    changed = replace(line, circuits=(Circuit(phases=(phase,)),), shields=())
    model = geometry.assemble(changed)
    names = Counter(i.name for i in model.items)
    assert names["string"] == 4
    assert names["disc envelope"] == 120
    assert names["yoke"]
    assert not names["grading ring"]
    assert not names["shield clamp"]
    assert [w.radius for w in model.wires] == [DRAKE.diameter / 2] * 2
    assert [w.start.transverse for w in model.wires] == list(phase.held)
    assert all(i.phase in (None, "main.1") for i in model.items)


def test_installed_frame_and_temperature() -> None:
    strung = Strung(u.kn(28), u.celsius(15))
    circuit = Circuit.uniform(DRAKE, TRICERATOPS.phases, strung, insulator=TM_1A_230_12)
    line = Line(
        structure=TRICERATOPS,
        height=u.m(22),
        span=u.m(300),
        circuits=(circuit,),
        shields=(),
        earth=Earth(u.ohm_m(100), 10),
    )
    cool = geometry.assemble(line)
    hot = geometry.assemble(line, temperature=u.celsius(60))
    assert hot.wires[0].start == cool.wires[0].start
    assert hot.wires[0].sag > cool.wires[0].sag
    w = hot.wires[0]
    assert w.start.height == line.height + circuit.phases[0].held[0].height
    drop = mechanical.sag(DRAKE, strung, line.span, u.celsius(60), at=0.25)
    assert w.at(u.m(75)).height.si == pytest.approx(w.start.height.si - drop.si)
    poles = [i.shape for i in hot.items if i.name == "pole"]
    assert len(poles) == 4
    assert all(isinstance(p, geometry.Segment) and p.start.height == u.m(0) for p in poles)
    arm = TRICERATOPS.crossarms[0]
    beams = [i.shape for i in hot.items if i.name == "beam" and i.station == u.m(0)]
    assert len(beams) == arm.count
    for beam in beams:
        assert isinstance(beam, Prism)
        p, q, r, _ = beam.first
        assert p.distance(q) == pytest.approx(arm.section.width.si)
        assert q.distance(r) == pytest.approx(arm.section.depth.si)
        assert p.distance(beam.last[0]) == pytest.approx(arm.start.distance(arm.end))


def test_invalid_placements() -> None:
    line = tower_line()
    with pytest.raises(ValueError, match="temperature"):
        geometry.assemble(TRICERATOPS, temperature=u.celsius(25))
    with pytest.raises(ValueError, match="span"):
        geometry.assemble(replace(line, span=u.m(0), circuits=(), shields=()))
    wire = geometry.assemble(line).wires[0]
    for x in (-0.001, 300.001):
        with pytest.raises(ValueError, match="station"):
            wire.at(u.m(x))
    with pytest.raises(ValueError, match="mountings"):
        replace(PATAGOTITAN, mountings=PATAGOTITAN.mountings[:1])
    with pytest.raises(ValueError, match="fit"):
        Mounting(at=PATAGOTITAN.shields[0], insulator=SUSPENSION_765_35)
