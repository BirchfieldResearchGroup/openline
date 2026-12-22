"""Check a complete bundled circuit by direct integration and constrained currents."""

import math

import numpy as np
import pytest

from openline import electrical, geometry, mechanical
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.lines import Line


def test_twenty_wire_phase_matrices(installed_span: geometry.Assembly) -> None:
    """Check the example at stringing temperature, where both tensions are specified.

    Use the catalog's internal conductor impedances. Independently place the
    wires, integrate the earth terms and solve for all twenty wire currents.
    """
    line = installed_span.design
    assert isinstance(line, Line)
    temperature, frequency = u.celsius(15), u.hz(60)
    omega = math.tau * frequency.si
    shield = a475_hs.IN_1_2
    wires = [TERN] * 18 + [shield] * 2
    # Integrate the sag in the two catenaries by Gauss quadrature.
    nodes, weights = np.polynomial.legendre.leggauss(16)
    c = np.array([17700.0 / mechanical.weight(TERN).si, 9500.0 / mechanical.weight(shield).si])
    half = 213.36 / c
    mean = c * (np.cosh(half) - np.cosh(np.outer(half, nodes)) @ weights / 2)
    angle = np.arange(1, 7) * math.pi / 3
    centers = np.repeat([-13.716, 0.0, 13.716], 6)
    x = np.r_[centers + 0.381 * np.tile(np.cos(angle), 3), -11, 11]
    h = np.r_[32.685422059 - mean[0] + 0.381 * np.tile(np.sin(angle), 3), [47.18 - mean[1]] * 2]
    dx = np.subtract.outer(x, x)
    above = np.add.outer(h, h)
    d = np.hypot(dx, np.subtract.outer(h, h))
    np.fill_diagonal(d, [wire.diameter.si / 2 for wire in wires])
    images = np.log(np.hypot(dx, above) / d)

    # Integrate Carson and Wise on log-spaced abscissae, including the
    # narrow low-frequency transition in the shunt integrand.
    rho, permittivity = 100.0, 10.0
    square = permittivity - 1j / (omega * u.EPSILON_0 * rho)
    m2 = 1j * omega * u.MU_0 * (1 / rho + 1j * omega * u.EPSILON_0 * (permittivity - 1))
    t = np.linspace(-60, 2, 1025)
    xi = np.exp(t)
    root = np.sqrt(xi**2 + m2)
    kernel = xi * np.exp(-above[:, :, None] * xi) * np.cos(dx[:, :, None] * xi)
    carson = np.trapezoid(kernel / (xi + root), t)
    wise = np.trapezoid(kernel / (square * xi + root), t)
    internal = [
        electrical.internal_impedance(wire, temperature, frequency).to(u.ohm_per_m)
        for wire in wires
    ]
    z = np.diag(internal) + 1j * 60 * u.MU_0 * (images + 2 * carson)
    p = (images + 2 * wise) / (math.tau * u.EPSILON_0)

    # Each column injects one ampere into one bundle. Impose a common
    # voltage drop within each bundle and zero on the two shield wires.
    bundle = np.vstack((np.repeat(np.eye(3), 6, axis=0), np.zeros((2, 3))))
    system = np.block([[z, -bundle], [bundle.T, np.zeros((3, 3))]])
    injections = np.vstack((np.zeros((20, 3)), np.eye(3)))
    impedance = np.linalg.solve(system, injections)[-3:]
    charges = np.linalg.solve(p, bundle)
    admittance = 1j * omega * charges[:18].reshape(3, 6, 3).sum(axis=1)
    result = electrical.parameters(line, temperature, frequency)
    assert result.impedance.to(u.ohm_per_m) == pytest.approx(impedance, rel=1e-9, abs=1e-15)
    assert result.admittance.to(u.s_per_m) == pytest.approx(admittance, rel=1e-9, abs=1e-19)
