"""openline.ratings, by IEEE Std 738-2023: its own sample calculations (4.6), for Drake 26/7
ACSR at 100 °C in 40 °C air, a 0.61 m/s crosswind, and the sun at 11:00 on June 10 at 30°
north, on a line running east-west, in clear air at sea level. The samples state Drake's
diameter, its AC resistance, 7.283e-5 Ω/m at 25 °C and 8.688e-5 Ω/m at 75 °C (4.6.1.1), and
its heat capacity, 1310 J/(m·°C) (4.6.3), so each is rated as they state it; then catalog Drake,
and what a rating takes and refuses."""

from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from openline import ratings
from openline.catalog.conductors.astm import b232
from openline.conductors import Surface
from openline.environment import Atmosphere, Environment, Sun
from openline.ratings import _heat, _ieee738
from openline.records import Missing
from openline.units import (
    ResistancePerLength,
    Temperature,
    amperes,
    celsius,
    degrees,
    hz,
    j_per_m_k,
    m,
    m_per_s,
    mm,
    ohm_per_km,
    w_per_m2,
)

SURFACE = Surface(emissivity=0.8, absorptivity=0.8)
STATED = ((celsius(25), ohm_per_km(0.07283)), (celsius(75), ohm_per_km(0.08688)))
SAMPLE = _ieee738.Rated(
    diameter=mm(28.14), resistances=STATED, surface=SURFACE, heat_capacity=j_per_m_k(1310)
)
# 4.6.3 b): "assume that the increase in resistance is linear past 100 °C"
HOTTER = replace(SAMPLE, resistances=(*STATED, (celsius(200), ohm_per_km(0.1220))))
SUN = Sun(
    latitude=degrees(30),
    azimuth=degrees(90),
    when=datetime(2026, 6, 10, 11),
    atmosphere=Atmosphere.CLEAR,
)
WEATHER = Environment(
    air=celsius(40),
    wind=m_per_s(0.61),
    wind_angle=degrees(90),
    sun=SUN,
    elevation=m(0),
)
NIGHT = replace(  # 4.6.5: at 50 °C in 25 °C air, a 2.1 m/s wind at 62°, no sun
    WEATHER, air=celsius(25), wind=m_per_s(2.1), wind_angle=degrees(62), sun=w_per_m2(0)
)
AC = hz(60)
DRAKE = b232.DRAKE
HOUR = timedelta(hours=1)


def test_ieee_738_s_drake_loses_82_10_w_per_m_by_convection() -> None:  # 4.6.1
    assert _ieee738.convection(SAMPLE, celsius(100), WEATHER).si == pytest.approx(82.10, rel=1e-3)


def test_ieee_738_s_drake_loses_39_11_w_per_m_by_radiation() -> None:  # 4.6.1
    assert _ieee738.radiation(SAMPLE, celsius(100), WEATHER).si == pytest.approx(39.11, rel=1e-3)


def test_ieee_738_s_drake_gains_22_45_w_per_m_from_the_sun() -> None:  # 4.6.1
    solar = SURFACE.absorptivity * _ieee738.flux(SUN, m(0)).si * SAMPLE.diameter.si
    assert solar == pytest.approx(22.45, rel=1e-3)


def test_ieee_738_s_drake_resists_9_391e_5_ohm_per_m_at_100_c() -> None:  # 4.6.1, equation 33
    assert SAMPLE.resistance(celsius(100)).si == pytest.approx(9.391e-5, rel=1e-3)


def test_ieee_738_s_drake_is_rated_1025_a() -> None:  # 4.6.1
    assert _heat.held_current(SAMPLE, celsius(100), WEATHER).si == pytest.approx(1025, abs=1)


def test_ieee_738_s_drake_is_held_at_97_5_c_by_1000_a() -> None:  # 4.6.2
    held = _heat.held_temperature(SAMPLE, amperes(1000), WEATHER)
    assert held.to(celsius) == pytest.approx(97.5, abs=0.05)


def test_ieee_738_s_drake_warms_0_28_c_in_10_s_at_1200_a() -> None:  # 4.6.3
    seconds = timedelta(seconds=10)
    reached = _heat.reached_temperature(HOTTER, amperes(1200), WEATHER, celsius(100), seconds)
    assert reached.to(celsius) == pytest.approx(100.28, abs=0.01)


def test_ieee_738_s_drake_settles_at_119_6_c_at_1200_a() -> None:  # 4.6.3
    reached = _heat.reached_temperature(HOTTER, amperes(1200), WEATHER, celsius(100), 5 * HOUR)
    assert reached.to(celsius) == pytest.approx(119.6, abs=0.1)


def test_ieee_738_s_drake_reaches_125_c_in_15_min_at_1312_a() -> None:  # 4.6.4
    minutes = timedelta(minutes=15)
    current = _heat.reached_current(HOTTER, celsius(125), WEATHER, celsius(100), minutes)
    assert current.si == pytest.approx(1312, abs=3)


def test_ieee_738_s_drake_loses_63_31_w_per_m_by_convection_at_night() -> None:  # 4.6.5
    assert _ieee738.convection(SAMPLE, celsius(50), NIGHT).si == pytest.approx(63.31, rel=1e-3)


def test_ieee_738_s_drake_loses_12_01_w_per_m_by_radiation_at_night() -> None:  # 4.6.5
    assert _ieee738.radiation(SAMPLE, celsius(50), NIGHT).si == pytest.approx(12.01, rel=2e-3)


def test_ieee_738_s_drake_resists_7_986e_5_ohm_per_m_at_50_c() -> None:  # 4.6.5
    assert SAMPLE.resistance(celsius(50)).si == pytest.approx(7.986e-5, rel=1e-3)


def test_ieee_738_s_drake_cools_1_77_c_in_a_minute_at_night() -> None:  # 4.6.5
    minute = timedelta(minutes=1)
    after = _heat.reached_temperature(SAMPLE, amperes(678), NIGHT, celsius(50), minute)
    assert after.to(celsius) == pytest.approx(48.23, abs=0.1)


def test_the_sun_gives_no_heat_at_night() -> None:
    assert _ieee738.flux(replace(SUN, when=datetime(2026, 6, 10, 23)), m(0)) == w_per_m2(0)


def test_drake_s_wires_hold_ieee_738_s_1310_j_per_m_k() -> None:  # 4.6.3, by its wires
    capacity = ratings._rated(DRAKE, AC, SURFACE).heat_capacity
    assert capacity is not None
    assert capacity.si == pytest.approx(1310, rel=0.01)


def test_a_conductor_is_rated_from_its_resistance_at_25_75_and_200_c() -> None:
    rated = ratings._rated(DRAKE, AC, SURFACE)
    assert [at.to(celsius) for at, _ in rated.resistances] == [25, 75, 200]


def test_drake_carries_ieee_738_s_1025_a() -> None:  # 4.6.1, by its wires
    rated = ratings.ampacity(DRAKE, WEATHER, SURFACE, temperature=celsius(100), frequency=AC)
    assert rated.si == pytest.approx(1025, rel=0.01)


def test_drake_reaches_125_c_in_15_min_at_ieee_738_s_1312_a() -> None:  # 4.6.4, by its wires
    rated = ratings.ampacity(
        DRAKE,
        WEATHER,
        SURFACE,
        temperature=celsius(125),
        frequency=AC,
        duration=timedelta(minutes=15),
        initial=celsius(100),
    )
    assert rated.si == pytest.approx(1312, rel=0.01)


@pytest.mark.parametrize("degrees", [90, 100, 150])
def test_a_rating_s_current_holds_its_temperature(degrees: float) -> None:
    surface = Surface(emissivity=0.9, absorptivity=0.4)
    rated = ratings.ampacity(DRAKE, WEATHER, surface, temperature=celsius(degrees), frequency=AC)
    held = ratings.temperature(DRAKE, WEATHER, surface, current=rated, frequency=AC)
    assert held.to(celsius) == pytest.approx(degrees, abs=0.01)


def test_a_conductor_s_resistance_runs_without_a_step() -> None:  # equation 33, nearest two
    rated = ratings._rated(DRAKE, AC, SURFACE)
    below, above = (rated.resistance(celsius(at)).si for at in (75 - 1e-9, 75 + 1e-9))
    assert above == pytest.approx(below, rel=1e-9)


@pytest.mark.parametrize(
    "surface",
    [replace(SURFACE, emissivity=0.9), replace(SURFACE, absorptivity=0.4)],
    ids=["more emissive", "less absorptive"],
)
def test_a_cooler_surface_carries_more_current(surface: Surface) -> None:
    base, cooler = (
        ratings.ampacity(DRAKE, WEATHER, each, temperature=celsius(100), frequency=AC)
        for each in (SURFACE, surface)
    )
    assert base < cooler


def test_a_current_too_great_holds_no_steady_temperature() -> None:
    with pytest.raises(ValueError, match="above"):
        ratings.temperature(DRAKE, WEATHER, SURFACE, current=amperes(10000), frequency=AC)


def test_a_transient_from_a_steady_state_climbs_toward_the_new_one() -> None:
    held = ratings.temperature(DRAKE, WEATHER, SURFACE, current=amperes(1000), frequency=AC)
    reached = ratings.temperature(
        DRAKE,
        WEATHER,
        SURFACE,
        current=amperes(1200),
        frequency=AC,
        duration=timedelta(minutes=15),
        initial=held,
    )
    forever = ratings.temperature(DRAKE, WEATHER, SURFACE, current=amperes(1200), frequency=AC)
    assert held < reached < forever


def test_two_transients_in_turn_are_one_of_both_their_lengths() -> None:  # 10 s steps either way
    def after(initial: Temperature, minutes: int) -> Temperature:
        return ratings.temperature(
            DRAKE,
            WEATHER,
            SURFACE,
            current=amperes(1100),
            frequency=AC,
            duration=timedelta(minutes=minutes),
            initial=initial,
        )

    assert after(after(celsius(80), 2), 2).si == pytest.approx(after(celsius(80), 4).si, abs=1e-10)


def test_a_conductor_already_at_a_temperature_has_no_current_to_reach_it() -> None:
    with pytest.raises(ValueError, match="already"):
        ratings.ampacity(
            DRAKE,
            WEATHER,
            SURFACE,
            temperature=celsius(90),
            frequency=AC,
            duration=timedelta(minutes=15),
            initial=celsius(100),
        )


@pytest.mark.parametrize(
    ("duration", "initial"), [(HOUR, None), (None, celsius(75))], ids=["duration", "initial"]
)
def test_a_rating_over_a_duration_takes_an_initial_temperature_and_only_it_does(
    duration: timedelta | None, initial: Temperature | None
) -> None:
    with pytest.raises(TypeError, match="takes an initial temperature, and only it does"):
        ratings.temperature(
            DRAKE,
            WEATHER,
            SURFACE,
            current=amperes(1000),
            frequency=AC,
            duration=duration,
            initial=initial,
        )


def test_a_transient_rating_takes_a_positive_duration() -> None:
    with pytest.raises(ValueError, match="positive duration"):
        ratings.temperature(
            DRAKE,
            WEATHER,
            SURFACE,
            current=amperes(1000),
            frequency=AC,
            duration=timedelta(0),
            initial=celsius(75),
        )


def test_a_transient_rating_takes_a_heat_capacity() -> None:
    without = replace(SAMPLE, heat_capacity=None)
    with pytest.raises(Missing, match="heat capacity"):
        _heat.reached_temperature(without, amperes(1000), WEATHER, celsius(75), HOUR)


def test_stated_resistances_run_straight_between_and_beyond_their_temperatures() -> None:
    at = {t: SAMPLE.resistance(celsius(t)).to(ohm_per_km) for t in (50, 100)}
    assert at == pytest.approx({50: (0.07283 + 0.08688) / 2, 100: 0.08688 + 0.5 * 0.01405})


@pytest.mark.parametrize(
    "given", [STATED[:1], (STATED[1], STATED[0])], ids=["one temperature", "hotter first"]
)
def test_resistances_run_from_the_coldest_of_two_temperatures_or_more(
    given: tuple[tuple[Temperature, ResistancePerLength], ...],
) -> None:
    with pytest.raises(ValueError, match="coldest of two temperatures or more"):
        replace(SAMPLE, resistances=given)
