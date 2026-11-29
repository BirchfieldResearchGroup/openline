"""openline.limits and the limits openline.limits lists: a tension limit as a fraction of
rated strength, the NESC's final unloaded limit, and its ground clearance by voltage; and the
limits a line's own parts set, which ``voltage_violations`` reports."""

from dataclasses import replace

import pytest

from openline import limits
from openline.catalog.conductors.astm.b232 import DRAKE
from openline.catalog.hardware.disc_string import TM_1A_69, TM_1A_230_12
from openline.catalog.structures.frame import TRICERATOPS
from openline.environment import Earth
from openline.hardware import InsulatorString
from openline.limits.rules import TensionLimit
from openline.lines import Circuit, Line, Strung
from openline.units import Voltage, celsius, kn, kv, m, mm, ohm_m


@pytest.mark.parametrize("fraction", [0, -0.25, 1.5])
def test_a_tension_limit_is_a_fraction_of_rated_strength(fraction: float) -> None:
    with pytest.raises(ValueError, match="fraction of rated strength"):
        TensionLimit(fraction, celsius(15.5))


def test_the_nesc_limits_final_unloaded_tension_to_a_quarter_at_60_f() -> None:
    # USBR Transmission Line Design Manual, p. 27
    limit = limits.nesc.FINAL_UNLOADED
    assert (limit.fraction, limit.temperature) == (0.25, celsius(15.5))


def test_the_nesc_clearance_of_a_115_kv_line_is_the_manual_s_example() -> None:
    # USBR Transmission Line Design Manual, pp. 34-35: 6706 mm and 201 mm for 69.7 kV to ground
    assert limits.nesc.GROUND.at(kv(115)).to(mm) == pytest.approx(6706 + 201, abs=0.5)


def test_the_nesc_clearance_is_its_basic_one_up_to_50_kv_to_ground() -> None:
    assert limits.nesc.GROUND.at(kv(69)) == limits.nesc.GROUND.at(kv(34.5)) == mm(6706)


def test_the_nesc_clearance_is_taken_at_49_c() -> None:  # Rule 232.B.2.c(3)
    assert limits.nesc.GROUND.temperature == celsius(49)


def line(voltage: Voltage | None, *, string: InsulatorString = TM_1A_230_12) -> Line:
    """Drake on Triceratops, rated up to 230 kV, its circuit at ``voltage`` on ``string``."""
    circuit = Circuit.uniform(
        DRAKE,
        at=TRICERATOPS.phases,
        strung=Strung(kn(28), celsius(15)),
        insulator=string,
        voltage=voltage,
    )
    return Line(
        structure=TRICERATOPS,
        height=m(22),
        span=m(300),
        circuits=(circuit,),
        shields=(),
        earth=Earth(ohm_m(100), 10),
    )


def test_a_line_within_its_parts_voltages_violates_nothing() -> None:
    assert limits.voltage_violations(line(kv(230))) == ()


def test_a_line_without_a_voltage_is_not_checked() -> None:
    assert limits.voltage_violations(line(None, string=TM_1A_69)) == ()


def test_a_circuit_above_its_structure_s_and_strings_voltage_violates_both() -> None:
    assert limits.voltage_violations(line(kv(345))) == (
        "Triceratops is rated for 115, 138, 161, 230 kV, not circuit main's 345 kV",
        "TM-1A, 12 discs, 230 kV is made for 230 kV, below circuit main's 345 kV",
    )


def test_a_string_made_for_less_than_its_circuit_violates_it() -> None:
    low = line(kv(230), string=TM_1A_69)
    assert limits.voltage_violations(low) == (
        "TM-1A, 4 discs, 69 kV is made for 69 kV, below circuit main's 230 kV",
    )


def test_operating_voltage_above_selected_class_is_reported() -> None:
    high = line(kv(161))
    circuit = replace(high.circuits[0], voltage_class=kv(138))
    assert limits.voltage_violations(replace(high, circuits=(circuit,))) == (
        "Circuit main's 161 kV exceeds its 138 kV equipment class",
    )


@pytest.mark.parametrize("voltage", [None, kv(69)], ids=["class-only", "operating"])
def test_string_rating_uses_operating_voltage_when_given(voltage: Voltage | None) -> None:
    assembled = line(voltage, string=TM_1A_69)
    circuit = replace(assembled.circuits[0], voltage_class=kv(138))
    violations = limits.voltage_violations(replace(assembled, circuits=(circuit,)))
    if voltage is None:
        assert violations == (
            "TM-1A, 4 discs, 69 kV is made for 69 kV, below circuit main's 138 kV",
        )
    else:
        assert violations == ()
