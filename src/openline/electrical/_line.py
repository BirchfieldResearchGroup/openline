"""Wire positions along a span, including bundle spacing and sag."""

import math
from dataclasses import dataclass
from functools import cached_property
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from openline.conductors import Conductor, WireSpec
from openline.lines import Hanging, Line, Placed, Strung
from openline.structures.geometry import Point
from openline.units import Length, Temperature, m

from ..mechanical import sag, tension, weight

__all__ = [
    "Geometry",
    "Held",
    "Pairs",
    "attached",
    "geometry",
    "groups",
    "held",
    "images",
    "mean_sag",
    "pairs",
    "wires",
]

type Floats = NDArray[np.float64]
type Ints = NDArray[np.intp]


@dataclass(frozen=True)
class Geometry:
    """The wires of one structure in lines that differ only in datum height, sag and radius."""

    across: Floats
    """Each wire's place across the line, in meters."""
    held: Floats
    """Each wire's height above the datum where it is held, in meters."""
    sets: Ints
    """The set each wire sags with: the wires of one conductor strung alike."""
    groups: list[list[int]]
    """The wires of each phase."""
    datum: Floats
    """Each line's datum height above the earth, in meters."""
    sags: Floats
    """Each set's sag averaged along the span, in meters: a row for each line."""
    radii: Floats
    """Each wire's radius, in meters: a row for each line."""

    @cached_property
    def pairs(self) -> "Pairs":
        return pairs(self)

    @classmethod
    def from_wires(
        cls,
        wires: list["Held"],
        *,
        base: float,
        sets: Ints,
        datum: Floats,
        sags: Floats,
        radii: Floats,
    ) -> "Geometry":
        return cls(
            across=np.array([w.across for w in wires]),
            held=np.array([w.height - base for w in wires]),
            groups=groups(wires),
            sets=sets,
            datum=datum,
            sags=sags,
            radii=radii,
        )


class Pairs(NamedTuple):
    """Every pair of a geometry's wires, a wire with itself included."""

    whole: Ints
    """Each pair's place in a full matrix, by its two wires."""
    kinds: Ints
    """Which pair of sets each pair's wires are of."""
    apart: Floats
    """Each pair's horizontal separation, in meters."""
    held: Floats
    """Each pair's sum of heights above the datum where held, in meters."""
    lowered: Floats
    """What each kind of pair's sum of heights changes by in each line, in meters."""
    near: Floats
    """Each pair's distance in each line, a wire's radius from itself, in meters."""

    @property
    def above(self) -> Floats:
        """Each pair's sum of heights above the earth in each line, in meters."""
        found: Floats = self.held + self.lowered[:, self.kinds]
        return found


class Held(NamedTuple):
    """A wire of a line where the structure holds it."""

    conductor: Conductor | WireSpec
    """What it is strung with."""
    strung: Strung
    """How it is strung."""
    across: float
    """Where it is held, across the line, in meters."""
    height: float
    """How high above the earth it is held, in meters."""
    phase: int
    """The phase it is of, circuit by circuit from zero; a shield wire, none: -1."""


def clear_above_earth(height: Floats, drop: Floats, radius: Floats) -> NDArray[np.bool_]:
    """Which wire surfaces stay above the earth at midspan, for one or many lines."""
    return np.greater(height - drop, radius)


def held(line: Line, temperature: Temperature) -> list[Held]:
    """Phase conductors followed by shield wires, with attachment and stringing data.

    Raises ``ValueError`` where a wire sags to the earth at ``temperature``: its midspan sag
    is found once for the wires strung alike."""
    found = attached(line)
    sags: dict[tuple[Conductor | WireSpec, Strung], float] = {}
    for wire in found:
        key = (wire.conductor, wire.strung)
        if key not in sags:
            drop = sag(wire.conductor, wire.strung, span=line.span, temperature=temperature, at=0.5)
            sags[key] = drop.si
    heights = np.array([w.height for w in found])
    drops = np.array([sags[w.conductor, w.strung] for w in found])
    radii = np.array([w.conductor.diameter.si / 2 for w in found])
    if not clear_above_earth(heights, drops, radii).all():
        raise ValueError(f"a wire of {line.structure.name}'s line sags to the earth")
    return found


def attached(line: Line) -> list[Held]:
    """Phase conductors followed by shield wires, each where the structure holds it."""
    found: list[Held] = []
    phase = 0
    for circuit in line.circuits:
        for each in circuit.phases:
            for at in each.held:
                height = line.height.si + at.height.si
                found.append(Held(each.conductor, each.strung, at.across.si, height, phase))
            phase += 1
    for shield in line.shields:
        clamped = shield.support.point
        height = line.height.si + clamped.height.si
        found.append(Held(shield.conductor, shield.strung, clamped.across.si, height, -1))
    return found


def groups(wires: list[Held]) -> list[list[int]]:
    """Wire indices of each phase."""
    phases = max((wire.phase for wire in wires), default=-1) + 1
    return [[i for i, wire in enumerate(wires) if wire.phase == phase] for phase in range(phases)]


def geometry(line: Line, wires: list[Held], temperature: Temperature) -> Geometry:
    """A line's wires, each at its height averaged along the span (``mean_sag``). Series
    impedance and shunt admittance take this same geometry."""
    sets: dict[tuple[Conductor | WireSpec, Strung], int] = {}
    for wire in wires:
        sets.setdefault((wire.conductor, wire.strung), len(sets))
    drops = [mean_sag(c, s, span=line.span, temperature=temperature) for c, s in sets]
    return Geometry.from_wires(
        wires,
        base=line.height.si,
        sets=np.array([sets[wire.conductor, wire.strung] for wire in wires]),
        datum=np.array([line.height.si]),
        sags=np.array([drops]),
        radii=np.array([[wire.conductor.diameter.si / 2 for wire in wires]]),
    )


def wires(line: Line, temperature: Temperature) -> tuple[Hanging, ...]:
    """Each wire of a line at its mean height along the span at ``temperature``, phase
    subconductors by circuit and phase, then shield wires: the geometry of :func:`impedance`
    and :func:`admittance`. Raises ``ValueError`` where a wire sags to the earth."""
    found = held(line, temperature)
    at = geometry(line, found, temperature)
    heights = at.datum[0] + at.held - at.sags[0, at.sets]
    labels = line.labels
    return tuple(
        Hanging(
            conductor=wire.conductor,
            phase=labels[wire.phase] if wire.phase >= 0 else None,
            placed=Placed(wire.conductor.diameter / 2, Point(m(wire.across), m(0), m(height))),
        )
        for wire, height in zip(found, heights.tolist(), strict=True)
    )


def pairs(at: Geometry) -> Pairs:
    """Every pair of a geometry's wires, in the order of a matrix's lower triangle."""
    count = len(at.across)
    i, k = np.tril_indices(count)
    whole = np.empty((count, count), dtype=np.intp)
    whole[i, k] = whole[k, i] = np.arange(len(i))
    low, high = np.minimum(at.sets[i], at.sets[k]), np.maximum(at.sets[i], at.sets[k])
    combined, kinds = np.unique(low * len(at.sags[0]) + high, return_inverse=True)
    first, second = np.divmod(combined, len(at.sags[0]))
    lowered = 2 * at.datum[:, None] - at.sags[:, first] - at.sags[:, second]
    apart = np.abs(at.across[i] - at.across[k])
    height = at.datum[:, None] + at.held - at.sags[:, at.sets]
    near = np.where(i == k, at.radii[:, i], np.hypot(apart, height[:, i] - height[:, k]))
    return Pairs(whole, kinds, apart, at.held[i] + at.held[k], lowered, near)


def mean_sag(
    conductor: Conductor | WireSpec, strung: Strung, *, span: Length, temperature: Temperature
) -> float:
    r"""A wire's sag averaged along a level span, in meters:

    .. math::  \bar y = \int_0^1 y(u)\,du
               = c\left[\cosh\frac{S}{2c} - \frac{2c}{S}\sinh\frac{S}{2c}\right]

    with :math:`y(u)` its sag (``mechanical.sag``), :math:`S` the span and :math:`c = H/w`."""
    c = tension(conductor, strung, span=span, temperature=temperature).si
    c /= weight(conductor).si
    half = span.si / (2 * c)
    return c * (math.cosh(half) - math.sinh(half) / half)


def images(a: Placed, b: Placed) -> tuple[float, float]:
    """Wire-to-wire and wire-to-image distances, in meters: for a wire itself, its radius and
    twice its height."""
    if a == b:
        return a.radius.si, 2 * a.point.height.si
    apart = abs(a.point.across.si - b.point.across.si)
    near = math.hypot(apart, a.point.height.si - b.point.height.si)
    return near, math.hypot(apart, a.point.height.si + b.point.height.si)
