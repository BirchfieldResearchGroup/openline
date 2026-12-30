"""Public working drawings and spatial views, with and without a Sphinx build."""

import sys
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from openline import drawing, geometry
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import DRAKE
from openline.catalog.hardware.disc_string import TM_1A_230_12
from openline.catalog.hardware.yoke import Y2TT050S1800
from openline.catalog.structures.frame import TRICERATOPS
from openline.catalog.structures.tower import CAMARASAURUS, PATAGOTITAN
from openline.environment import Earth
from openline.lines import At, Circuit, Line, Shield, Strung
from openline.records import Missing
from openline.structures.geometry import Face, Point


def span() -> Line:
    at = Strung(u.kn(28), u.celsius(15))
    return Line(
        structure=TRICERATOPS,
        height=u.m(25),
        span=u.m(300),
        circuits=(
            Circuit.uniform(
                DRAKE,
                TRICERATOPS.phases,
                at,
                insulator=TM_1A_230_12,
                yoke=Y2TT050S1800,
                spacers=(At(u.m(100)), At(u.m(200))),
            ),
        ),
        shields=Shield.each(a475_hs.IN_1_2, TRICERATOPS.shields, at, dampers=(At(u.m(1.75)),)),
        earth=Earth(u.ohm_m(100), 10),
    )


def test_elevation_includes_authored_mountings_and_dimensions() -> None:
    root = ET.fromstring(drawing.elevation(PATAGOTITAN).svg())
    assert root.get("role") == "img"
    assert root.find("{*}style") is not None
    assert len(root.findall(".//*[@class='ol-disc']")) == 420
    assert len(root.findall(".//*[@class='ol-conductor']")) == 18
    texts = [e.text for e in root.findall(".//{*}text")]
    assert {"Front", "Side", "36.53\u202fm", "47.41\u202fm", "Nominal ground"} <= set(texts)
    assert not root.findall(".//*[@role='button']")


def test_installed_equipment_is_the_lines_choice() -> None:
    assert "Nominal ground" not in drawing.elevation(TRICERATOPS).svg()
    root = ET.fromstring(drawing.elevation(span()).svg())
    assert len(root.findall(".//*[@class='ol-conductor']")) == 6
    assert root.findall(".//*[@class='ol-disc']")
    assert any(e.text == "Nominal ground" for e in root.iter())


def test_spatial_drawings_keep_part_identity_and_omit_unknown_depth() -> None:
    model = geometry.assemble(PATAGOTITAN)
    root = ET.fromstring(drawing.isometric(model).svg())
    names = Counter(e.get("data-mark") for e in root.findall(".//*[@data-mark]"))
    assert names == Counter(i.mark for i in model.items if i.face is None)
    for view in (drawing.plan, drawing.isometric):
        heels = ET.fromstring(view(replace(CAMARASAURUS, inventory=None)).svg())
        assert [p.get("data-name") for p in heels.findall(".//*[@data-mark]")] == ["heel"] * 4
        with pytest.raises(Missing, match="spatial"):
            view(replace(CAMARASAURUS, inventory=None, bases=()))
    assert drawing.elevation(CAMARASAURUS).svg()


def test_a_plan_is_insensitive_to_elevation_but_an_isometric_view_is_not() -> None:
    def at(height: float) -> geometry.Assembly:
        marks = (
            geometry.Item(mark=f"pin{i}", name="pin", group="Pins", shape=point, face=face)
            for i, (point, face) in enumerate(
                (
                    (Point(u.m(0), u.m(0), u.m(1)), None),
                    (Point(u.m(2), u.m(0), u.m(height)), None),
                    (Point(u.m(1), u.m(0), u.m(2)), Face.TRANSVERSE),
                )
            )
        )
        return geometry.Assembly(design=TRICERATOPS, structure=TRICERATOPS, items=tuple(marks))

    plan = drawing.plan(at(1)).svg()
    assert 'data-mark="pin0"' in plan
    assert 'data-mark="pin2"' not in plan
    assert "Support locations only" in plan
    assert plan == drawing.plan(at(3)).svg()
    assert drawing.isometric(at(1)).svg() != drawing.isometric(at(3)).svg()
    with pytest.raises(Missing, match="coincide"):
        drawing.plan(replace(at(1), items=at(1).items[:1]))


def test_span_profile_uses_the_resolved_assembly_and_accessories() -> None:
    line = span()
    temperature = u.celsius(35)
    model = geometry.assemble(line, temperature=temperature)
    svg = drawing.profile(model).svg()
    assert svg == drawing.profile(line, temperature=temperature).svg()
    assert svg != drawing.profile(line).svg()
    assert "300 m" in svg
    assert f"Phase sag {model.wires[0].sag.si:.2f} m" in svg
    assert f"Shield sag {model.wires[-1].sag.si:.2f} m" in svg
    root = ET.fromstring(svg)
    assert len(root.findall(".//*[@data-name='conductor']")) == 6
    assert len(root.findall(".//*[@data-name='shield wire']")) == len(line.shields)
    spacers = root.findall(".//*[@data-name='spacer']")
    assert Counter(p.get("data-station") for p in spacers) == {"100": 3, "200": 3}
    dampers = root.findall(".//*[@data-name='damper']")
    assert [d.get("data-station") for d in dampers] == ["1.75"] * len(line.shields)
    with pytest.raises(ValueError, match="resolved"):
        drawing.profile(model, temperature=temperature)
    with pytest.raises(TypeError, match="line"):
        drawing.profile(geometry.assemble(TRICERATOPS))


def test_svg_escapes_names_and_needs_no_raster_backend(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "resvg_py", None)
    title = 'Test "A" & <B>'
    view = drawing.elevation(replace(TRICERATOPS, name=title))
    svg = tmp_path / "frame.svg"
    view.save(svg)
    assert svg.read_text("utf8") == view.svg()
    assert ET.parse(svg).getroot().findtext("{*}title") == f"{title}, elevation"
    with pytest.raises(ImportError, match=r"openline\[drawing\]"):
        view.save(tmp_path / "missing.png")
    with pytest.raises(ValueError, match="extension"):
        view.save(tmp_path / "frame.pdf")


def test_render_a_png(tmp_path: Path) -> None:
    image = tmp_path / "frame.png"
    drawing.isometric(span()).save(str(image))
    assert image.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
