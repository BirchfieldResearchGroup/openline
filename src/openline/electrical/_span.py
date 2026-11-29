"""Adaptive Gauss-Legendre integration of several integrands at once."""

from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray

__all__ = ["integral", "panel"]

ORDER = 16  # Gauss-Legendre points to a panel
TOLERANCE = 1e-13  # of a panel's largest value, by which its two estimates agree

type Term = Callable[[NDArray[np.float64], NDArray[np.float64]], NDArray[np.complex128]]

_NODES, _WEIGHTS = np.polynomial.legendre.leggauss(ORDER)


def integral(
    term: Term,
    a: float,
    b: float,
    floor: float = 0.0,
    whole: NDArray[np.complex128] | None = None,
) -> NDArray[np.complex128]:
    """Integrate each integrand of ``term`` from ``a`` to ``b``.

    ``term`` takes a panel's points and their weights and returns each integrand's weighted
    sum over them. Subdivide panels until estimates agree within the relative tolerance or
    absolute ``floor``. ``whole`` is the one-panel estimate, where it is already known."""
    return _refined(term, a, b, panel(term, a, b) if whole is None else whole, floor)


def _refined(
    term: Term, a: float, b: float, whole: NDArray[np.complex128], floor: float
) -> NDArray[np.complex128]:
    middle = (a + b) / 2
    left, right = panel(term, a, middle), panel(term, middle, b)
    halves = left + right
    error = float(np.abs(halves - whole).max(initial=0.0))
    largest = float(np.abs(halves).max(initial=0.0))
    if error <= max(TOLERANCE * largest, floor) or b - a < 1e-12:
        return halves
    return _refined(term, a, middle, left, floor) + _refined(term, middle, b, right, floor)


def panel(term: Term, a: float, b: float) -> NDArray[np.complex128]:
    """Integrate each integrand of ``term`` over one panel using ``ORDER`` quadrature points."""
    half, middle = (b - a) / 2, (a + b) / 2
    return term(middle + half * _NODES, half * _WEIGHTS)
