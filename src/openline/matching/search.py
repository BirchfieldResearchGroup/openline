"""Catalog lines that match a line's equivalent circuit."""

import cmath
import math
from collections.abc import Iterable, Sequence
from copy import copy
from functools import lru_cache
from heapq import merge
from itertools import repeat
from typing import Any, NamedTuple

import numpy as np
from scipy.spatial import KDTree  # type: ignore[import-untyped]

from openline.conductors import Conductor
from openline.hardware import InsulatorString, Yoke
from openline.lines import Line
from openline.matching import candidates as _candidates
from openline.matching.candidates import (
    FREQUENCY,
    TEMPERATURE,
    Catalog,
    Complexes,
    Floats,
    Ints,
)
from openline.matching.result import Match
from openline.structures import Structure
from openline.units import (
    Conductance,
    Frequency,
    Length,
    Reactance,
    Resistance,
    Susceptance,
    Temperature,
    Voltage,
    m,
)

__all__ = ["Candidates", "matches"]


def matches(
    R: Resistance,
    X: Reactance,
    B: Susceptance,
    G: Conductance,
    *,
    voltage: Voltage,
    circuits: int | Iterable[int] = 1,
    length: Length | None = None,
    distance: Length | None = None,
    within: float | None = None,
    limit: int | None = None,
    structures: Iterable[Structure[Any]] | None = None,
    conductors: Iterable[Conductor] | None = None,
    insulators: Iterable[InsulatorString] | None = None,
    yokes: Iterable[Yoke] | None = None,
    temperature: Temperature = TEMPERATURE,
    frequency: Frequency = FREQUENCY,
) -> tuple[Match, ...]:
    r"""Catalog lines whose positive-sequence equivalent pi comes closest to
    :math:`R + jX` and :math:`G + jB`, best first; with ``within``, only those whose error is
    that or less. A positive ``limit`` returns at most that many across all circuit counts.

    ``circuits`` gives the number of identical, independent circuits in parallel. Pass one
    count (default 1) or several, such as ``circuits=(1, 2)``, to compare them. For N circuits
    of equal length, each must fit N times the branch series impedance and 1/N of its total
    shunt admittance. Equal errors are ordered by count, then catalog order.

    A support with two distinct lower V-string pins requires matching strings and a yoke.

    Candidates hang on ``structures``, by default those of the lowest voltage the catalog lists
    at or above ``voltage``, a given structure at the lowest it lists at or above ``voltage``, a
    davit pole on its reference pole; strung with ``conductors``, by default every phase
    conductor; from ``insulators``, by default every catalog string of that voltage; with one
    conductor a phase, or a bundle on ``yokes``, by default every catalog yoke, as they suit the
    structure's supports; at ``temperature`` and ``frequency`` (50 °C and 60 Hz unless given). Each
    returned circuit carries both the requested operating voltage and the selected equipment
    class. Each circuit at the selected rating is fitted with its peers present. On a mixed-voltage
    structure, circuits of other ratings are omitted. Mirror-equivalent circuits are fitted
    once. Without a given length, each candidate takes the real length :math:`\ell` that brings
    :math:`\gamma\ell` nearest the branch's principal electrical length
    :math:`\theta = \operatorname{acosh}(1 + ZY/2)`, subject to the
    minimum route length ``distance``. A given length must also reach that distance. Each
    candidate's values are kept to 20 bits of significand, a relative 4.8e-7, and its error is
    resolved to that."""
    target, counts = _asked(R, X, B, G, circuits, length, distance, within, limit)
    among = Candidates(
        voltage,
        structures=structures,
        conductors=conductors,
        insulators=insulators,
        yokes=yokes,
        temperature=temperature,
        frequency=frequency,
    )
    return _fitted(among._parts, target, circuits=counts, within=within, limit=limit)


class Candidates:
    """The lines :func:`~openline.matching.matches` searches, selected alike and built once to
    search many times. ``a + b`` searches both as one catalog, ``a`` first;
    ``a.matches(...) or b.matches(...)`` searches ``b`` only where ``a`` has no match."""

    __slots__ = ("_at", "_parts")

    def __init__(
        self,
        voltage: Voltage,
        *,
        structures: Iterable[Structure[Any]] | None = None,
        conductors: Iterable[Conductor] | None = None,
        insulators: Iterable[InsulatorString] | None = None,
        yokes: Iterable[Yoke] | None = None,
        temperature: Temperature = TEMPERATURE,
        frequency: Frequency = FREQUENCY,
    ) -> None:
        self._at = (voltage, temperature, frequency)
        self._parts: tuple[_Index, ...] = (
            _index(
                voltage,
                None if structures is None else tuple(structures),
                None if conductors is None else tuple(conductors),
                None if insulators is None else tuple(insulators),
                None if yokes is None else tuple(yokes),
                temperature,
                frequency,
            ),
        )

    def __add__(self, other: "Candidates") -> "Candidates":
        if self._at != other._at:
            raise ValueError("candidates combine at one voltage, temperature and frequency")
        both = copy(self)
        both._parts = self._parts + other._parts
        return both

    def matches(
        self,
        R: Resistance,
        X: Reactance,
        B: Susceptance,
        G: Conductance,
        *,
        circuits: int | Iterable[int] = 1,
        length: Length | None = None,
        distance: Length | None = None,
        within: float | None = None,
        limit: int | None = None,
    ) -> tuple[Match, ...]:
        """As :func:`~openline.matching.matches`, among these candidates."""
        target, counts = _asked(R, X, B, G, circuits, length, distance, within, limit)
        return _fitted(self._parts, target, circuits=counts, within=within, limit=limit)


def _asked(
    R: Resistance,
    X: Reactance,
    B: Susceptance,
    G: Conductance,
    circuits: int | Iterable[int],
    length: Length | None,
    distance: Length | None,
    within: float | None,
    limit: int | None,
) -> tuple["_Target", list[int]]:
    """A search's target and its distinct circuit counts, once its values are checked."""
    if R.si <= 0 or X.si <= 0 or B.si <= 0 or G.si < 0:
        raise ValueError("matches needs positive R, X and B, and G of zero or more")
    if (length is not None and length.si <= 0) or (distance is not None and distance.si <= 0):
        raise ValueError("matches needs a positive length and distance")
    if within is not None and not within > 0:
        raise ValueError("matches needs a positive within")
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 1):
        raise ValueError("matches needs a positive integer limit")
    counts = tuple(circuits) if isinstance(circuits, Iterable) else (circuits,)
    if not counts or any(isinstance(n, bool) or not isinstance(n, int) or n < 1 for n in counts):
        raise ValueError("circuits must contain one or more positive integers")
    target = _Target.from_pi(complex(R.si, X.si), complex(G.si, B.si), length, distance)
    return target, sorted(set(counts))


class _Index:
    """Searchable electrical rows and their corresponding physical catalog rows."""

    def __init__(self, catalog: Catalog) -> None:
        self.voltage = catalog.voltage
        self.tables = catalog.tables
        self.ends = np.cumsum([len(table.way) for table in self.tables], dtype=np.intp)
        key, gamma = catalog.key, catalog.gamma
        valid = np.isfinite(key) & (key != 0) & np.isfinite(gamma) & (gamma != 0)
        self.catalog_rows: Ints | None = None
        if not valid.all():
            self.catalog_rows = np.flatnonzero(valid)
            key, gamma = key[self.catalog_rows], gamma[self.catalog_rows]
        self.key = key
        self.gamma = gamma
        # Each complex128 is already a pair of float64 coordinates for the tree.
        points = np.ascontiguousarray(key).view(np.float64).reshape(-1, 2)
        self.tree = KDTree(points)

    def candidates(
        self, target: "_Target", within: float | None, limit: int | None
    ) -> slice | Ints:
        """Search rows inside the target's key radius, in catalog order."""
        if within is None and limit is None:
            return slice(None)
        key = target.key
        if not math.isfinite(abs(key)):
            return slice(None)
        point = (key.real, key.imag)
        if within is None:
            assert limit is not None
            # Nearby keys can give different errors at the projected or minimum length.
            sample = max(512, 2 * limit)
            if sample >= len(self.key):
                return slice(None)
            # The kth admissible sample error is an upper bound on the kth catalog error.
            distances, nearest = self.tree.query(point, k=sample)
            rows = nearest[np.isfinite(distances)]
            _, errors = target.score(self.key[rows], self.gamma[rows])
            valid = errors[np.isfinite(errors)]
            if len(valid) < limit:
                return slice(None)
            within = float(np.partition(valid, limit - 1)[limit - 1])
        radius = target.radius(within)
        if not math.isfinite(radius):
            return slice(None)
        try:
            neighbors = self.tree.query_ball_point(point, radius, return_sorted=True)
        except ValueError:
            # SciPy's squared Euclidean distances can overflow even for finite coordinates.
            return slice(None)
        return np.asarray(neighbors, dtype=np.intp)

    def fitted(self, row: int) -> tuple[Line, str]:
        """A row's line, and the name of the circuit fitted."""
        if self.catalog_rows is not None:
            row = int(self.catalog_rows[row])
        table = int(np.searchsorted(self.ends, row, side="right"))
        start = int(self.ends[table - 1]) if table else 0
        return self.tables[table].fitted(row - start, voltage=self.voltage)


@lru_cache(maxsize=4)
def _index(
    voltage: Voltage,
    chosen: tuple[Structure[Any], ...] | None,
    strung: tuple[Conductor, ...] | None,
    strings: tuple[InsulatorString, ...] | None,
    yokes: tuple[Yoke, ...] | None,
    temperature: Temperature,
    frequency: Frequency,
) -> _Index:
    """The search index for this catalog selection, loaded from disk when available."""
    given = (chosen, strung, strings, yokes, temperature, frequency)
    if given == (None, None, None, None, TEMPERATURE, FREQUENCY):
        from openline.matching.storage import read

        stored = read(voltage)
        if stored is not None:
            return _Index(stored)
    return _Index(_candidates.build(voltage, *given))


class _Target(NamedTuple):
    """The equivalent pi to fit and its length constraints."""

    series: complex
    shunt: complex
    length: Length | None
    distance: Length | None
    theta: complex | None

    @classmethod
    def from_pi(
        cls, series: complex, shunt: complex, length: Length | None, distance: Length | None
    ) -> "_Target":
        # ZY is invariant across parallel circuit counts.
        theta = cmath.acosh(1 + series * shunt / 2) if length is None else None
        return cls(series, shunt, length, distance, theta)

    @property
    def key(self) -> complex:
        """Squared characteristic admittance: Y/Z + (Y/2)² equals y/z at every length."""
        return self.shunt / self.series + (self.shunt / 2) * (self.shunt / 2)

    def radius(self, error: float) -> float:
        """Upper bound on the key distance of any fit within the relative pi error."""
        if error >= 1:
            return math.inf
        ratio = abs(self.shunt / self.series)
        square = abs((self.shunt / 2) * (self.shunt / 2))
        # |ΔZ| ≤ e|Z| and |ΔY| ≤ e|Y| bound the changes in Y/Z and (Y/2)² separately.
        radius = ratio * (2 * error / (1 - error)) + square * error * (2 + error)
        scale = ratio + square + radius
        center = self.key
        eps = np.finfo(float).eps
        if not math.isfinite(scale) or abs(center) <= math.sqrt(eps) * scale:
            return math.inf
        # Allow for rounding of both terms before cancellation, including at the circle's edge.
        return math.nextafter(radius + 128 * eps * scale, math.inf)

    def score(self, key: Complexes, gamma: Complexes) -> tuple[Floats, Floats]:
        """Each row's route length and exact pi error, NaN for an inadmissible fit."""
        with np.errstate(all="ignore"):
            if self.length is None:
                assert self.theta is not None
                meters = (self.theta / gamma).real
                if self.distance is not None:
                    meters = np.maximum(meters, self.distance.si)
            else:
                meters = np.full(len(key), self.length.si)
            series, shunt = _pi(key, gamma, meters)
            error = np.maximum.reduce(
                (
                    np.abs(series.real / self.series.real - 1),
                    np.abs(series.imag / self.series.imag - 1),
                    np.abs(shunt - self.shunt) / abs(self.shunt),
                )
            )
        valid = (meters > 0) & np.isfinite(meters) & np.isfinite(error)
        return meters, np.where(valid, error, np.nan)


def _ranked(errors: Floats, within: float, limit: int | None) -> Ints:
    """Sort the qualifying rows by error, retaining catalog order for ties at the cutoff."""
    rows = np.flatnonzero(errors <= within)
    if limit is not None and len(rows) > limit:
        values = errors[rows]
        cutoff = np.partition(values, limit - 1)[limit - 1]
        better = rows[values < cutoff]
        tied = rows[values == cutoff][: limit - len(better)]
        rows = np.concatenate((better, tied))
    return rows[np.argsort(errors[rows], kind="stable")]


def _fitted(
    parts: Sequence[_Index],
    target: _Target,
    *,
    circuits: Sequence[int] = (1,),
    within: float | None = None,
    limit: int | None = None,
) -> tuple[Match, ...]:
    """Screen on squared characteristic admittance, score the pi, then build the winning lines."""
    if (
        target.length is not None
        and target.distance is not None
        and target.length < target.distance
    ):
        return ()
    ceiling = math.inf if within is None else within
    groups = []
    for count in circuits:
        single = target._replace(series=target.series * count, shunt=target.shunt / count)
        for part, index in enumerate(parts):
            candidates = index.candidates(single, within, limit)
            meters, errors = single.score(index.key[candidates], index.gamma[candidates])
            order = _ranked(errors, ceiling, limit)
            rows = order if isinstance(candidates, slice) else candidates[order]
            placed = repeat((count, part), len(order))
            groups.append(zip(errors[order], placed, rows, meters[order], strict=True))
    found = []
    for error, (count, part), row, length in merge(*groups):
        line, circuit = parts[part].fitted(int(row))
        found.append(
            Match(
                line=line,
                circuit=circuit,
                circuits=count,
                length=m(float(length)),
                error=float(error),
            )
        )
        if len(found) == limit:
            break
    return tuple(found)


def _pi(key: Complexes, gamma: Complexes, length: Floats) -> tuple[Complexes, Complexes]:
    """Series impedance and total shunt admittance at the given route length."""
    yc: Complexes = np.sqrt(key)
    angle = gamma * length
    series: Complexes = np.sinh(angle) / yc
    shunt: Complexes = 2 * yc * np.tanh(angle / 2)
    return series, shunt
