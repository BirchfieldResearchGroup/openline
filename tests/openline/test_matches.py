"""Catalog selection, physical line construction and indexed equivalent-pi fits."""

import cmath
import json
import math
import sys
import zipfile
from collections.abc import Iterable, Iterator
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from openline import catalog, electrical, matching, mechanical
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b231 import ARBUTUS
from openline.catalog.conductors.astm.b232 import CARDINAL, DRAKE, PIGEON
from openline.catalog.conductors.csa.c49 import BANTAM
from openline.catalog.hardware.disc_string import TM_1A_69, TM_1A_230_12
from openline.catalog.hardware.insulator_string import SUSPENSION_400_4060
from openline.catalog.hardware.yoke import QUAD_400_V, SIX_406_V, Y2TT050S1800
from openline.catalog.structures.frame import TRICERATOPS
from openline.catalog.structures.pole import (
    AGILISAURUS,
    BURIOLESTES,
    GARGOYLEOSAURUS,
    MINMI,
    ORODROMEUS,
    THESCELOSAURUS,
)
from openline.catalog.structures.tower import (
    AMARGASAURUS,
    DEINONYCHUS,
    MAMENCHISAURUS,
    THERIZINOSAURUS,
)
from openline.catalog.structures.tower import TYRANNOSAURUS as LCRA
from openline.conductors import ACS, CCS, Conductor, SteelStrand
from openline.conductors.astm import B232
from openline.conductors.csa import C49
from openline.environment import Earth
from openline.hardware import Bundle, InsulatorString, Yoke
from openline.limits import voltage_violations
from openline.limits.nesc import FINAL_UNLOADED, GROUND
from openline.lines import Line
from openline.matching import candidates as _candidates
from openline.matching import search as _matches
from openline.matching import storage
from openline.matching.result import Match
from openline.records import Missing
from openline.structures import LowestCrossarm, Structure
from openline.units import (
    Conductance,
    Frequency,
    Length,
    Reactance,
    Resistance,
    Susceptance,
    celsius,
    degrees,
    hz,
    inch,
    km,
    kv,
    m,
    mm,
    ohm_m,
    ohm_per_m,
    ohms,
    s_per_m,
    siemens,
)

type Given = tuple[Resistance, Reactance, Susceptance, Conductance]

AT = celsius(50)
HZ = hz(60)
# How closely matching keeps a value: a relative 2**-21, rounded to nearest.
KEPT = 2.0**-_candidates._BITS
# No steel; one layer of aluminum over a steel wire; two and three layers over a steel core.
GIVEN = (ARBUTUS, PIGEON, DRAKE, CARDINAL)
WIRES = _candidates._wires(GIVEN, AT, HZ)


def table(
    structure: Structure[Any],
    voltage: float,
    wires: "_candidates._Wires" = WIRES,
    strings: Iterable[InsulatorString] | None = None,
    yokes: Iterable[Yoke] = (),
    bundled: bool = False,
    blocks: tuple[int, ...] = (0,),
) -> _candidates._Table:
    """A structure's candidates for a line voltage in kV, of the conductors given, on
    ``strings``, by default the catalog's of that voltage, and with one conductor a phase or a
    bundle on ``yokes``; with ``bundled``, a bundle alone; fitted at each of the circuits
    ``blocks`` names, the first alone by default."""
    stand = _candidates._stand(structure)
    tried = _candidates._strings(kv(voltage)) if strings is None else tuple(strings)
    ways = _candidates.held_with(stand, tried, yokes)
    if bundled:
        ways = tuple(w for w in ways if all(yoke for c in w for _, _, yoke in c))
    settings = _candidates._settings(stand, kv(voltage))
    return _candidates._entries(stand, *settings, wires, ways, AT, HZ, kv(voltage), blocks)


FRAME = table(TRICERATOPS, 230)  # each of the eight 230 kV strings
TOWER = MAMENCHISAURUS  # two circuits at 380 kV, four conductors a phase, built at one height
BUNDLED = table(TOWER, 380, yokes=(QUAD_400_V,), bundled=True)
SIX = table(LCRA, 765, yokes=(SIX_406_V,), bundled=True)  # six conductors a phase


def lines(table: _candidates._Table) -> Iterator[Line]:
    return (table.line(row) for row in range(len(table.way)))


match_frame = partial(
    matching.matches, voltage=kv(230), structures=(TRICERATOPS,), conductors=GIVEN, yokes=()
)


def positive(
    line: Line, circuit: str | None = None, frequency: Frequency = HZ
) -> tuple[complex, complex]:
    """A line's positive-sequence impedance, in Ω/m, and admittance, in S/m, of a circuit, its
    first by default, at 50 °C, by ``electrical.parameters``."""
    found = electrical.parameters(line, temperature=AT, frequency=frequency)
    own = found.circuit(circuit or line.circuit_names[0]).positive
    return own.impedance.to(ohm_per_m), own.admittance.to(s_per_m)


def given(line: Line, length: Length, frequency: Frequency = HZ) -> Given:
    """A line's equivalent pi at 50 °C and a length, as ``matches`` takes it."""
    z, y = positive(line, frequency=frequency)
    surge = cmath.sqrt(z / y)
    angle = cmath.sqrt(z * y) * length.si
    series = surge * cmath.sinh(angle)
    shunt = 2 / surge * cmath.tanh(angle / 2)
    return ohms(series.real), Reactance(series.imag), Susceptance(shunt.imag), siemens(shunt.real)


def test_a_short_line_s_equivalent_pi_is_its_impedance_and_admittance_by_its_length() -> None:
    z, y = np.array([4e-5 + 4e-4j]), np.array([3e-9j])
    series, shunt = _matches._pi(y / z, np.sqrt(z * y), np.array([10.0]))
    assert (series[0], shunt[0]) == pytest.approx((10 * z[0], 10 * y[0]), rel=1e-9)


def test_a_lossless_line_s_equivalent_pi_is_its_sine_and_tangent() -> None:
    length = 400e3
    surge, turn = math.sqrt(4e-4 / 3e-9), math.sqrt(4e-4 * 3e-9) * length
    series, shunt = _matches._pi(
        np.array([1 / surge**2]), np.array([1j * turn / length]), np.array([length])
    )
    assert series[0] == pytest.approx(1j * surge * math.sin(turn), rel=1e-12)
    assert shunt[0] == pytest.approx(2j / surge * math.tan(turn / 2), rel=1e-12)


@pytest.mark.parametrize(
    "table", [FRAME, BUNDLED, SIX], ids=["one conductor a phase", "four a phase", "six a phase"]
)
def test_a_table_s_values_are_the_line_s(table: _candidates._Table) -> None:
    for row, line in enumerate(lines(table)):  # measured within 7e-16
        z, y = positive(line)
        assert table.key[row] == pytest.approx(y / z, rel=KEPT, abs=0)
        assert table.gamma[row] == pytest.approx(cmath.sqrt(z * y), rel=KEPT, abs=0)


def test_each_circuit_fitted_has_its_own_values_in_the_line_s() -> None:
    found = table(TOWER, 380, yokes=(QUAD_400_V,), bundled=True, blocks=(0, 1))
    assert set(found.circuit) == {0, 1}
    for row in range(len(found.way)):
        z, y = positive(*found.fitted(row))
        assert found.key[row] == pytest.approx(y / z, rel=KEPT, abs=0)
        assert found.gamma[row] == pytest.approx(cmath.sqrt(z * y), rel=KEPT, abs=0)


def test_a_circuit_that_mirrors_another_has_its_values() -> None:
    found = table(GARGOYLEOSAURUS, 69, blocks=(0, 1))
    west, east = (found.circuit == block for block in (0, 1))
    np.testing.assert_allclose(found.key[east], found.key[west], rtol=KEPT, atol=0)
    np.testing.assert_allclose(found.gamma[east], found.gamma[west], rtol=KEPT, atol=0)


def test_a_table_of_many_conductors_interpolates_the_earth_to_the_line_s_values() -> None:
    many = _candidates._wires(catalog.of(B232)[:40], AT, HZ)  # more than the earth's 16 points
    found = table(MINMI, 69, many)
    assert len(found.way) > 16
    for row in range(0, len(found.way), 7):
        z, y = positive(found.line(row))
        assert found.key[row] == pytest.approx(y / z, rel=KEPT, abs=0)
        assert found.gamma[row] == pytest.approx(cmath.sqrt(z * y), rel=KEPT, abs=0)


@pytest.mark.parametrize(("route", "length"), [(km(1), None), (km(80), None), (km(80), km(80))])
def test_a_line_is_recovered_from_its_own_equivalent_pi(
    route: Length, length: Length | None
) -> None:
    line = FRAME.line(len(FRAME.way) // 2)
    (best,) = match_frame(*given(line, route), length=length, limit=1)
    assert best.line == line
    assert best.length.si == pytest.approx(route.si, rel=KEPT)
    assert best.error < 4 * KEPT


def test_a_line_is_recovered_at_another_frequency() -> None:
    line = FRAME.line(len(FRAME.way) // 2)
    (best,) = match_frame(*given(line, km(80), hz(50)), frequency=hz(50), limit=1)
    assert best.line == line
    assert best.error < 4 * KEPT


def test_combined_candidates_are_searched_as_one_catalog_the_first_s_lines_first() -> None:
    among = partial(matching.Candidates, kv(230), conductors=GIVEN, yokes=())
    frame = among(structures=(TRICERATOPS,))
    twin = among(structures=(replace(TRICERATOPS, name="Twin"),))
    args = given(FRAME.line(0), km(80))
    assert frame.matches(*args, circuits=(1, 2)) == match_frame(*args, circuits=(1, 2))
    each = (*frame.matches(*args), *twin.matches(*args))
    expected = tuple(sorted(each, key=lambda fit: fit.error))
    assert (frame + twin).matches(*args) == expected
    assert (frame + twin).matches(*args, within=expected[9].error, limit=5) == expected[:5]
    assert (twin + frame).matches(*args, limit=1)[0].line.structure.name == "Twin"


def test_candidates_combine_at_one_voltage_temperature_and_frequency() -> None:
    among = partial(matching.Candidates, structures=(TRICERATOPS,), conductors=(DRAKE,), yokes=())
    warm, slow = among(kv(230), temperature=celsius(75)), among(kv(230), frequency=hz(50))
    for other in (among(kv(161)), warm, slow):
        with pytest.raises(ValueError, match="one voltage, temperature and frequency"):
            among(kv(230)) + other


@pytest.mark.parametrize("scaled", ["R", "X", "B", "G"])
def test_error_is_the_largest_relative_difference_in_series_and_shunt(scaled: str) -> None:
    line = FRAME.line(0)
    R, X, B, G = given(line, km(80))
    shunt = complex(G.si, B.si)
    asked = {
        "R": (1.1 * R, X, B, G),
        "X": (R, 1.1 * X, B, G),
        "B": (R, X, 1.1 * B, G),
        "G": (R, X, B, siemens(G.si + 0.1 * B.si)),
    }[scaled]
    found = match_frame(*asked, length=km(80))
    match = next(match for match in found if match.line == line)
    asked_shunt = complex(asked[3].si, asked[2].si)
    expected = max(
        abs(R.si / asked[0].si - 1),
        abs(X.si / asked[1].si - 1),
        abs(shunt - asked_shunt) / abs(asked_shunt),
    )
    assert match.error == pytest.approx(expected, abs=4 * KEPT)


@pytest.mark.parametrize("count", [2, 3])
@pytest.mark.parametrize("length", [None, km(80)], ids=["inferred", "given"])
def test_parallel_circuits_recover_the_line_and_its_route_length(
    count: int, length: Length | None
) -> None:
    line = FRAME.line(0)
    R, X, B, G = given(line, km(80))
    branch = (R / count, X / count, B * count, G * count)
    (best,) = match_frame(
        *branch, circuits=(1, count), length=length, distance=km(79), within=4 * KEPT, limit=1
    )
    assert (best.line, best.circuit, best.circuits) == (line, "main", count)
    assert best.length.to(km) == pytest.approx(80)
    assert f"{count} circuits in parallel" in str(best)
    assert match_frame(*branch, circuits=count, length=length, distance=km(81), within=KEPT) == ()


def test_parallel_counts_share_one_ranking_and_limit() -> None:
    R, X, B, G = given(FRAME.line(0), km(80))
    branch = (R / 2, X / 2, B * 2, G * 2)
    expected = [fit for n in (1, 2, 3) for fit in match_frame(*branch, circuits=n)]
    expected.sort(key=lambda fit: (fit.error, fit.circuits))
    counts = (3, 1, 2, 2)
    assert match_frame(*branch, circuits=counts) == tuple(expected)
    cutoff = expected[7].error
    assert match_frame(*branch, circuits=iter(counts), within=cutoff, limit=5) == tuple(
        expected[:5]
    )


@pytest.mark.parametrize("counts", [(), 0, -1, (2, True), (1, 0), 1.5])
def test_parallel_counts_must_be_positive_integers(counts: Any) -> None:
    with pytest.raises(ValueError, match="positive integers"):
        match_frame(*given(FRAME.line(0), km(80)), circuits=counts)


def test_custom_index_respects_hardware_and_temperature_and_is_reused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    args = given(FRAME.line(0), km(80))
    match = partial(
        matching.matches,
        *args,
        voltage=kv(69),
        structures=[MINMI],
        conductors=[DRAKE],
        insulators=[TM_1A_69],
        yokes=[Y2TT050S1800],
    )
    warm = match(temperature=celsius(75))
    assert len(warm) == 2
    assert all(row.line.structure == MINMI for row in warm)
    phases = [row.line.circuits[0].phases[0] for row in warm]
    assert {p.conductor for p in phases} == {DRAKE}
    assert {p.insulator for p in phases} == {TM_1A_69}
    assert {p.yoke for p in phases} == {None, Y2TT050S1800}
    assert warm[0].error != pytest.approx(match()[0].error)
    monkeypatch.setattr(_candidates, "build", lambda *args: pytest.fail("rebuilt custom index"))
    assert match(temperature=celsius(75), limit=1) == warm[:1]


def test_by_default_phase_conductors_are_searched_not_shield_and_guy_wire() -> None:
    searched = _candidates._phase_conductors()
    wire = [each for each in catalog.of(Conductor) if isinstance(each, (ACS, CCS, SteelStrand))]
    assert not any(isinstance(each, (ACS, CCS, SteelStrand)) for each in searched)
    assert len(searched) + len(wire) == len(catalog.of(Conductor))


def test_a_match_prints_its_structure_height_circuit_hardware_length_and_error() -> None:
    line = BUNDLED.line(0)  # on Vs its drawing fixes, the line chooses no string
    best = Match(line=line, circuit="2", length=km(80), error=1e-4)
    assert str(best) == (
        f"Mamenchisaurus at 38 m, circuit 2: 4 × {ARBUTUS.title}; {QUAD_400_V.title}; "
        "80 km: 1.0e-04"
    )


def test_a_match_of_one_circuit_prints_its_string_and_no_circuit() -> None:
    line = FRAME.line(0)
    string = line.circuits[0].phases[0].insulator
    assert string is not None
    best = Match(line=line, length=km(80), error=1e-4)
    assert best.circuit == "main"
    with pytest.raises(ValueError, match="no circuit 'west'"):
        replace(best, circuit="west")
    conductor = line.circuits[0].phases[0].conductor.title
    assert (
        str(best)
        == f"Triceratops at {line.height}: 1 × {conductor}; {string.title}; 80 km: 1.0e-04"
    )


@pytest.mark.parametrize(
    "values",
    [(0, 30, 4e-4, 0), (3, 0, 4e-4, 0), (3, 30, 0, 0), (3, 30, 4e-4, -1e-9)],
    ids=["R", "X", "B", "G"],
)
def test_matches_needs_positive_values(values: tuple[float, float, float, float]) -> None:
    R, X, B, G = values
    with pytest.raises(ValueError, match="positive R, X and B"):
        matching.matches(ohms(R), Reactance(X), Susceptance(B), siemens(G), voltage=kv(69))


@pytest.mark.parametrize(
    ("length", "distance", "within", "limit"),
    [
        pytest.param(km(0), None, None, None, id="zero length"),
        pytest.param(None, km(0), None, None, id="zero distance"),
        pytest.param(None, None, 0.0, None, id="zero tolerance"),
        pytest.param(None, None, None, 0, id="zero limit"),
        pytest.param(None, None, None, -1, id="negative limit"),
        pytest.param(None, None, None, True, id="boolean limit"),
    ],
)
def test_search_constraints_must_be_positive(
    length: Length | None, distance: Length | None, within: float | None, limit: int | None
) -> None:
    with pytest.raises(ValueError, match="matches needs a positive"):
        match_frame(
            *given(FRAME.line(0), km(80)),
            length=length,
            distance=distance,
            within=within,
            limit=limit,
        )


def test_distance_clamps_the_projection_and_scores_the_pi_at_that_length() -> None:
    line = FRAME.line(0)
    args = given(line, km(80))
    distance = km(81)
    fits = match_frame(*args, distance=distance)
    assert all(fit.length >= distance for fit in fits)
    clamped = next(fit for fit in fits if fit.line == line)
    fixed = next(fit for fit in match_frame(*args, length=distance) if fit.line == line)
    assert clamped == fixed
    assert clamped.error > 0
    assert match_frame(*args, length=km(80), distance=distance) == ()


def test_a_structure_gives_a_candidate_for_each_string_of_its_voltage() -> None:
    strings = {line.circuits[0].phases[0].insulator for line in lines(FRAME)}
    assert strings == set(_candidates._strings(kv(230)))
    assert len(strings) == 8  # TM-1A to TM-2B, of 12 and 14 discs
    assert len(FRAME.way) == len(GIVEN) * 8  # one conductor a phase


def test_a_structure_that_lists_no_height_stands_where_it_keeps_the_ground_clearance() -> None:
    for line in lines(FRAME):  # NESC (1977), Rule 232, at 49 °C
        phase = line.circuits[0].phases[0]
        assert isinstance(phase.conductor, Conductor)
        sag = mechanical.sag(phase.conductor, phase.strung, span=line.span, temperature=celsius(49))
        lowest = min(at.height for p in line.circuits[0].phases for at in p.held)
        clear = line.height + lowest - sag
        assert 0 <= clear.si - GROUND.at(kv(230)).si < _candidates._STEP  # rounded up


def test_a_bundle_keeps_the_ground_clearance_under_its_lowest_conductor() -> None:
    line = SIX.line(0)  # six conductors on a hexagon, its side 16 in, a level side uppermost
    phase = line.circuits[0].phases[0]
    assert phase.bundle == Bundle(6, inch(16))
    assert SIX_406_V.drop is not None
    sag = mechanical.sag(phase.conductor, phase.strung, span=line.span, temperature=celsius(49))
    apex = min(a.point.height for a in line.structure.phases)
    lowest = apex - SIX_406_V.drop - m(2 * inch(16).si * math.sin(math.pi / 3))
    clear = line.height + lowest - sag
    assert 0 <= clear.si - GROUND.at(kv(765)).si < _candidates._STEP  # rounded up


def test_a_candidate_whose_wires_would_reach_the_earth_is_left_out() -> None:
    low = replace(TOWER, datum=LowestCrossarm((m(4),)))  # its strings hang 5 m and more
    assert len(table(low, 380).way) == 0


def test_a_conductor_without_its_lay_is_left_out(monkeypatch: pytest.MonkeyPatch) -> None:
    cached = (_candidates._strung_values, _candidates._wires)
    for each in cached:
        each.cache_clear()
    monkeypatch.setattr(C49, "strandings", {})
    try:
        assert _candidates._wires((BANTAM, DRAKE), AT, HZ).conductors == (DRAKE,)
    finally:
        for each in cached:
            each.cache_clear()


def test_a_davit_pole_whose_pole_is_left_to_the_line_is_no_candidate() -> None:
    with pytest.raises(Missing, match="its davits' pole is left to the line"):
        table(replace(AGILISAURUS, reference_pole=None), 69)


def test_a_davit_pole_is_a_candidate_on_its_reference_pole() -> None:
    found = table(AGILISAURUS, 69)
    assert len(found.way) == len(GIVEN) * len(_candidates._strings(kv(69)))
    assert {line.structure for line in lines(found)} == {AGILISAURUS.reference_installation}


def test_a_structure_whose_circuits_are_not_settled_is_no_candidate() -> None:
    with pytest.raises(Missing, match="circuits not settled by the drawing"):
        table(
            replace(
                TRICERATOPS,
                supports=tuple(replace(a, circuit=None) for a in TRICERATOPS.supports),
            ),
            230,
        )


@pytest.mark.parametrize(("voltage", "names"), [(380, ("1", "2")), (110, ("3", "4"))])
def test_a_mast_of_two_voltages_takes_a_line_on_the_circuits_rated_for_its_voltage(
    voltage: int, names: tuple[str, str]
) -> None:
    (found,) = _candidates.build(kv(voltage), chosen=(THERIZINOSAURUS,), strung=(DRAKE,)).tables
    assert {line.circuit_names for line in lines(found)} == {names}
    assert {found.fitted(row)[1] for row in range(len(found.way))} <= set(names)


def test_a_mixed_voltage_mast_needs_a_circuit_at_the_selected_rating() -> None:
    with pytest.raises(Missing, match="no circuit is rated for 400 kV"):
        _candidates.build(kv(400), chosen=(THERIZINOSAURUS,), strung=(DRAKE,))


@pytest.mark.parametrize(("angle", "expected"), [(0, {"1"}), (90, {"1"}), (25, {"1", "2"})])
def test_mirror_equivalence_depends_on_the_strung_bundle(angle: int, expected: set[str]) -> None:
    yoke = replace(Y2TT050S1800, bundle=Bundle(2, inch(18), degrees(angle)))
    (found,) = _candidates.build(
        kv(69), chosen=(GARGOYLEOSAURUS,), strung=(DRAKE,), strings=(TM_1A_69,), yokes=(yoke,)
    ).tables
    fitted: dict[int, set[str]] = {}
    for row in range(len(found.way)):
        line, circuit = found.fitted(row)
        fitted.setdefault(line.circuits[0].phases[0].bundle.count, set()).add(circuit)
        z, y = positive(line, circuit)
        assert (found.key[row], found.gamma[row]) == pytest.approx(
            (y / z, cmath.sqrt(z * y)), rel=KEPT, abs=0
        )
    assert fitted == {1: {"1"}, 2: expected}


def test_a_structure_no_string_given_hangs_from_is_no_candidate() -> None:
    with pytest.raises(Missing, match="no insulator string given suits its supports"):
        table(AMARGASAURUS, 400, strings=())


def test_no_structure_can_carry_a_line_above_every_rating() -> None:
    with pytest.raises(Missing, match="at 1000 kV: none is rated for it"):
        _candidates.build(kv(1000), strung=GIVEN)


@pytest.mark.parametrize(("voltage", "expected"), [(66, MINMI), (69, MINMI), (115, TRICERATOPS)])
def test_default_selection_uses_the_lowest_usable_rating_and_skips_duplicate_geometry(
    monkeypatch: pytest.MonkeyPatch, voltage: int, expected: Structure[Any]
) -> None:
    twin = replace(MINMI, name="Twin")
    restrict_structures(monkeypatch, (MINMI, twin, TRICERATOPS))
    live = _candidates.build(kv(voltage), strung=(DRAKE,), yokes=())
    assert live.voltage == kv(voltage)
    assert live.tables[0].voltage_class in expected.voltages
    assert [table.structure for table in live.tables] == [expected]


@pytest.mark.parametrize(("voltage", "rating"), [(69, 115), (132, 138), (345, 345)])
def test_an_explicit_structure_at_an_unlisted_voltage_takes_its_lowest_rating_at_or_above(
    voltage: int, rating: int
) -> None:
    built = _candidates.build(kv(voltage), chosen=(TRICERATOPS,), strung=(DRAKE,), yokes=())
    (found,) = built.tables
    assert (found.structure, found.voltage_class) == (TRICERATOPS, kv(rating))
    assert (voltage_violations(found.line(0, voltage=kv(voltage))) == ()) == (voltage < 345)


def test_a_failed_selection_reports_the_structure_and_reason() -> None:
    with pytest.raises(Missing, match=r"no insulator string given suits its supports \(Minmi\)"):
        _candidates.build(kv(69), chosen=(MINMI,), strung=(DRAKE,), strings=())


@pytest.mark.parametrize(
    ("voltage", "strand"),
    [
        (69, a475_hs.IN_3_8),
        (161, a475_hs.IN_3_8),
        (200, a475_hs.IN_3_8),  # an educated guess: the manual names none between
        (230, a475_hs.IN_1_2),
        (765, a475_hs.IN_1_2),
    ],
    ids=lambda value: None if isinstance(value, Conductor) else f"{value} kV",
)
def test_shield_wires_are_sized_by_line_voltage(voltage: float, strand: Conductor) -> None:
    assert _candidates._shield_wire(kv(voltage)) is strand  # USBR manual, p. 108


def test_every_candidate_has_one_span_earth_and_stringing() -> None:
    line = next(line for line in lines(FRAME) if line.circuits[0].phases[0].conductor is DRAKE)
    earth = Earth(resistivity=ohm_m(100), relative_permittivity=10)
    strung = mechanical.strung(DRAKE, FINAL_UNLOADED, span=m(213.4), core=DRAKE.grades[0])
    assert (line.span, line.earth) == (m(213.4), earth)  # USBR manual, p. 34
    assert line.circuits[0].phases[0].strung == strung  # USBR manual, p. 27
    assert [shield.conductor for shield in line.shields] == [a475_hs.IN_1_2] * 2


def test_a_tower_takes_the_bundle_tried_on_every_circuit() -> None:
    phases = [p for line in lines(BUNDLED) for circuit in line.circuits for p in circuit.phases]
    assert {len(line.circuits) for line in lines(BUNDLED)} == {2}
    assert {phase.conductor for phase in phases} == set(GIVEN)
    assert {phase.yoke for phase in phases} == {QUAD_400_V}


def bundles(ways: tuple[_candidates.Hung, ...]) -> list[Bundle]:
    """The bundle of each way's first phase, in order."""
    return [way[0][0][2].bundle if way[0][0][2] is not None else Bundle(1) for way in ways]


def test_a_structure_is_tried_with_one_conductor_then_each_bundle_a_suited_yoke_holds() -> None:
    ways = _candidates.held_with(TRICERATOPS, (TM_1A_230_12,), catalog.of(Yoke))
    assert bundles(ways) == [
        Bundle(1),
        Bundle(2, mm(400)),
        Bundle(2, mm(450)),
        Bundle(2, inch(18)),
        Bundle(3, mm(500)),
    ]
    assert {yoke.strings for way in ways[1:] for c in way for _, _, yoke in c if yoke} == {1}


def test_a_bundle_is_tried_where_a_yoke_holds_it_at_each_kind_of_support() -> None:
    ways = _candidates.held_with(
        DEINONYCHUS, (SUSPENSION_400_4060,), catalog.of(Yoke)
    )  # a V, two strings
    assert bundles(ways) == [Bundle(1), Bundle(2, mm(450)), Bundle(2, inch(18))]
    assert all(string == SUSPENSION_400_4060 for way in ways for _, string, _ in way[0])
    v, left, _ = ways[1][0]
    assert (v[2] is not None and v[2].strings, left[2] is not None and left[2].strings) == (2, 1)


@pytest.mark.parametrize("length", [None, km(80)], ids=["inferred", "given"])
def test_optimized_search_matches_a_stable_exhaustive_ranking(length: Length | None) -> None:
    twin = FRAME._replace(structure=replace(TRICERATOPS, name="Twin"))
    index = _matches._Index(_candidates.Catalog.from_tables(kv(230), [FRAME, BUNDLED, twin]))
    R, X, B, G = given(FRAME.line(0), km(80))
    target = _matches._Target.from_pi(complex(R.si, X.si), complex(G.si, B.si), length, km(70))
    meters, errors = target.score(index.key, index.gamma)
    exhaustive = sorted(
        (
            Match(line=line, circuit=circuit, length=m(float(meters[i])), error=float(e))
            for i, e in enumerate(errors)
            if np.isfinite(e)
            for line, circuit in (index.fitted(i),)
        ),
        key=lambda match: match.error,
    )
    cutoff = exhaustive[len(exhaustive) // 2].error
    for within in (None, cutoff, 1.0):
        expected = tuple(row for row in exhaustive if within is None or row.error <= within)
        for limit in (None, 1, 5, len(exhaustive) + 1):
            fits = _matches._fitted((index,), target, within=within, limit=limit)
            assert fits == expected[:limit]


def test_key_lookup_keeps_complex_neighbors_in_search_order() -> None:
    target = _matches._Target.from_pi(1 + 1j, 1j, None, None)
    key, radius = target.key, target.radius(0.05)
    keys = np.array([key + 0.9j * radius, key + (0.8 + 0.8j) * radius, key, key])
    index = _matches._Index(_candidates.Catalog(kv(230), (), keys, np.ones_like(keys)))
    np.testing.assert_array_equal(index.candidates(target, 0.05, None), [0, 2, 3])


@pytest.mark.parametrize("all_invalid", [False, True])
def test_invalid_rows_preserve_the_physical_identity_and_order_of_tied_matches(
    all_invalid: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    voltage = kv(138)
    live = _candidates.build(voltage, chosen=(BURIOLESTES, ORODROMEUS), strung=GIVEN)
    key, gamma = live.key[0], live.gamma[0]
    tables = [
        table._replace(
            key=np.resize([0, np.inf, np.nan, key, key, key], len(table.way)),
            gamma=np.resize([gamma, gamma, gamma, 0, np.nan, np.inf], len(table.way)),
        )
        for table in live.tables
    ]
    expected = []
    if not all_invalid:
        for table, row in ((tables[0], 0), (tables[-1], len(tables[-1].way) - 1)):
            table.key[row], table.gamma[row] = key, gamma
            expected.append(table.fitted(row))
    catalog = _candidates.Catalog.from_tables(voltage, tables)
    monkeypatch.setattr(_candidates, "build", lambda v: catalog)
    storage.write(tmp_path, voltage)
    stored = storage.read(voltage, tmp_path)
    assert stored is not None

    series, shunt = _matches._pi(np.array([key]), np.array([gamma]), np.array([80_000.0]))
    target = _matches._Target.from_pi(series[0], shunt[0], km(80), None)
    for source in (catalog, stored):
        index = _matches._Index(source)
        assert len(index.key) == len(expected)
        for limit in (None, 1):
            fits = _matches._fitted((index,), target, within=1e-8, limit=limit)
            assert [(fit.line, fit.circuit) for fit in fits] == expected[:limit]


@pytest.mark.parametrize(("distance", "best"), [(km(5), 0), (km(70), 1024)])
def test_limited_search_checks_the_length_of_nearest_keys(distance: Length, best: int) -> None:
    key, gamma = FRAME.key[:1], FRAME.gamma[:1]
    series, shunt = _matches._pi(key, gamma, np.array([80_000.0]))
    target = _matches._Target.from_pi(series[0], shunt[0], None, distance)
    # The first rows have the exact key and fit at 8 km. The last fits near 80 km.
    keys = np.append(np.repeat(key, 1024), key * 1.01)
    gammas = np.append(np.repeat(10 * gamma, 1024), gamma)
    index = _matches._Index(_candidates.Catalog(kv(230), (), keys, gammas))
    rows = np.arange(len(index.key))[index.candidates(target, None, 1)]
    _, errors = target.score(index.key[rows], index.gamma[rows])
    assert rows[np.nanargmin(errors)] == best


def test_projected_length_fits_the_shifted_reactance_and_susceptance() -> None:
    line = FRAME.line(0)
    R, X, B, G = given(line, km(80))
    fits = match_frame(R, 1.035 * X, 0.965 * B, G, within=0.05)
    fit = next(fit for fit in fits if fit.line == line)
    assert fit.length.to(km) == pytest.approx(79.916, abs=0.001)
    assert fit.error == pytest.approx(0.035184, abs=1e-5)


@pytest.mark.parametrize("length", [km(1), km(30), km(300)])
def test_squared_characteristic_admittance_is_independent_of_length(length: Length) -> None:
    series, shunt = _matches._pi(FRAME.key, FRAME.gamma, np.full(len(FRAME.way), length.si))
    np.testing.assert_allclose(shunt / series + shunt**2 / 4, FRAME.key, rtol=1e-13, atol=0)


def restrict_structures(patch: pytest.MonkeyPatch, selected: tuple[Structure[Any], ...]) -> None:
    original = catalog.of
    patch.setattr(catalog, "of", lambda cls: selected if cls is Structure else original(cls))


def test_packaged_index_restores_a_live_catalog_in_order_without_rebuilding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    voltage = kv(120)
    unlocated = replace(THESCELOSAURUS, reference_pole=None)
    restrict_structures(monkeypatch, (unlocated, BURIOLESTES, ORODROMEUS))
    monkeypatch.setattr(_candidates, "_phase_conductors", lambda: GIVEN)
    live = _candidates.build(voltage)
    assert live.voltage == kv(120)
    assert live.tables[0].voltage_class == kv(138)
    fresh = _matches._Index(live)
    assert fresh.catalog_rows is None
    assert fresh.key is live.key
    assert fresh.gamma is live.gamma
    storage.write(tmp_path, voltage)
    with np.load(tmp_path / "120000.npz", allow_pickle=False) as archive:
        assert set(archive.files) == {
            "metadata",
            "way",
            "circuit",
            "conductor",
            "height",
            "key",
            "gamma",
        }
    stored = storage.read(voltage, tmp_path)
    assert stored is not None
    np.testing.assert_array_equal(stored.key, fresh.key)
    np.testing.assert_array_equal(stored.gamma, fresh.gamma)
    restored = _matches._Index(stored)
    assert restored.catalog_rows is None
    assert all(restored.fitted(i) == fresh.fitted(i) for i in range(len(fresh.key)))

    with monkeypatch.context() as stale:
        stale.setattr(storage, "fingerprint", lambda: "changed")
        assert storage.read(voltage, tmp_path) is None

    read = storage.read
    monkeypatch.setattr(storage, "read", lambda v: read(v, tmp_path))
    monkeypatch.setattr(_candidates, "build", lambda *args: pytest.fail("rebuilt packaged index"))
    _matches._index.cache_clear()
    try:
        line, circuit = fresh.fitted(0)
        (best,) = matching.matches(*given(line, km(80)), voltage=voltage, limit=1)
        assert (best.line, best.circuit) == (line, circuit)
        for result in (line, best.line):
            assert all(c.voltage == kv(120) and c.voltage_class == kv(138) for c in result.circuits)
            assert voltage_violations(result) == ()
    finally:
        _matches._index.cache_clear()


def test_a_table_other_code_wrote_requests_a_rebuild(tmp_path: Path) -> None:
    meta = dict(source="other code", volts=69000)
    np.savez(tmp_path / "69000.npz", metadata=json.dumps(meta), z=[1j], y=[1j])
    assert storage.read(kv(69), tmp_path) is None


def test_a_python_without_lzma_builds_its_own_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    restrict_structures(monkeypatch, (BURIOLESTES,))
    monkeypatch.setattr(_candidates, "_phase_conductors", lambda: GIVEN)
    storage.write(tmp_path, kv(138))
    assert storage.read(kv(138), tmp_path) is not None
    monkeypatch.setitem(sys.modules, "lzma", None)  # as in a Python built without it
    monkeypatch.setattr(zipfile, "lzma", None)
    assert storage.read(kv(138), tmp_path) is None
