"""openline.electrical.results: a line's matrices in sequence coordinates, each three-phase circuit
by its symmetrical components with every coupling kept; one circuit transposed ideally; and a
circuit's zero-, positive- and negative-sequence values read from its phase matrices."""

import numpy as np
import pytest
from numpy.typing import NDArray

from openline.electrical.matrices import Phases
from openline.electrical.results import Parameters
from openline.units import (
    Admittance,
    ConductancePerLength,
    Impedance,
    ReactancePerLength,
    ResistancePerLength,
    SusceptancePerLength,
    ohm_per_m,
    s_per_m,
)

type Matrix = NDArray[np.complex128]

A = np.exp(2j * np.pi / 3)
COMPONENTS = np.array([[1, 1, 1], [1, A**2, A], [1, A, A**2]])  # phases of zero, positive, negative
# A flat line's, in Ω/m: its middle phase nearer each outer one than they are to each other.
LINE: Matrix = 1e-5 * np.array(
    [[5 + 50j, 1 + 20j, 1 + 15j], [1 + 20j, 5 + 50j, 1 + 20j], [1 + 15j, 1 + 20j, 5 + 50j]],
    dtype=np.complex128,
)


def shunt(matrix: Matrix) -> Matrix:
    """A different matrix to stand for the admittance, in S/m: half the transpose, times j."""
    return np.asarray(0.5j * matrix.T, dtype=np.complex128)


def parameters(matrix: Matrix, labels: tuple[str, ...]) -> Parameters:
    """A line with ``matrix`` as its impedance, in Ω/m, and ``shunt(matrix)`` as its admittance."""
    return Parameters(
        impedance=Phases(
            tuple(
                tuple(
                    Impedance(ResistancePerLength(v.real), ReactancePerLength(v.imag)) for v in row
                )
                for row in matrix
            ),
            labels,
        ),
        admittance=Phases(
            tuple(
                tuple(
                    Admittance(ConductancePerLength(v.real), SusceptancePerLength(v.imag))
                    for v in row
                )
                for row in shunt(matrix)
            ),
            labels,
        ),
    )


def abc(*circuits: str) -> tuple[str, ...]:
    """Each circuit's phases, A, B and C."""
    return tuple(f"{circuit}.{phase}" for circuit in circuits for phase in "ABC")


SIX: Matrix = np.asarray(  # two circuits, every entry its own
    np.arange(36).reshape(6, 6) / 100 + 1j * np.arange(36, 72).reshape(6, 6) / 100,
    dtype=np.complex128,
)
DOUBLE = parameters(SIX, abc("west", "east"))


def coupling(given: Parameters) -> float:
    """The largest impedance between different sequences, over the largest of the line's."""
    matrix = np.asarray(given.sequence().impedance.to(ohm_per_m))
    return float(np.max(np.abs(matrix - np.diag(np.diag(matrix)))) / np.max(np.abs(LINE)))


def test_sequence_takes_each_circuit_to_its_symmetrical_components_keeping_every_coupling() -> None:
    blocks = np.kron(np.eye(2), COMPONENTS)
    series = np.linalg.solve(blocks, SIX @ blocks)
    across = np.linalg.solve(blocks, shunt(SIX) @ blocks)
    sequence = DOUBLE.sequence()
    np.testing.assert_allclose(sequence.impedance.to(ohm_per_m), series, atol=1e-14)
    np.testing.assert_allclose(sequence.admittance.to(s_per_m), across, atol=1e-14)


def test_sequence_labels_each_circuit_s_zero_positive_and_negative() -> None:
    labels = tuple(f"{circuit}.{n}" for circuit in ("west", "east") for n in "012")
    assert DOUBLE.sequence().impedance.labels == labels


def test_an_untransposed_circuit_s_sequences_couple() -> None:
    assert coupling(parameters(LINE, abc("main"))) > 0.01


def test_a_transposed_circuit_s_sequences_do_not_couple() -> None:
    assert coupling(parameters(LINE, abc("main")).transposed()) < 1e-14


def test_zero_positive_and_negative_are_the_sequence_matrix_s_diagonal() -> None:
    given = parameters(LINE, abc("main"))
    sequence = given.sequence()
    for n, each in zip("012", (given.zero, given.positive, given.negative), strict=True):
        series = sequence.impedance[f"main.{n}", f"main.{n}"].to(ohm_per_m)
        across = sequence.admittance[f"main.{n}", f"main.{n}"].to(s_per_m)
        assert each.impedance.to(ohm_per_m) == pytest.approx(series, rel=1e-12)
        assert each.admittance.to(s_per_m) == pytest.approx(across, rel=1e-12)


def test_transposing_a_circuit_leaves_its_sequence_values() -> None:
    given = parameters(LINE, abc("main"))
    for each in ("zero", "positive", "negative"):
        whole = getattr(given, each).impedance.to(ohm_per_m)
        transposed = getattr(given.transposed(), each).impedance.to(ohm_per_m)
        assert transposed == pytest.approx(whole, rel=1e-12)


def test_a_symmetric_circuit_s_positive_and_negative_sequences_are_alike() -> None:
    given = parameters(LINE, abc("main"))
    positive, negative = (each.impedance.to(ohm_per_m) for each in (given.positive, given.negative))
    assert positive == pytest.approx(negative, rel=1e-12)


def test_sequence_values_are_read_from_phase_coordinates() -> None:
    with pytest.raises(ValueError, match="already in sequence coordinates"):
        _ = parameters(LINE, abc("main")).sequence().positive


def test_sequence_values_are_of_one_circuit() -> None:
    with pytest.raises(ValueError, match=r"one circuit: select it with circuit\(name\)"):
        _ = DOUBLE.positive


def test_a_circuit_s_own_matrices_are_its_block_of_the_line_s() -> None:
    east = DOUBLE.circuit("east")
    np.testing.assert_allclose(east.impedance.to(ohm_per_m), SIX[3:, 3:])
    np.testing.assert_allclose(east.admittance.to(s_per_m), shunt(SIX)[3:, 3:])
    assert east.impedance.labels == abc("east")
    assert east.positive == parameters(SIX[3:, 3:], abc("east")).positive


def test_only_one_circuit_transposes_ideally() -> None:
    with pytest.raises(ValueError, match="one three-phase circuit"):
        DOUBLE.transposed()


def test_sequence_coordinates_do_not_convert_again() -> None:
    with pytest.raises(ValueError, match="already in sequence coordinates"):
        DOUBLE.sequence().sequence()


def test_sequence_takes_phases_in_order_a_b_c() -> None:
    with pytest.raises(ValueError, match="phase order A, B, C"):
        parameters(LINE, ("main.B", "main.A", "main.C")).sequence()
