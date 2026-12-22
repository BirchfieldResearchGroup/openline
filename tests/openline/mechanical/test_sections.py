"""Independent section properties in the physical drawing units."""

import math

import pytest

from openline import units as u
from openline.records import Missing
from openline.structures.sections import Circle, EqualAngle, Pipe, Polygon, Rectangle, UnequalAngle


def test_section_properties() -> None:
    r = Rectangle(u.mm(20), u.mm(50))
    assert r.area.to(u.mm2) == pytest.approx(1000)
    assert r.inertia.y.to(u.mm4) == pytest.approx(20 * 50**3 / 12)
    assert r.inertia.z.to(u.mm4) == pytest.approx(50 * 20**3 / 12)
    assert r.moduli[0].to(u.mm3) == pytest.approx(20 * 50**2 / 6)
    assert r.radii[1].to(u.mm) == pytest.approx(20 / math.sqrt(12))
    square = Rectangle(u.m(1), u.m(1))
    assert square.torsion.si == pytest.approx(0.140577014955, rel=1e-9)
    a = EqualAngle(u.mm(100), u.mm(10))
    assert a.area.to(u.mm2) == pytest.approx(1900)
    assert a.centroid[0].to(u.mm) == pytest.approx((1000 * 50 + 900 * 5) / 1900)
    assert a.inertia.yz.si < 0
    assert a.principal.angle.to(u.degrees) == pytest.approx(45)
    assert a.principal.major.si + a.principal.minor.si == pytest.approx(
        a.inertia.y.si + a.inertia.z.si
    )
    assert UnequalAngle(u.mm(100), u.mm(50), u.mm(10)).area.to(u.mm2) == pytest.approx(1400)
    assert Circle(u.m(2)).torsion.si == pytest.approx(math.pi / 2)
    assert Pipe(u.m(2), u.m(0.5)).area.si == pytest.approx(math.pi * 0.75)
    poly = Polygon(r.corners)
    assert poly.inertia == r.inertia
    with pytest.raises(Missing):
        _ = poly.torsion
    with pytest.raises(ValueError, match="intersect"):
        Polygon(tuple(r.corners[i] for i in (0, 2, 1, 3)))
