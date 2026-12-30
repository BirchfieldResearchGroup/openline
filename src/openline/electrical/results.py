"""Line parameters in phase or sequence coordinates, always per unit length, and catalog lines
fitted to a line's equivalent circuit."""

from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray

from openline.electrical.matrices import (
    Phases,
    admittance_matrix,
    admittance_value,
    impedance_matrix,
    impedance_value,
)
from openline.records import Record
from openline.units import (
    Admittance,
    Impedance,
    ohm_per_m,
    s_per_m,
)

__all__ = ["Parameters", "Sequence"]

type Matrix = NDArray[np.complex128]

_A = np.exp(2j * np.pi / 3)
# Columns are the phase values of a zero-, a positive- and a negative-sequence set.
_COMPONENTS = np.array([[1, 1, 1], [1, _A**2, _A], [1, _A, _A**2]])


class Sequence(Record):
    """Zero-, positive- or negative-sequence impedance and admittance of one circuit."""

    impedance: Impedance
    """Diagonal series impedance per unit length."""
    admittance: Admittance
    """Diagonal shunt admittance per unit length."""


class Parameters(Record):
    """Phase impedance and admittance matrices per unit length, from
    :func:`~openline.electrical.parameters`.

    ``zero``, ``positive`` and ``negative`` give one circuit's sequence values, and
    ``sequence()`` the full matrices in sequence coordinates. Temperature and span are those
    of the calculation that gave them.
    """

    impedance: Phases[Impedance]
    """Series impedance per unit length."""
    admittance: Phases[Admittance]
    """Shunt admittance per unit length."""

    def sequence(self) -> "Parameters":
        """Every ABC circuit block in sequence coordinates (Fortescue), labeled 0, 1 and 2, with
        all coupling kept and no transposition assumed. The result cannot be transformed again.
        """
        self._phase_circuits()
        blocks = np.kron(np.eye(len(self.impedance) // 3), _COMPONENTS)

        def convert(matrix: Matrix) -> Matrix:
            found: Matrix = np.linalg.solve(blocks, matrix @ blocks)
            return found

        labels = tuple(
            f"{label.rsplit('.', 1)[0]}.{i % 3}" for i, label in enumerate(self.impedance.labels)
        )
        return self._converted(convert, labels)

    def transposed(self) -> "Parameters":
        """One ABC circuit ideally transposed: its phases averaged over their three rotations.
        Several circuits need a transposition scheme, which is not inferred.
        """
        self._phase_circuits()
        if len(self.impedance) != 3:
            raise ValueError("ideal transposition requires one three-phase circuit")

        def average(matrix: Matrix) -> Matrix:
            # Average the three cyclic phase placements; preserve both off-diagonal directions.
            turned = [np.roll(matrix, (-n, -n), axis=(0, 1)) for n in range(3)]
            found: Matrix = np.sum(turned, axis=0) / 3
            return found

        return self._converted(average, self.impedance.labels)

    def circuit(self, name: str) -> "Parameters":
        """One circuit's own matrices."""
        return Parameters(
            impedance=self.impedance.block(rows=name, columns=name),
            admittance=self.admittance.block(rows=name, columns=name),
        )

    @property
    def zero(self) -> Sequence:
        """Zero-sequence impedance and admittance of a single circuit."""
        return self._sequence(0)

    @property
    def positive(self) -> Sequence:
        r"""Positive-sequence impedance and admittance of a single circuit,

        .. math::  z_1 = \tfrac13 \sum_{i,k} e^{j2\pi(i-k)/3}\,(\mathbf Z_\phi)_{ik}

        and likewise admittance: the diagonal terms of ``sequence()``. Transposition leaves them
        unchanged; coupling between sequences stays in the full matrices."""
        return self._sequence(1)

    @property
    def negative(self) -> Sequence:
        """Negative-sequence impedance and admittance of a single circuit."""
        return self._sequence(2)

    def _sequence(self, index: int) -> Sequence:
        self._phase_circuits()
        if len(self.impedance) != 3:
            raise ValueError("sequence values are of one circuit: select it with circuit(name)")
        z = complex(sequence_diagonal(self.impedance.to(ohm_per_m), index))
        y = complex(sequence_diagonal(self.admittance.to(s_per_m), index))
        impedance = impedance_value(z)
        admittance = admittance_value(y)
        return Sequence(impedance=impedance, admittance=admittance)

    def _phase_circuits(self) -> None:
        labels = self.impedance.labels
        ends = [label.rsplit(".", 1)[-1] for label in labels]
        if ends and ends == list("012") * (len(ends) // 3):
            raise ValueError("parameters are already in sequence coordinates")
        if not labels or len(labels) % 3:
            raise ValueError("sequence calculations require named three-phase circuits")
        for i in range(0, len(labels), 3):
            name = labels[i].rsplit(".", 1)[0]
            if labels[i : i + 3] != tuple(f"{name}.{phase}" for phase in "ABC"):
                raise ValueError(
                    "sequence calculations require phase order A, B, C in each circuit"
                )

    def _converted(
        self, convert: Callable[[Matrix], Matrix], labels: tuple[str, ...]
    ) -> "Parameters":
        z = convert(self.impedance.to(ohm_per_m))
        y = convert(self.admittance.to(s_per_m))
        return Parameters.from_si(z, y, labels)

    @classmethod
    def from_si(cls, z: Matrix, y: Matrix, labels: tuple[str, ...]) -> "Parameters":
        """Wrap SI matrices at the unit-aware API boundary."""
        return cls(impedance=impedance_matrix(z, labels), admittance=admittance_matrix(y, labels))


def sequence_diagonal(matrix: Matrix, index: int) -> Matrix:
    """The zero-, positive- or negative-sequence term, ``index`` 0, 1 or 2, of each three-phase
    matrix in a stack (``Parameters.positive``)."""
    turns = np.arange(3)[:, None] - np.arange(3)
    found: Matrix = np.sum(_A ** (index * turns) / 3 * matrix, axis=(-2, -1))
    return found
