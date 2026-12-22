"""Generated suspension towers use standard parts, hardware and joint records."""

import runpy
from dataclasses import replace
from pathlib import Path

import pytest

from openline import drawing, geometry, mechanical
from openline import units as u
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V, Y2DT060S1800
from openline.catalog.structures.tower import PATAGOTITAN
from openline.environment import Earth
from openline.lines import Circuit, Line, Strung
from openline.materials import StructuralSteel
from openline.records import Missing
from openline.structures import Ground, Tower
from openline.structures.connections import Attachment, Restraint
from openline.structures.lattice import Suspension
from openline.structures.members import Behavior
from openline.structures.sections import EqualAngle


@pytest.fixture(scope="module")
def layout(root: Path) -> Suspension:
    value = runpy.run_path(str(root / "examples/lines/lattice.py"))["layout"]
    assert isinstance(value, Suspension)
    return value


def test_pinned_and_rigid_suspension_towers(layout: Suspension) -> None:
    def build(behavior: Behavior, attachment: Attachment) -> Tower[Ground]:
        return layout.build(
            "Study",
            insulator=SUSPENSION_765_35,
            yoke=SIX_381_V,
            chord=EqualAngle(u.mm(152), u.mm(16)),
            brace=EqualAngle(u.mm(76), u.mm(6.4)),
            material=StructuralSteel,
            behavior=behavior,
            attachment=attachment,
            restraint=Restraint(across=True, along=True, up=True),
            voltage=u.kv(765),
        )

    pinned = build(Behavior.AXIAL, Attachment.PINNED)
    dead = mechanical.LoadCase(name="Steel", loads=(mechanical.SelfWeight(),))
    assert not mechanical.connectivity(pinned).open_ends
    assert len(mechanical.readiness(pinned).mechanisms) == 41
    with pytest.raises(mechanical.Instability):
        mechanical.analyze(pinned, dead)
    tower = build(Behavior.FLEXURAL, Attachment.RIGID)
    assert mechanical.readiness(tower).ready
    r = mechanical.analyze(tower, dead)
    weight = mechanical.takeoff(tower).mass.si * u.GRAVITY
    assert sum(j.up.si for j in r.reactions) == pytest.approx(weight, rel=1e-9)
    assert abs(sum(j.across.si for j in r.reactions)) < 1e-6
    assert r.residual < 1e-9
    buckling = mechanical.buckling(r, count=1)
    assert 0 < buckling.factors[0] < 1
    assert "<svg" in drawing.mode(buckling.modes[0]).svg()
    with pytest.raises(mechanical.Instability):
        mechanical.analyze(tower, dead, order=2, divisions=2)
    circuit = Circuit.uniform(
        TERN,
        tower.phases,
        Strung(u.kn(17.7), u.celsius(15)),
        insulator=SUSPENSION_765_35,
        yoke=SIX_381_V,
        voltage=u.kv(765),
    )
    line = Line(
        structure=tower,
        height=u.m(0),
        span=u.m(426.72),
        circuits=(circuit,),
        shields=(),
        earth=Earth(u.ohm_m(100), 10),
    )
    start = mechanical.SpanLoad(line, "start", u.celsius(15))
    assert start.pulls[0].up.si == pytest.approx(-16818.198853891852)
    assert start.pulls[0].along.si == pytest.approx(106200)
    wind = mechanical.Wind(
        speed=u.m_per_s(25), direction=u.degrees(90), density=u.kg_per_m3(1.2), drag=1.1
    )
    ice = mechanical.Ice(thickness=u.mm(10), density=u.kg_per_m3(900))
    loaded = replace(start, wind=wind, ice=ice).pulls[0]
    reversed_wind = replace(wind, direction=u.degrees(-90))
    reversed_pull = replace(start, wind=reversed_wind, ice=ice).pulls[0]
    assert loaded.across == -reversed_pull.across
    assert loaded.up == reversed_pull.up
    assert loaded.up < start.pulls[0].up
    assert loaded.along > start.pulls[0].along
    assert loaded.across.si > 0
    single = mechanical.LoadCase(name="One span", loads=(start,))
    pulled = mechanical.analyze(tower, single)
    phase = pulled.support(tower.phases[0])
    assert phase.swing.si > 0
    assert phase.position.along.si > 0
    assert 0 < phase.pulls[0].along.si < start.pulls[0].along.si
    assert sum(j.along.si for j in pulled.reactions) == pytest.approx(
        -sum(s.pulls[0].along.si for s in pulled.supports), rel=1e-8
    )
    balanced = mechanical.LoadCase(name="Adjacent", loads=(start, replace(start, end="end")))
    result = mechanical.analyze(tower, balanced)
    assert len(result.supports) == len(tower.phases)
    assert all(len(s.tensions) == len(s.pins) == len(s.pulls) == 2 for s in result.supports)
    assert all(t.si > 0 for s in result.supports for t in s.tensions)
    assert sum(j.up.si for j in result.reactions) == pytest.approx(
        -sum(p.up.si for s in result.supports for p in s.pulls), rel=1e-8
    )
    # Unequal deflections change the two end pulls even on a straight route.
    assert sum(j.along.si for j in result.reactions) == pytest.approx(
        -sum(p.along.si for s in result.supports for p in s.pulls), abs=1e-6
    )


def test_proposed_frame_balances_weight_without_counting_wire_stubs_twice() -> None:
    from openline.structures.schedule import Owner

    tower = PATAGOTITAN
    case = mechanical.LoadCase(name="Gravity", loads=(mechanical.SelfWeight(),))
    assert mechanical.readiness(tower, case).ready
    assert "Proposed" in tower.assumptions[0]
    graph = mechanical.connectivity(tower)
    assert len(graph.groups) == 1
    assert not graph.open_ends
    assert not graph.unattached
    bill = mechanical.takeoff(tower)
    expected = (bill.mass - bill.select(owner=Owner.CONDUCTOR).mass).si * u.GRAVITY
    r = mechanical.analyze(tower, case)
    assert len(r.reactions) == 4
    assert len(r.supports) == 5
    assert sum(q.up.si for q in r.reactions) == pytest.approx(expected, abs=0.01)
    for axis in ("across", "along"):
        assert sum(getattr(q, axis).si for q in r.reactions) == pytest.approx(0, abs=0.01)
    assert sum(len(j.transfers) for j in r.connections) == sum(
        len(j.members) for j in tower.connections
    )
    # Verify the six simultaneous actions at every joint, including separate
    # faces at a shared station, after transferring loads back from the solve.
    for axis in ("across", "along", "up", "moment_across", "moment_along", "moment_up"):
        applied: dict[str, float] = {}
        for force in (*r.loads, *r.reactions):
            applied[force.joint] = applied.get(force.joint, 0.0) + getattr(force, axis).si
        for joint in r.connections:
            total = sum(getattr(tr.load, axis).si for tr in joint.transfers)
            assert total == pytest.approx(applied.get(joint.mark, 0.0), abs=0.001), joint.mark


def test_variants_regenerate_steel_and_attachments(layout: Suspension) -> None:
    chord, brace = EqualAngle(u.mm(152), u.mm(16)), EqualAngle(u.mm(76), u.mm(6.4))

    def build(frame: Suspension) -> Tower[Ground]:
        return frame.build(
            "Study",
            insulator=SUSPENSION_765_35,
            yoke=SIX_381_V,
            chord=chord,
            brace=brace,
            density=u.kg_per_m3(7850),
        )

    standard = build(layout)
    tall = build(
        replace(
            layout,
            waist=u.m(24),
            bridge=u.m(45),
            peak=u.m(53),
            phase_spacing=u.m(13),
            body_panels=7,
        )
    )
    for first, second, design in zip(standard.phases, tall.phases, PATAGOTITAN.phases, strict=True):
        assert first.point.height.si == pytest.approx(design.point.height.si)
        assert (second.point.height - first.point.height).si == pytest.approx(5.6)
        assert all(length.si == pytest.approx(SUSPENSION_765_35.span.si) for length in second.legs)
    assert tall.phases[0].point.across == u.m(-13)
    assert len(tall.pieces) > len(standard.pieces)
    assert mechanical.takeoff(tall).mass > mechanical.takeoff(standard).mass
    assert all(p.section == (chord if p.role == "chord" else brace) for p in tall.pieces.values())
    assert set(tall.pieces) == {m.member for joint in tall.connections for m in joint.members}
    assert all(p.cut.si == pytest.approx(p.working_length.si) for p in tall.pieces.values())
    for joint in tall.connections:
        assert not joint.bolts
        assert not joint.holes
        assert all(joint.offset(tall.pieces[m.member]).si < 1e-9 for m in joint.members)
    assert drawing.scene(geometry.assemble(tall)).select(connection="J0001").glb()
    with pytest.raises(Missing):
        geometry.strike(tall, "A")


def test_invalid_dimensions_are_rejected(layout: Suspension) -> None:
    with pytest.raises(ValueError, match="panel"):
        replace(layout, body_panels=0)
    with pytest.raises(ValueError, match="ordered"):
        replace(layout, peak=layout.bridge)
    with pytest.raises(ValueError, match="angle"):
        replace(layout, v_angle=u.degrees(180))
    chord = EqualAngle(u.mm(152), u.mm(16))
    with pytest.raises(ValueError, match="two-pin"):
        layout.build(
            "Study",
            insulator=SUSPENSION_765_35,
            yoke=Y2DT060S1800,
            chord=chord,
            brace=chord,
            density=u.kg_per_m3(7850),
        )
    with pytest.raises(ValueError, match="hangers"):
        replace(layout, phase_spacing=u.m(20)).build(
            "Study",
            insulator=SUSPENSION_765_35,
            yoke=SIX_381_V,
            chord=chord,
            brace=chord,
            density=u.kg_per_m3(7850),
        )
