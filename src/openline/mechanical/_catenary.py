r"""Sag and tension in a span, accounting for conductor weight, stiffness, and expansion."""

import math
from dataclasses import dataclass
from functools import lru_cache

from openline.conductors import Conductor
from openline.limits.rules import TensionLimit
from openline.lines import Strung
from openline.materials import Steel
from openline.units import Force, Length, Temperature, celsius, m, n

from ._properties import stiffness, strength, weight

__all__ = ["sag", "strung", "tension"]

# The ratio wS/2H at which a catenary's tension at its supports, H cosh(wS/2H), is least: the
# root of u tanh u = 1.
_RATIO_AT_LEAST_SUPPORT_TENSION = 1.199678640257734
_LEVEL = m(0)


def tension(
    conductor: Conductor,
    strung: Strung,
    span: Length,
    temperature: Temperature,
    *,
    rise: Length = _LEVEL,
) -> Force:
    r"""Horizontal tension :math:`H` in a span :math:`S` at ``temperature``.

    Give the horizontal span and end height minus start height as ``rise``. The stringing
    tension is horizontal at the specified inclination. For level supports, the
    following expressions apply. With weight per unit length :math:`w` and catenary
    constant :math:`c = H/w`, the conductor has length :math:`L` and mean tension
    :math:`\bar N` as follows.

    .. math::  L &= 2c\sinh\frac{S}{2c} \\
               \bar N &= H\,\frac{S + c\sinh(S/c)}{2L}

    Strand :math:`s` has :func:`stiffness` :math:`k_s` and expansion coefficient
    :math:`\alpha_s`, and carries tension only:

    .. math::  \bar N &= \sum_s k_s \max(\varepsilon_s, 0) \\
               \varepsilon_s &= \frac{L}{L_0\,[1 + \alpha_s(T - T_0)]} - 1

    with :math:`L_0` the unstressed length at the stringing temperature :math:`T_0`, where the
    strands share one strain. When the aluminum goes slack, the core carries the load. The
    stringing tension includes creep and permanent set, which are not modeled apart."""
    if not (0 < span.si < math.inf and 0 < strung.tension.si < math.inf):
        raise ValueError("span and stringing tension must be positive and finite")
    if not isinstance(rise, Length) or not math.isfinite(rise.si):
        raise ValueError("rise must be a finite length")
    if temperature == strung.temperature:
        return strung.tension
    return n(_tension(conductor, span, strung, temperature, rise))


def sag(
    conductor: Conductor,
    strung: Strung,
    span: Length,
    temperature: Temperature,
    *,
    at: float = 0.5,
    rise: Length = _LEVEL,
) -> Length:
    r"""Vertical drop below the straight chord at horizontal fraction ``at``.

    For a level span and fraction :math:`u`

    .. math::  y(u) = c\left[\cosh\frac{S}{2c} - \cosh\frac{(u - \tfrac12)S}{c}\right]

    with :math:`c = H/w` from :func:`tension` and :func:`weight`."""
    if not 0 <= at <= 1:
        raise ValueError("expected a span fraction between zero and one")
    c = tension(conductor, strung, span, temperature, rise=rise).si / weight(conductor).si
    # Use the nearer end so no large cosines are subtracted near a support.
    a = span.si / (2 * c)
    t, dz = (at, rise.si) if at <= 0.5 else (1 - at, -rise.si)
    shift = math.asinh(dz / (2 * c * math.sinh(a)))
    return m(t * dz + 2 * c * math.sinh(a * t) * math.sinh(a * (1 - t) - shift))


def strung(
    conductor: Conductor,
    limit: TensionLimit,
    span: Length,
    *,
    core: type[Steel] | None = None,
) -> Strung:
    r"""Stringing that brings the tension at the supports of a level span to ``limit``.

    At the limit's temperature, the tension at the supports, :math:`H\cosh(S/2c)`, equals the
    limit's fraction of the rated :func:`strength`. ``core`` names the grade of a core the
    design leaves open."""
    w, s = weight(conductor).si, span.si
    allowed = limit.fraction * strength(conductor, core=core).si
    low = w * s / (2 * _RATIO_AT_LEAST_SUPPORT_TENSION)
    if low * math.cosh(_RATIO_AT_LEAST_SUPPORT_TENSION) > allowed:
        raise ValueError(f"{conductor.title}: a span of {span} is too long for that limit")
    high = allowed
    while (high - low) > 1e-12 * high:
        middle = (low + high) / 2
        at_supports = middle * math.cosh(w * s / (2 * middle))
        low, high = (middle, high) if at_supports < allowed else (low, middle)
    return Strung(n((low + high) / 2), limit.temperature)


@dataclass(frozen=True, slots=True)
class Plane:
    """Chord projections normal to and against a uniform load, in SI units."""

    span: float
    rise: float
    load: float

    def geometry(self, h: float) -> tuple[float, float]:
        """Arc length and mean tension for the given transverse tension."""
        c = h / self.load
        half = self.span / (2 * c)
        level = 2 * c * math.sinh(half)
        length = math.hypot(level, self.rise)
        # The catenary arguments at the ends are shift +/- half, where
        # sinh(shift) = rise / level. Integrate H cosh(x/c) over arc length.
        double = 1 + 2 * (self.rise / level) ** 2
        mean = h * (self.span + c * math.sinh(2 * half) * double) / (2 * length)
        return length, mean

    def pull(self, h: float, sign: int) -> float:
        """Component against the load at the start (+1) or end (-1)."""
        c = h / self.load
        half = self.span / (2 * c)
        level = 2 * c * math.sinh(half)
        return (
            sign * h * (self.rise / level) * math.cosh(half)
            - self.load * math.hypot(level, self.rise) / 2
        )


@lru_cache(maxsize=4096)
def _tension(
    conductor: Conductor,
    span: Length,
    strung: Strung,
    temperature: Temperature,
    rise: Length,
    loaded: Plane | None = None,
) -> float:
    """Use the same bare stringing geometry for every weather condition."""
    if not (0 < span.si < math.inf and 0 < strung.tension.si < math.inf):
        raise ValueError("span and stringing tension must be positive and finite")
    bare = Plane(span.si, rise.si, weight(conductor).si)
    current = loaded or bare
    if current == bare and temperature == strung.temperature:
        return strung.tension.si
    parts = [
        (k.si, strand.material.expansion.si)
        for k, strand in zip(stiffness(conductor), conductor.strands, strict=True)
    ]
    stretched = sum(k for k, _ in parts)
    length, mean = bare.geometry(strung.tension.si)
    unstressed = length / (1 + mean / stretched)
    delta = temperature.to(celsius) - strung.temperature.to(celsius)

    def excess(h: float) -> float:
        length, mean = current.geometry(h)
        pulled = sum(k * max(length / (unstressed * (1 + a * delta)) - 1, 0) for k, a in parts)
        return pulled - mean

    low, high = current.load * current.span / 50, current.load * current.span * 100
    if excess(low) <= 0:
        raise ValueError("span exceeds the tension solution range")
    while excess(high) > 0:
        high *= 2
    while (high - low) > 1e-12 * high:
        middle = (low + high) / 2
        low, high = (middle, high) if excess(middle) > 0 else (low, middle)
    return (low + high) / 2
