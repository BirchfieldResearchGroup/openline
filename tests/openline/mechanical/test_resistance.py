"""Member resistance equations with separate published and analytical checks."""

import pytest

from openline import units as u
from openline.limits import asce10


def test_asce10_leg_example() -> None:
    # ASCE/SEI 10-15 commentary, Example 2, single-bolt strut. Effective
    # slenderness from (3.7-7) at L/r = 119 and (3.7-8) at L/r = 200.
    for ratio, expected in ((60 + 119 / 2, 19.8), (200, 7.2)):
        force = asce10.compression(
            u.in2(0.53), modulus=u.ksi(29000), yield_strength=u.ksi(36), slenderness=ratio
        )
        assert force.to(u.klbf) / 0.53 == pytest.approx(expected, abs=0.05)


def test_net_section_and_rupture() -> None:
    for one, expected in ((True, 225), (False, 250)):
        assert asce10.tension(u.mm2(1000), yield_strength=u.mpa(250), one_leg=one).to(
            u.kn
        ) == pytest.approx(expected)
    assert asce10.block_shear(
        shear=u.mm2(1000),
        tension=u.mm2(400),
        yield_strength=u.mpa(250),
        ultimate_strength=u.mpa(400),
    ).to(u.kn) == pytest.approx(340)
    with pytest.raises(ValueError, match="positive"):
        asce10.tension(u.mm2(-1), yield_strength=u.mpa(250), one_leg=True)
