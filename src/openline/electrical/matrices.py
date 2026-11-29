"""Labeled electrical matrices and unit conversion."""

from collections.abc import Iterator
from typing import Any, overload

import numpy as np
from numpy.typing import NDArray

from openline.records import Record
from openline.units import (
    Admittance,
    CharacteristicAdmittance,
    ConductancePerLength,
    Conversion,
    Impedance,
    MeterPerFarad,
    OhmPerMeter,
    PotentialCoefficient,
    Quantity,
    ReactancePerLength,
    ResistancePerLength,
    Siemens,
    SiemensPerMeter,
    SusceptancePerLength,
)

__all__ = ["Phases"]


class Phases[Q: (Impedance, Admittance, PotentialCoefficient, CharacteristicAdmittance, complex)](
    Record, kw_only=False
):
    """A named electrical matrix, ordered by circuit and phase.

    Integer row access and named access are available. Dimensionless matrices expose
    their numeric entries through ``rows``; quantities convert to a complex array with
    ``to(unit)``.
    """

    rows: tuple[tuple[Q, ...], ...]
    """Its rows."""
    labels: tuple[str, ...] = ()
    """Row labels; empty for an unnamed matrix."""
    columns: tuple[str, ...] = ()
    """Column labels; default to row labels for a square matrix."""

    def __post_init__(self) -> None:
        if self.labels and not self.columns:
            object.__setattr__(self, "columns", self.labels)
        if self.labels and len(self.labels) != len(self.rows):
            raise ValueError("matrix row labels must match its rows")
        if self.columns and any(len(row) != len(self.columns) for row in self.rows):
            raise ValueError("matrix column labels must match its columns")

    @overload
    def __getitem__(self, phase: int) -> tuple[Q, ...]: ...
    @overload
    def __getitem__(self, phase: tuple[str, str]) -> Q: ...
    def __getitem__(self, phase: int | tuple[str, str]) -> tuple[Q, ...] | Q:
        if isinstance(phase, tuple):
            row, column = phase
            return self.rows[self.labels.index(row)][self.columns.index(column)]
        return self.rows[phase]

    @overload
    def to(
        self: "Phases[Impedance]", unit: Conversion[Quantity[OhmPerMeter]]
    ) -> NDArray[np.complex128]: ...
    @overload
    def to(
        self: "Phases[Admittance]", unit: Conversion[Quantity[SiemensPerMeter]]
    ) -> NDArray[np.complex128]: ...
    @overload
    def to(
        self: "Phases[PotentialCoefficient]", unit: Conversion[Quantity[MeterPerFarad]]
    ) -> NDArray[np.complex128]: ...
    @overload
    def to(
        self: "Phases[CharacteristicAdmittance]", unit: Conversion[Quantity[Siemens]]
    ) -> NDArray[np.complex128]: ...
    def to(self, unit: Conversion[Quantity[Any]]) -> NDArray[np.complex128]:
        """The matrix as a complex array in a unit."""

        def convert(value: Q) -> complex:
            if isinstance(value, complex):
                raise TypeError("dimensionless matrices need no conversion; use .rows")
            return value.to(unit)

        return np.array([[convert(value) for value in row] for row in self.rows], dtype=complex)

    def block(self, *, rows: str, columns: str) -> "Phases[Q]":
        """Select a block by circuit name, retaining row and column labels."""
        ri = [i for i, label in enumerate(self.labels) if label.split(".")[0] == rows]
        ci = [i for i, label in enumerate(self.columns) if label.split(".")[0] == columns]
        if not ri or not ci:
            raise KeyError(f"no matrix block for {rows!r}, {columns!r}")
        return Phases(
            tuple(tuple(self.rows[i][k] for k in ci) for i in ri),
            tuple(self.labels[i] for i in ri),
            tuple(self.columns[k] for k in ci),
        )

    def __len__(self) -> int:
        return len(self.rows)

    def __iter__(self) -> Iterator[tuple[Q, ...]]:
        return iter(self.rows)

    def __str__(self) -> str:
        cells: list[list[str]] = [[str(value) for value in row] for row in self.rows]
        if self.labels:
            cells = [
                ["", *self.columns],
                *[[label, *row] for label, row in zip(self.labels, cells, strict=True)],
            ]
        width = max((len(cell) for row in cells for cell in row), default=0)
        return "\n".join("  ".join(cell.rjust(width) for cell in row) for row in cells)


def impedance_matrix(rows: NDArray[np.complex128], labels: tuple[str, ...]) -> Phases[Impedance]:
    return Phases(tuple(tuple(impedance_value(complex(v)) for v in row) for row in rows), labels)


def impedance_value(value: complex) -> Impedance:
    return Impedance(ResistancePerLength(value.real), ReactancePerLength(value.imag))


def admittance_matrix(rows: NDArray[np.complex128], labels: tuple[str, ...]) -> Phases[Admittance]:
    return Phases(tuple(tuple(admittance_value(complex(v)) for v in row) for row in rows), labels)


def admittance_value(value: complex) -> Admittance:
    """Convert to admittance and normalize signed zeros."""
    return Admittance(
        ConductancePerLength(value.real + 0.0), SusceptancePerLength(value.imag + 0.0)
    )
