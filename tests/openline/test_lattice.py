"""Generated suspension towers use standard parts, hardware and joint records."""

import runpy
from dataclasses import replace
from pathlib import Path

import pytest

from openline import drawing, geometry, mechanical
from openline import units as u
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V, Y2DT060S1800
from openline.catalog.structures.tower import PATAGOTITAN
from openline.records import Missing
from openline.structures import Ground, Tower
from openline.structures.lattice import Suspension
from openline.structures.schedule import EqualAngle


@pytest.fixture(scope="module")
def layout(root: Path) -> Suspension:
    value = runpy.run_path(str(root / "examples/lines/lattice.py"))["layout"]
    assert isinstance(value, Suspension)
    return value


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
    assert drawing.scene(geometry.assemble(tall)).isolate(connection="J0001").glb()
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
