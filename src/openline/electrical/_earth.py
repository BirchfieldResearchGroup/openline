r"""Earth-return impedance and potential coefficients for a homogeneous half-space.

Evaluate Carson's full integral in closed form and Wise's potential integral by quadrature.
The quasi-TEM model includes soil conductivity and permittivity. All inputs use SI units.
"""

import cmath
import math
from collections.abc import Callable, Sequence
from decimal import Decimal, getcontext, localcontext
from fractions import Fraction
from functools import cache, lru_cache
from itertools import pairwise
from typing import Self

import numpy as np
from numpy.typing import NDArray

from openline.electrical import _span
from openline.units import EPSILON_0, MU_0

__all__ = ["carson", "carsons", "earth", "external", "interpolated", "potentials", "wise"]

type Floats = NDArray[np.float64]
type Complexes = NDArray[np.complex128]

SMALL = 2.0  # use floating-point series below this |beta|
LARGE = 40.0  # use asymptotic evaluation above this |beta|
DIGITS = 17  # target digits, with extra working precision for cancellation
TOLERANCE = 1e-13  # quadrature tolerance relative to the largest potential integral
POINTS = 16  # Chebyshev points an earth term is interpolated from across many lines


def external(near: float, image: float, frequency: float) -> float:
    r"""External reactance in Ω/m for wire separation ``near`` and image distance ``image``:

    .. math::  z = j\frac{\omega\mu_0}{2\pi}\ln\frac{D_{ik}}{d_{ik}}

    For self impedance, use the wire radius and twice its height."""
    return frequency * MU_0 * math.log(image / near)


def earth(
    above: float, apart: float, frequency: float, resistivity: float, permittivity: float
) -> complex:
    r"""Earth-return impedance in Ω/m for height sum ``above`` and separation ``apart``:

    .. math::  z = j\frac{\omega\mu_0}{\pi}\,J_{ik}

    ``resistivity`` is in Ω·m; ``permittivity`` is relative to vacuum. Returns zero at DC."""
    if frequency == 0:
        return 0j
    m, _ = _constants(frequency, resistivity, permittivity)
    return 2j * frequency * MU_0 * carson(above, apart, m)


def potentials(
    pairs: Sequence[tuple[float, float]] | NDArray[np.float64],
    frequency: float,
    resistivity: float,
    permittivity: float,
    scale: float = 0.0,
    raised: NDArray[np.float64] | None = None,
    kinds: NDArray[np.intp] | None = None,
) -> NDArray[np.complex128]:
    r"""Earth potential corrections in m/F for pairs of (height sum, horizontal separation):

    .. math::  p = \frac{1}{\pi\varepsilon_0}\,W_{ik}

    ``scale`` is the smallest coefficient, in m/F, that the corrections are added to. The
    quadrature tolerance is relative to it when it is larger than the corrections. ``raised``
    and ``kinds`` give a row of corrections for each of several geometries (``wise``).
    Returns zero at DC."""
    if frequency == 0:
        rows = () if raised is None else (len(raised),)
        return np.zeros((*rows, len(pairs)), dtype=complex)
    m, square = _constants(frequency, resistivity, permittivity)
    unit = math.pi * EPSILON_0
    return wise(pairs, m, square, scale * unit, raised, kinds) / unit


def interpolated(
    evaluate: Callable[[Floats], Complexes],
    lifts: Floats,
    kinds: NDArray[np.intp],
    count: int = POINTS,
) -> Complexes:
    """``evaluate(lifts)``: a row for each line, a row of ``lifts`` giving each kind of pair's
    lift in it, and a column for each pair, its kind in ``kinds``. A pair's earth term is
    analytic in its kind's lift, so it is evaluated at ``count`` Chebyshev points across each
    kind's lifts and interpolated from them, converging geometrically; with no more lines than
    points, at the lifts themselves."""
    if len(lifts) <= count:
        return evaluate(lifts)
    low, high = lifts.min(axis=0), lifts.max(axis=0)
    turns = np.arange(count)
    unit = np.cos(np.pi * turns / (count - 1))
    points = (low + high) / 2 + unit[:, None] * (high - low) / 2
    signs = np.ones(count)
    signs[1::2] = -1
    signs[[0, -1]] /= 2
    values = evaluate(points)
    found: Complexes = np.empty((len(lifts), values.shape[1]), dtype=complex)
    for kind in np.unique(kinds):
        among = kinds == kind
        found[:, among] = _barycentric(lifts[:, kind], points[:, kind], signs) @ values[:, among]
    return found


def _barycentric(at: Floats, points: Floats, signs: Floats) -> Floats:
    """The weights that interpolate from Chebyshev ``points`` at each of ``at``, a row for each:
    the barycentric formula (Berrut and Trefethen 2004)."""
    apart = at[:, None] - points
    hit = apart == 0
    with np.errstate(divide="ignore", invalid="ignore"):
        weights = signs / apart
        weights /= weights.sum(axis=1, keepdims=True)
    first = hit & (np.cumsum(hit, axis=1) == 1)
    found: Floats = np.where(hit.any(axis=1, keepdims=True), first, weights)
    return found


@lru_cache(maxsize=65536)
def carson(above: float, apart: float, m: complex) -> complex:
    r"""Carson's full integral for height sum ``above`` and horizontal separation ``apart``.

    Use the closed form in Theodoulidis (2015), equation (3):

    .. math::

        J_{ik} = \int_0^\infty \frac{e^{-(h_i + h_k)\xi}\cos x_{ik}\xi}
                 {\xi + \sqrt{\xi^2 + m^2}}\,d\xi
               = \tfrac12\Bigl[F\bigl(m(h_i + h_k - jx_{ik})\bigr)
                 + F\bigl(m(h_i + h_k + jx_{ik})\bigr)\Bigr]

    with

    .. math::

        F(\beta) = \int_0^\infty e^{-\beta\xi}\left(\sqrt{\xi^2 + 1} - \xi\right) d\xi
                 = \frac{\pi}{2\beta}\left[\mathbf H_1(\beta) - Y_1(\beta)\right]
                   - \frac{1}{\beta^2}

    in the Struve function :math:`\mathbf H_1` and the Bessel function of the second kind
    :math:`Y_1`. Carson's conduction-only model uses :math:`m^2 = j\omega\mu_0/\rho`.
    The numerical evaluation retains the full integral, including analytic continuation
    for arguments in the left half-plane."""
    return complex(carsons(np.array(above), np.array(apart), m))


def carsons(
    above: NDArray[np.float64], apart: NDArray[np.float64], m: complex
) -> NDArray[np.complex128]:
    """Carson's integral (``carson``) for arrays of height sums and separations."""
    found: NDArray[np.complex128] = (
        _fs(m * (above - 1j * apart)) + _fs(m * (above + 1j * apart))
    ) / 2
    return found


def wise(
    pairs: Sequence[tuple[float, float]] | NDArray[np.float64],
    m: complex,
    square: complex,
    scale: float = 0.0,
    raised: NDArray[np.float64] | None = None,
    kinds: NDArray[np.intp] | None = None,
) -> NDArray[np.complex128]:
    r"""Wise's potential integral (1948, equation 8), with ``square`` equal to :math:`n^2`:

    .. math::

        W_{ik} = \int_0^\infty \frac{e^{-(h_i + h_k)\xi}\cos x_{ik}\xi}
                 {n^2\xi + \sqrt{\xi^2 + m^2}}\,d\xi

    Integrate on a logarithmic grid near zero and a linear grid through the exponential
    tail, using adaptive Gauss-Legendre quadrature. The absolute tolerance is ``TOLERANCE``
    times the largest integral, or times ``scale`` when that is larger. Every pair is
    integrated on the same panels.

    With ``raised`` and ``kinds``, integrate every pair for each of several geometries: in
    geometry :math:`g`, pair :math:`p` has the height sum ``pairs[p][0] + raised[g][kinds[p]]``.
    The integrand's factor :math:`e^{-(h_i + h_k)\xi}` is the product of a pair's part and a
    geometry's part, so each panel is one matrix product. The result has a row for each
    geometry."""
    given = np.asarray(pairs, dtype=float).reshape(-1, 2)
    lift = np.zeros((1, 1)) if raised is None else raised
    kind = np.zeros(len(given), dtype=int) if kinds is None else kinds
    if not given.size or not lift.size:
        return np.zeros((len(given),) if raised is None else (len(lift), len(given)), dtype=complex)
    above, apart = given[:, :1], given[:, 1:]
    alike = [np.flatnonzero(kind == column) for column in range(lift.shape[1])]
    used = [column for column, among in enumerate(alike) if len(among)]
    lowest = min(float(above[alike[c]].min() + lift[:, c].min()) for c in used)
    highest = max(float(above[alike[c]].max() + lift[:, c].max()) for c in used)
    near = min(abs(m / square), abs(m), 1 / highest) * 1e-3
    m2 = m * m

    def term(xi: NDArray[np.float64], weights: NDArray[np.float64]) -> NDArray[np.complex128]:
        kernel = weights / (square * xi + np.sqrt(xi * xi + m2))
        fixed = np.exp(-above * xi) * np.cos(apart * xi) * kernel
        found = np.empty((len(lift), len(given)), dtype=complex)
        for column in used:
            found[:, alike[column]] = np.exp(-lift[:, column, None] * xi) @ fixed[alike[column]].T
        return found

    def logged(t: NDArray[np.float64], weights: NDArray[np.float64]) -> NDArray[np.complex128]:
        xi = np.exp(t)
        return term(xi, weights * xi)

    start, end = math.log(near), math.log(1 / lowest)
    steps = math.ceil((end - start) / 3)
    edges = [start + (end - start) * i / steps for i in range(steps + 1)]
    parts: list[tuple[_span.Term, float, float]] = [(term, 0.0, near)]
    parts += [(logged, a, b) for a, b in pairwise(edges)]
    parts += [(term, (1 + 6 * i) / lowest, (7 + 6 * i) / lowest) for i in range(7)]
    rough = [_span.panel(*part) for part in parts]
    floor = TOLERANCE * max(float(np.abs(sum(rough)).max()), scale) / len(parts)
    found: NDArray[np.complex128] = np.zeros_like(rough[0])
    for part, whole in zip(parts, rough, strict=True):
        found += _span.integral(*part, floor=floor, whole=whole)
    return found[0] if raised is None else found


def _constants(
    frequency: float, resistivity: float, permittivity: float
) -> tuple[complex, complex]:
    r"""Propagation constant :math:`m` and squared refractive index :math:`n^2` of an earth of
    resistivity :math:`\rho` and relative permittivity :math:`\varepsilon_r`, with the wave
    velocity in air (quasi-TEM):

    .. math::

        m^2 &= j\omega\mu_0\left[\frac{1}{\rho} + j\omega\varepsilon_0(\varepsilon_r - 1)\right] \\
        n^2 &= \varepsilon_r - \frac{j}{\omega\varepsilon_0\rho}"""
    omega = 2 * math.pi * frequency
    conducted = 1 / resistivity + 1j * omega * EPSILON_0 * (permittivity - 1)
    m = cmath.sqrt(1j * omega * MU_0 * conducted)
    square = permittivity - 1j / (resistivity * omega * EPSILON_0)
    return m, square


def _fs(beta: NDArray[np.complex128]) -> NDArray[np.complex128]:
    """F for an array of arguments: by the power series, as array arithmetic, where they are
    smaller than ``SMALL``, and one at a time (``_f``) elsewhere."""
    found = np.empty(beta.shape, dtype=complex)
    small = np.abs(beta) < SMALL
    found[small] = _small(beta[small])
    found[~small] = [_f(complex(each)) for each in beta[~small]]
    return found


def _small(beta: NDArray[np.complex128]) -> NDArray[np.complex128]:
    """F by its power series (``_series``) for an array of arguments smaller than ``SMALL``,
    each summed to the term at which the largest of them converges."""
    if not beta.size:
        return np.zeros(beta.shape, dtype=complex)
    mirrored = (beta.real < 0) & (beta.imag < 0)
    beta = np.where(mirrored, beta.conj(), beta)
    half = beta / 2
    square = half * half
    term = half.copy()
    struve = beta * beta * 2 / 3
    bessel, neumann, total = half.copy(), half.copy(), struve.copy()
    weighted = np.empty_like(term)
    harmonic = Fraction(1)
    for k in range(_terms(float(np.abs(beta).max()))):
        term *= square
        term *= -1 / ((k + 1) * (k + 2))
        struve *= square
        struve *= -4 / ((2 * k + 3) * (2 * k + 5))
        weight = float(2 * harmonic + Fraction(1, k + 2))
        harmonic += Fraction(1, k + 2)
        bessel += term
        neumann += np.multiply(term, weight, out=weighted)
        total += struve
    euler = float(_euler(DIGITS + 3))
    found = (total + neumann - bessel * (np.log(half) + euler) * 2) / (beta * 2)
    return np.where(mirrored, found.conj(), found)


def _terms(size: float) -> int:
    """How many terms after the first the power series of F takes to converge at an argument
    of magnitude ``size``. The terms' magnitudes follow from the argument's alone."""
    term, struve = size / 2, size * size * 2 / 3
    harmonic, k = Fraction(1), 0
    peak = max(term, struve)
    while True:
        term = term * size * size / (4 * (k + 1) * (k + 2))
        struve = struve * size * size / ((2 * k + 3) * (2 * k + 5))
        weight = float(2 * harmonic + Fraction(1, k + 2))
        harmonic += Fraction(1, k + 2)
        k += 1
        if max(term * weight, struve) <= 10.0**-DIGITS * peak:
            return k


def _f(beta: complex) -> complex:
    r"""Evaluate F with series or asymptotics to floating-point precision.

    Extra decimal precision prevents cancellation in the intermediate range. In the left
    half-plane with :math:`\mathrm{Im}\,\beta \geq 0`, retain the Hankel term required by
    analytic continuation (DLMF 10.11.6):

    .. math::

        F(\beta) = -F(-\beta) - 2/\beta^2 + j\pi H_1^{(2)}(-\beta)/\beta
    """
    if beta.real < 0 and beta.imag < 0:
        return _f(beta.conjugate()).conjugate()
    size = abs(beta)
    if size >= LARGE:
        expanded = _expansion(beta)
        if beta.real < 0:
            expanded += 1j * math.pi / beta * _hankel2(-beta)
        return expanded
    if size < SMALL:
        return complex(_small(np.array([beta]))[0])
    digits = DIGITS + 3 + math.ceil(size / math.log(10))
    with localcontext() as context:
        context.prec = digits
        z = _Exact(Decimal(beta.real), Decimal(beta.imag))
        value = _series(z, _log(z / 2), _Exact(_euler(digits), Decimal(0)), 10.0**-digits)
        return complex(float(value.re), float(value.im))


def _series(beta: "_Exact", log_half: "_Exact", gamma: "_Exact", precision: float) -> "_Exact":
    r"""F by the power series of :math:`\mathbf H_1` and :math:`Y_1` (A&S 12.1.3 and 9.1.11),
    the :math:`2/\pi\beta` of :math:`Y_1` cancelling the :math:`1/\beta^2`:

    .. math::

        F(\beta) = \frac{1}{2\beta}\left[\sum_q \frac{2(-1)^q\beta^{2q+2}}{(2q+1)!!\,(2q+3)!!}
            + \sum_q (\mathcal H_q + \mathcal H_{q+1})\,b_q
            - 2\left(\ln\frac{\beta}{2} + \gamma\right)\sum_q b_q\right]

    with :math:`b_q = (-1)^q(\beta/2)^{2q+1}/q!\,(q+1)!`, :math:`\mathcal H_q` the harmonic
    numbers and :math:`\gamma` Euler's constant."""
    half = beta / 2
    square = half * half
    term = half
    struve = beta * beta * 2 / 3
    bessel, neumann, total = term, term, struve
    harmonic, k = Fraction(1), 0
    peak = max(abs(term), abs(struve))
    while True:
        term = -term * square / ((k + 1) * (k + 2))
        struve = -struve * square * 4 / ((2 * k + 3) * (2 * k + 5))
        weight = 2 * harmonic + Fraction(1, k + 2)
        harmonic += Fraction(1, k + 2)
        k += 1
        bessel, neumann, total = bessel + term, neumann + term * weight, total + struve
        peak = max(peak, abs(term), abs(struve))
        if max(abs(term) * float(weight), abs(struve)) <= precision * peak:
            return (total + neumann - bessel * (log_half + gamma) * 2) / (beta * 2)


def _expansion(beta: complex) -> complex:
    r"""F at large :math:`\beta`, by the asymptotic expansion of :math:`\mathbf H_1 - Y_1`
    (A&S 12.1.31), summed to its smallest term:

    .. math::

        \mathbf H_1(\beta) - Y_1(\beta) &\sim \frac{1}{\pi}\sum_q b_q \\
        b_0 &= 2 \\
        b_{q+1} &= b_q\,\frac{1 - 4q^2}{\beta^2}"""
    term = total = 2 + 0j
    k = 0
    while True:
        following = term * (1 - 4 * k * k) / (beta * beta)
        if abs(following) >= abs(term) or abs(following) <= 1e-17 * abs(total):
            return total / (2 * beta) - 1 / (beta * beta)
        term = following
        total += term
        k += 1


def _hankel2(z: complex) -> complex:
    r"""Evaluate :math:`H_1^{(2)}(z)` for |z| >= 40 in the fourth quadrant (DLMF 10.17.6)."""
    term = total = 1 + 0j
    k = 0
    while True:
        k += 1
        following = term * (4 - (2 * k - 1) ** 2) / (8j * k * z)
        if abs(following) >= abs(term) or abs(following) <= 1e-17 * abs(total):
            # Keep the fixed phase separate to avoid losing it when |Re z| is large.
            phase = cmath.exp(-1j * z) * cmath.exp(3j * math.pi / 4)
            return cmath.sqrt(2 / (math.pi * z)) * phase * total
        term = following
        total += term


class _Exact:
    """A complex number of decimal parts, in the precision of the context it is made in."""

    __slots__ = ("im", "re")

    def __init__(self, re: Decimal, im: Decimal) -> None:
        self.re, self.im = re, im

    def __add__(self, other: Self) -> Self:
        return type(self)(self.re + other.re, self.im + other.im)

    def __sub__(self, other: Self) -> Self:
        return type(self)(self.re - other.re, self.im - other.im)

    def __neg__(self) -> Self:
        return type(self)(-self.re, -self.im)

    def __mul__(self, other: "Self | int | Fraction") -> Self:
        if isinstance(other, _Exact):
            re = self.re * other.re - self.im * other.im
            return type(self)(re, self.re * other.im + self.im * other.re)
        scale = Decimal(other.numerator) / Decimal(other.denominator)
        return type(self)(self.re * scale, self.im * scale)

    def __truediv__(self, other: "Self | int") -> Self:
        if isinstance(other, _Exact):
            size = other.re * other.re + other.im * other.im
            re = (self.re * other.re + self.im * other.im) / size
            return type(self)(re, (self.im * other.re - self.re * other.im) / size)
        return type(self)(self.re / other, self.im / other)

    def __abs__(self) -> float:
        return math.hypot(float(self.re), float(self.im))


def _log(z: _Exact) -> _Exact:
    """The principal logarithm, in the context's precision."""
    size = (z.re * z.re + z.im * z.im).ln() / 2
    if z.re > 0:
        return _Exact(size, _atan(z.im / z.re))
    turn = _pi() if z.im >= 0 else -_pi()
    if z.re < 0:
        return _Exact(size, _atan(z.im / z.re) + turn)
    return _Exact(size, turn / 2)


def _atan(x: Decimal) -> Decimal:
    r"""The arctangent, in the context's precision: halved by
    :math:`\arctan v = 2\arctan\frac{v}{1 + \sqrt{1 + v^2}}` until small, then by its series."""
    halvings = 0
    while abs(x) > Decimal("0.1"):
        x = x / (1 + (1 + x * x).sqrt())
        halvings += 1
    total, power, square, k = x, x, x * x, 0
    while True:
        k += 1
        power = -power * square
        step = power / (2 * k + 1)
        if abs(step) <= abs(total).scaleb(-getcontext().prec):
            return total * (1 << halvings)
        total += step


def _pi() -> Decimal:
    """Pi, in the context's precision."""
    return _pi_to(getcontext().prec)


@cache
def _pi_to(digits: int) -> Decimal:
    """Pi to ``digits``: four times the arctangent of one."""
    with localcontext() as context:
        context.prec = digits
        return 4 * _atan(Decimal(1))


@cache
def _euler(digits: int) -> Decimal:
    r"""Euler's constant :math:`\gamma` to ``digits``, by Brent and McMillan's algorithm B1:
    with :math:`U_0 = -\ln N`, :math:`V_0 = 1`,

    .. math::

        V_q &= V_{q-1}\frac{N^2}{q^2} \\
        U_q &= \frac{1}{q}\left(\frac{U_{q-1}N^2}{q} + V_q\right) \\
        \gamma &= \frac{\sum U_q}{\sum V_q} + O(e^{-4N})"""
    with localcontext() as context:
        context.prec = digits + 10
        size = math.ceil((digits + 10) * math.log(10) / 4) + 1
        square = Decimal(size * size)
        u: Decimal = -Decimal(size).ln()
        v = Decimal(1)
        us, vs, q = u, v, 0
        while True:
            q += 1
            v = v * square / (q * q)
            u = (u * square / q + v) / q
            us, vs = us + u, vs + v
            if q > size and v < vs.scaleb(-(digits + 10)):
                return us / vs
