"""Areas and centroids of the stock used for scheduled pieces."""

import math

import pytest

from openline import units as u
from openline.structures.members import Role
from openline.structures.sections import Circle, EqualAngle, Pipe, Polygon, Rectangle, UnequalAngle


def test_section_geometry() -> None:
    rectangle = Rectangle(u.mm(20), u.mm(50))
    assert rectangle.area.to(u.mm2) == pytest.approx(1000)
    assert [x.to(u.mm) for x in rectangle.centroid] == pytest.approx([10, 25])
    angle = EqualAngle(u.mm(100), u.mm(10))
    assert angle.area.to(u.mm2) == pytest.approx(1900)
    assert angle.centroid[0].to(u.mm) == pytest.approx((1000 * 50 + 900 * 5) / 1900)
    assert UnequalAngle(u.mm(100), u.mm(50), u.mm(10)).area.to(u.mm2) == pytest.approx(1400)
    assert Circle(u.m(2)).area.si == pytest.approx(math.pi)
    assert Pipe(u.m(2), u.m(0.5)).area.si == pytest.approx(math.pi * 0.75)


def test_polygon_uses_its_local_origin_and_perimeter_order() -> None:
    corners = Rectangle(u.m(2), u.m(4)).corners
    polygon = Polygon(tuple((x + u.m(1000), y - u.m(20)) for x, y in corners))
    assert polygon.area == u.m2(8)
    assert polygon.centroid == (u.m(1001), u.m(-18))
    with pytest.raises(ValueError, match="intersect"):
        Polygon(tuple(corners[i] for i in (0, 2, 1, 3)))
    with pytest.raises(ValueError, match="counterclockwise"):
        Polygon(tuple(reversed(corners)))


def test_spatial_truss_preserves_the_located_bars() -> None:
    from dataclasses import replace

    from openline.catalog.structures.tower import APATOSAURUS
    from openline.materials import StructuralSteel
    from openline.records import Missing
    from openline.structures.geometry import Face
    from openline.structures.members import Role, Truss
    from openline.structures.schedule import Schedule

    raw = next(p.construction for p in APATOSAURUS.parts if isinstance(p.construction, Truss))
    stock = {role: EqualAngle(u.mm(90), u.mm(8)) for role in Role}
    schedule = Schedule.from_truss(
        raw, group="Truss", prefix="T", sections=stock, material=StructuralSteel
    )
    for bar, piece in zip(raw.bars, schedule.pieces, strict=True):
        assert (bar.start, bar.end) == (piece.start, piece.end)
    with pytest.raises(Missing, match="three dimensions"):
        Schedule.from_truss(
            replace(raw, face=Face.TRANSVERSE),
            group="Elevation",
            prefix="E",
            sections=stock,
            material=StructuralSteel,
        )


@pytest.mark.parametrize("stock", [Circle(u.mm(60)), Pipe(u.mm(60), u.mm(3))])
def test_round_stock_retains_its_bore_and_cut_length(stock: Circle) -> None:
    from openline.structures.geometry import Point
    from openline.structures.schedule import Piece

    start = Point(u.m(0), u.m(0), u.m(0))
    end = Point(u.m(3), u.m(4), u.m(0))
    piece = Piece.straight(start, end, mark="P", role=Role.CHORD, section=stock)
    assert piece.cut == u.m(5)
    assert piece.centroid(u.m(0)) == start
    assert piece.centroid(piece.cut) == end
    assert piece.mass(u.kg_per_m3(7850)).si == pytest.approx(5 * stock.area.si * 7850)


def test_shaft_mass_integrates_the_taper() -> None:
    from openline.structures.geometry import Point
    from openline.structures.schedule import Piece

    base = Point(u.m(0), u.m(0), u.m(0))
    shaft = Piece.tapered(
        base, base.raised(u.m(12)), mark="P", role=Role.CHORD, bottom=u.m(0.25), top=u.m(0.15)
    )
    assert shaft.mass(u.kg_per_m3(590)).si == pytest.approx(
        590 * 4 * math.pi * (0.25**2 + 0.15 * 0.25 + 0.15**2)
    )
