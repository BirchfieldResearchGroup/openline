"""A line's series impedance and shunt admittance matrices together."""

from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from openline.electrical import _line
from openline.electrical.results import Parameters
from openline.environment import Earth
from openline.lines import Line
from openline.units import Frequency, Temperature

from .series import _impedances, internal_by_wire
from .shunt import _admittances

type Matrices = NDArray[np.complex128]


def solve_batch(
    at: _line.Geometry, internal: Matrices, *, earth: Earth, frequency: Frequency
) -> tuple[Matrices, Matrices]:
    """Series and shunt matrices in SI, one matrix per line sharing this wire layout."""
    return (
        _impedances(at, internal, earth=earth, frequency=frequency),
        _admittances(at, earth=earth, frequency=frequency),
    )


class PreparedLine(NamedTuple):
    line: Line
    wires: list[_line.Held]
    geometry: _line.Geometry
    temperature: Temperature

    def solve(self, frequency: Frequency) -> tuple[NDArray[np.complex128], NDArray[np.complex128]]:
        own = internal_by_wire(self.wires, temperature=self.temperature, frequency=frequency)
        z, y = solve_batch(self.geometry, own, earth=self.line.earth, frequency=frequency)
        return z[0], y[0]


def prepare(line: Line, temperature: Temperature) -> PreparedLine:
    wires = _line.held(line, temperature)
    return PreparedLine(line, wires, _line.geometry(line, wires, temperature), temperature)


def parameters(line: Line, temperature: Temperature, frequency: Frequency) -> Parameters:
    """Phase impedance and admittance matrices per unit length."""
    z, y = prepare(line, temperature).solve(frequency)
    return Parameters.from_si(z, y, line.labels)
