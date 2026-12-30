"""openline.lines: a line's records, which refuse a line its structure cannot hold or
hardware that does not suit a support; where a phase's conductors are held; how a line labels
its circuits and phases; and the named matrices its calculations give. What those matrices hold
is test_electrical's."""

from dataclasses import FrozenInstanceError, replace

import numpy as np
import pytest

from openline.catalog.conductors.astm.b232 import DRAKE, TURKEY
from openline.catalog.hardware.disc_string import STRAIN_400_22, SUSPENSION_765_34, TM_1A_230_12
from openline.catalog.hardware.yoke import (
    TRIPLE_500_STRAIN,
    TWIN_450,
    TWIN_450_V,
    Y2TT050S1800,
    Y2VS050S1845,
)
from openline.catalog.structures.frame import TRICERATOPS
from openline.catalog.structures.tower import BRACHIOSAURUS as T1
from openline.catalog.structures.tower import DEINONYCHUS, SALTASAURUS
from openline.catalog.structures.tower import TYRANNOSAURUS as LCRA
from openline.electrical.matrices import Phases
from openline.environment import Earth
from openline.hardware import DiscString
from openline.lines import Circuit, Line, Phase, Shield, Strung
from openline.structures.geometry import Point, TransversePoint
from openline.structures.supports import Hold, Support, Wire
from openline.units import Impedance, ReactancePerLength, celsius, kn, m, mm, ohm_m, ohm_per_km

STRUNG = Strung(kn(28), celsius(15))
EARTH = Earth(ohm_m(100), 10)
FRAME = TRICERATOPS  # RUS's Triceratops H-frame, its phases on 12-disc TM-1A strings


def hung(name: str | None = None) -> Circuit:
    """Drake at the three phases of ``FRAME``."""
    return Circuit.uniform(DRAKE, at=FRAME.phases, strung=STRUNG, insulator=TM_1A_230_12, name=name)


def frame(*circuits: Circuit, shields: tuple[Shield, ...] = ()) -> Line:
    """A line on ``FRAME``, its pole tops 22 m up, of ``circuits``, one hung by default."""
    return Line(
        structure=FRAME,
        height=m(22),
        span=m(300),
        circuits=circuits or (hung(),),
        shields=shields,
        earth=EARTH,
    )


def ohms(*rows: tuple[float, ...]) -> tuple[tuple[Impedance, ...], ...]:
    """Impedances whose resistance and reactance are each ``row``'s value, in ohms per km."""
    return tuple(
        tuple(Impedance(ohm_per_km(v), ReactancePerLength.of(ohm_per_km(v))) for v in row)
        for row in rows
    )


TWO = Phases(ohms((1, 2), (3, 4)), ("west.A", "east.A"))  # two circuits of a phase each


def test_a_circuit_of_three_phases_labels_them_a_b_c() -> None:
    assert Circuit(phases=hung().phases).labels == ("A", "B", "C")


def test_a_circuit_of_other_than_three_phases_numbers_them() -> None:
    assert Circuit(phases=hung().phases[:2]).labels == ("1", "2")


def test_eirgrid_twins_hang_from_its_v_and_its_single_strings() -> None:
    tower = DEINONYCHUS
    v, left, right = tower.phases
    phases = (
        Phase(conductor=DRAKE, supports=(v,), strung=STRUNG, yoke=TWIN_450_V),
        *(
            Phase(
                conductor=DRAKE,
                supports=(at,),
                strung=STRUNG,
                insulator=TM_1A_230_12,
                yoke=TWIN_450,
            )
            for at in (left, right)
        ),
    )
    line = Line(
        structure=tower,
        height=m(0),
        span=m(300),
        circuits=(Circuit(phases=phases),),
        shields=Shield.each(TURKEY, at=tower.shields, strung=STRUNG),
        earth=EARTH,
    )
    assert [phase.bundle.count for phase in line.circuits[0].phases] == [2, 2, 2]
    assert len(line.shields) == 2


def test_each_phase_takes_one_distinct_label() -> None:
    with pytest.raises(ValueError, match="distinct label"):
        Circuit(phases=hung().phases, labels=("A", "A", "B"))


def test_a_phase_label_takes_no_dot() -> None:
    with pytest.raises(ValueError, match="no dots"):
        Circuit(phases=hung().phases, labels=("A", "B.1", "C"))


def test_a_circuit_name_takes_no_dot() -> None:
    with pytest.raises(ValueError, match="no dots"):
        hung("west.1")


def test_uniform_puts_its_conductor_at_each_support_in_order() -> None:
    circuit = hung()
    assert [phase.supports for phase in circuit.phases] == [(a,) for a in FRAME.phases]
    assert circuit.labels == ("A", "B", "C")


def test_uniform_labels_its_phases_as_given() -> None:
    circuit = Circuit(phases=hung().phases, labels=("R", "S", "T"))
    assert circuit.labels == ("R", "S", "T")


def test_uniform_takes_a_tuple_of_supports_as_one_phase() -> None:
    first, second, *_ = T1.phases
    circuit = Circuit.uniform(DRAKE, at=[(first, second)], strung=STRUNG)
    assert [phase.supports for phase in circuit.phases] == [(first, second)]


def test_shield_each_strings_a_shield_wire_at_each_support() -> None:
    shields = Shield.each(TURKEY, at=FRAME.shields, strung=STRUNG)
    assert tuple(shield.support for shield in shields) == FRAME.shields


def test_a_line_of_one_circuit_labels_it_main() -> None:
    assert frame().labels == ("main.A", "main.B", "main.C")


def test_a_named_circuit_labels_its_phases_with_its_name() -> None:
    assert frame(hung("west")).labels == ("west.A", "west.B", "west.C")


def test_unnamed_circuits_are_numbered() -> None:
    line = frame(Circuit(phases=hung().phases[:1]), Circuit(phases=hung().phases[1:]))
    assert line.circuit_names == ("1", "2")
    assert line.labels == ("1.1", "2.1", "2.2")


def test_each_support_can_be_occupied_once() -> None:
    circuit = hung()
    a, b, c = circuit.phases
    with pytest.raises(ValueError, match="two wire assemblies"):
        frame(replace(circuit, phases=(a, replace(b, supports=a.supports), c)))
    with pytest.raises(ValueError, match="two wire assemblies"):
        frame(hung("east"), hung("west"))
    shield = Shield(conductor=TURKEY, support=FRAME.shields[0], strung=STRUNG)
    with pytest.raises(ValueError, match="two wire assemblies"):
        frame(shields=(shield, shield))


def test_a_line_s_circuit_names_are_distinct() -> None:
    with pytest.raises(ValueError, match="distinct"):
        frame(hung("2"), hung())  # the second, unnamed, is also 2


def test_a_line_holds_phases_only_where_its_structure_holds_them() -> None:
    elsewhere = Support(Wire.PHASE, Point(m(1), m(0), m(-1)), Hold.STRAIN)
    stray = Phase(conductor=DRAKE, supports=(elsewhere,), strung=STRUNG)
    with pytest.raises(ValueError, match="holds no phase there"):
        frame(Circuit(phases=(stray,)))


def test_a_line_holds_shield_wires_only_where_its_structure_holds_them() -> None:
    misplaced = Shield(conductor=TURKEY, support=FRAME.phases[0], strung=STRUNG)
    with pytest.raises(ValueError, match="holds no shield wire there"):
        frame(shields=(misplaced,))


def test_a_line_stands_at_a_height_its_structure_is_built_at() -> None:  # 26 to 50 m
    circuit = Circuit.uniform(DRAKE, at=T1.phases[:3], strung=STRUNG)
    with pytest.raises(ValueError, match="not built at 3 m"):
        Line(structure=T1, height=m(3), span=m(300), circuits=(circuit,), shields=(), earth=EARTH)


def test_a_phase_hung_from_a_suspension_support_needs_its_string() -> None:
    with pytest.raises(ValueError, match="needs its string"):
        Phase(conductor=DRAKE, supports=FRAME.phases[:1], strung=STRUNG)


def test_a_phase_s_hardware_suits_its_supports() -> None:
    with pytest.raises(ValueError, match="does not fit a suspension support"):
        Phase(conductor=DRAKE, supports=FRAME.phases[:1], strung=STRUNG, insulator=STRAIN_400_22)
    with pytest.raises(ValueError, match="does not fit a suspension support"):
        Phase(
            conductor=DRAKE,
            supports=FRAME.phases[:1],
            strung=STRUNG,
            insulator=TM_1A_230_12,
            yoke=Y2VS050S1845,
        )


def test_a_phase_is_held_at_phase_supports() -> None:
    with pytest.raises(ValueError, match="not a shield's"):
        Phase(conductor=TURKEY, supports=FRAME.shields[:1], strung=STRUNG)


def test_a_string_s_discs_fit_the_legs_of_a_v() -> None:
    long = DiscString(hold=Hold.SUSPENSION, discs=60, diameter=mm(254), length=m(10))
    with pytest.raises(ValueError, match="does not fit a v-string support"):
        Phase(conductor=DRAKE, supports=LCRA.phases[:1], strung=STRUNG, insulator=long)
    assert Phase(
        conductor=DRAKE, supports=LCRA.phases[:1], strung=STRUNG, insulator=SUSPENSION_765_34
    )


def test_one_conductor_hangs_its_string_s_design_length_below_its_mount() -> None:
    phase = hung().phases[0]
    (at,) = phase.held
    (support,) = phase.supports
    assert at.height == support.point.height - TM_1A_230_12.span
    assert at.across == support.point.across
    assert phase.bundle.count == 1


def test_a_yoke_hangs_its_bundle_s_top_row_its_drop_below() -> None:
    support = FRAME.phases[0]
    phase = Phase(
        conductor=DRAKE,
        supports=(support,),
        strung=STRUNG,
        insulator=TM_1A_230_12,
        yoke=Y2TT050S1800,
    )
    assert Y2TT050S1800.drop is not None
    end = support.point.height - TM_1A_230_12.span - Y2TT050S1800.drop
    assert [at.height.si for at in phase.held] == pytest.approx([end.si, end.si])
    across = sorted((at.across - support.point.across).si for at in phase.held)
    assert across == pytest.approx([-0.2286, 0.2286])


def test_a_v_holds_one_conductor_where_its_strings_meet() -> None:
    support = LCRA.phases[1]
    (at,) = Phase(conductor=DRAKE, supports=(support,), strung=STRUNG).held
    assert at == TransversePoint(support.point.across, support.point.height)


def test_a_strain_support_holds_its_bundle_about_the_string_s_end() -> None:
    support = SALTASAURUS.phases[0]
    phase = Phase(
        conductor=DRAKE,
        supports=(support,),
        strung=STRUNG,
        insulator=STRAIN_400_22,
        yoke=TRIPLE_500_STRAIN,
    )
    middle = sum((at.height for at in phase.held[1:]), phase.held[0].height) / 3
    assert middle.si == pytest.approx(support.point.height.si)


def test_a_phase_held_at_two_supports_is_held_midway() -> None:
    a = Support(Wire.PHASE, Point(m(-1), m(0), m(10)), Hold.STRAIN)
    b = Support(Wire.PHASE, Point(m(1), m(0), m(12)), Hold.STRAIN)
    (at,) = Phase(conductor=DRAKE, supports=(a, b), strung=STRUNG).held
    assert (at.across, at.height) == (m(0), m(11))


def test_a_line_changes_only_by_replacement() -> None:
    line = frame()
    with pytest.raises(FrozenInstanceError):
        line.height = m(23)  # type: ignore[misc]
    assert replace(line, height=m(23)).height == m(23)


def test_a_matrix_reads_by_label_as_by_place() -> None:
    assert TWO["west.A", "east.A"] == TWO[0][1]


def test_a_matrix_block_is_one_circuit_against_another() -> None:
    block = TWO.block(rows="east", columns="west")
    assert (block.rows, block.labels, block.columns) == (ohms((3,)), ("east.A",), ("west.A",))


def test_a_matrix_has_no_block_for_a_circuit_it_lacks() -> None:
    with pytest.raises(KeyError, match="main"):
        TWO.block(rows="main", columns="west")


def test_a_matrix_reads_in_a_unit_as_a_complex_array() -> None:
    found = TWO.to(ohm_per_km)
    assert isinstance(found, np.ndarray)
    assert found.tolist() == [[1 + 1j, 2 + 2j], [3 + 3j, 4 + 4j]]


def test_a_dimensionless_matrix_reads_only_as_its_rows() -> None:
    with pytest.raises(TypeError, match="rows"):
        Phases(((1 + 0j,),)).to(ohm_per_km)  # type: ignore[misc]


def test_a_matrix_s_labels_are_its_rows() -> None:
    with pytest.raises(ValueError, match="row labels"):
        Phases(ohms((1, 2), (3, 4)), ("main.A",))


def test_a_matrix_prints_each_value_against_its_labels() -> None:
    header, *rows = [line.split("  ") for line in str(TWO).splitlines()]
    cells = [[cell.strip() for cell in row if cell.strip()] for row in [header, *rows]]
    assert cells == [
        ["west.A", "east.A"],
        ["west.A", str(TWO[0][0]), str(TWO[0][1])],
        ["east.A", str(TWO[1][0]), str(TWO[1][1])],
    ]
