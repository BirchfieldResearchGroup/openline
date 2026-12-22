"""End actions in the supporting structure's axes."""

import math
from dataclasses import replace

import pytest

from openline import mechanical as m
from openline import units as u
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V
from openline.catalog.structures.tower import PATAGOTITAN
from openline.environment import Earth
from openline.lines import Circuit, Line, Strung

STRINGING = Strung(u.kn(17.7), u.celsius(15))


@pytest.fixture(scope="module")
def line() -> Line:
    circuit = Circuit.uniform(
        TERN,
        PATAGOTITAN.phases,
        STRINGING,
        insulator=SUSPENSION_765_35,
        yoke=SIX_381_V,
        voltage=u.kv(765),
    )
    return Line(
        structure=PATAGOTITAN,
        height=u.m(0),
        span=u.m(426.72),
        circuits=(circuit,),
        shields=(),
        earth=Earth(u.ohm_m(100), 10),
    )


def test_inclined_span_matches_arc_length_and_end_slopes(line: Line) -> None:
    rise = u.m(30)
    span = line.span
    temperature = STRINGING.temperature
    load = m.SpanLoad(line, "start", temperature, rise=rise)
    left = load.pulls[0]
    right = replace(load, end="end").pulls[0]
    h = STRINGING.tension.si
    w = m.weight(TERN).si
    length = math.hypot(2 * h / w * math.sinh(w * span.si / (2 * h)), rise.si)
    assert left.along.si == pytest.approx(6 * h)
    assert right.along.si == pytest.approx(-6 * h)
    assert left.up.si + right.up.si == pytest.approx(-6 * w * length)
    assert left.up > right.up

    def drop(at: float) -> float:
        return m.sag(TERN, STRINGING, span, temperature, rise=rise, at=at).si

    assert drop(0) == drop(1) == 0
    step = 1e-5
    # Differentiate the physical height at each support independently of pull recovery.
    first = rise.si - (4 * drop(step) - drop(2 * step)) / (2 * step)
    last = rise.si + (4 * drop(1 - step) - drop(1 - 2 * step)) / (2 * step)
    assert left.up.si == pytest.approx(6 * h * first / span.si, rel=1e-8)
    assert right.up.si == pytest.approx(-6 * h * last / span.si, rel=1e-8)


def test_inclined_weather_load_reverses_in_the_same_axes(line: Line) -> None:
    wind = m.Wind(speed=u.m_per_s(18), direction=u.degrees(74), density=u.kg_per_m3(1.2), drag=1.1)
    ice = m.Ice(thickness=u.mm(10), density=u.kg_per_m3(900))
    start = m.SpanLoad(
        line, "start", u.celsius(-4), wind=wind, ice=ice, bearing=u.degrees(35), rise=u.m(67)
    )
    a = start.pulls[0]
    b = replace(start, end="end").pulls[0]
    reverse = replace(start, end="end", bearing=u.degrees(215), rise=-start.rise).pulls[0]
    for name in ("across", "along", "up"):
        assert getattr(reverse, name).si == pytest.approx(getattr(a, name).si)
    # The two end actions must sum to a vector parallel to the distributed load.
    s, c = math.sin(start.bearing.si), math.cos(start.bearing.si)
    x, y, z = a.across.si + b.across.si, a.along.si + b.along.si, a.up.si + b.up.si
    assert x * s + y * c == pytest.approx(0, abs=1e-7)
    t = ice.thickness.si
    diameter = TERN.diameter.si
    weight = m.weight(TERN).si + math.pi * t * (diameter + t) * ice.density.si * u.GRAVITY
    pressure = wind.pressure.si * wind.drag * math.sin(wind.direction.si - start.bearing.si) ** 2
    assert (x * c - y * s) / -z == pytest.approx(pressure * (diameter + 2 * t) / weight)


def test_line_turn_and_hot_span(line: Line) -> None:
    load = m.SpanLoad(line, "start", u.celsius(55), bearing=u.degrees(30), rise=u.m(10))
    a = load.pulls[0]
    b = replace(load, end="end", bearing=u.degrees(-30)).pulls[0]
    h = m.tension(TERN, STRINGING, line.span, load.temperature, rise=load.rise)
    assert a.across.si + b.across.si == pytest.approx(6 * h.si)
    assert a.along.si + b.along.si == pytest.approx(0)
    assert h < STRINGING.tension
    with pytest.raises(ValueError, match="finite"):
        replace(load, rise=u.m(math.inf))
    with pytest.raises(ValueError, match="finite"):
        replace(load, bearing=u.degrees(math.nan))


def test_span_loads_reach_both_pins_of_each_proposed_hanger(line: Line) -> None:
    load = m.SpanLoad(line, "start", STRINGING.temperature)
    case = m.LoadCase(name="Installed", loads=(m.SelfWeight(), load, replace(load, end="end")))
    result = m.analyze(PATAGOTITAN, case, order=2, divisions=2)
    assert result.history[-1].residual <= 1e-8
    for phase in PATAGOTITAN.phases:
        state = result.support(phase)
        assert len(state.tensions) == 2
        assert all(f.si > 0 for f in state.tensions)
        assert tuple(r.joint for r in state.reactions) == phase.joints
        assert all(r.up.si < 0 for r in state.reactions)
