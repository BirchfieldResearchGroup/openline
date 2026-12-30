"""Physical transmission-line candidates and their catalog rows."""

import math
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import replace
from functools import cache, lru_cache
from itertools import product
from typing import Any, NamedTuple

import numpy as np
from numpy.typing import NDArray

from openline import catalog, mechanical
from openline.catalog.conductors.astm import a475_hs
from openline.conductors import AAAC, AAC, AACSR, ACAR, ACSR, ACSS, Conductor
from openline.electrical import layout
from openline.electrical.batch import solve_batch
from openline.electrical.results import sequence_diagonal
from openline.electrical.series import internal_impedance
from openline.environment import Earth
from openline.hardware import InsulatorString, Yoke, bundled
from openline.limits.nesc import FINAL_UNLOADED, GROUND
from openline.lines import Circuit, Line, Phase, Shield, Strung
from openline.records import Missing
from openline.structures import Pole, Structure
from openline.structures.geometry import Point, TransversePoint
from openline.structures.supports import Support
from openline.units import (
    Frequency,
    Length,
    Temperature,
    Voltage,
    celsius,
    hz,
    kv,
    m,
    ohm_m,
    ohm_per_m,
)

type Floats = NDArray[np.float64]
type Ints = NDArray[np.intp]
type Complexes = NDArray[np.complex128]
type Held = tuple[Support, InsulatorString | None, Yoke | None]
"""A phase support, and the string and yoke a line holds its conductors with there."""
type Hung = tuple[tuple[Held, ...], ...]
"""Each circuit's phases as one line on a structure holds them."""

FREQUENCY = hz(60)
# Educated guess: midway between the 25 °C and 75 °C that conductor listings report AC
# resistance at (Prysmian, TransPowr ACSR Bare Overhead Conductor).
TEMPERATURE = celsius(50)
# Educated guess: the ruling span of an example. USBR Transmission Line Design Manual, p. 34:
# "Assume 213.4-m (700-ft) ruling span".
SPAN = m(213.4)
# A guess with no document behind it: the earth under a line whose route is not known.
EARTH = Earth(resistivity=ohm_m(100), relative_permittivity=10)
# Families strung as phase conductors; ACS, CCS and steel strand are shield and guy wire.
PHASES = (AAC, AAAC, ACAR, ACSR, AACSR, ACSS)

_ENTRIES = 2**20  # matrix entries evaluated together, 16 MB a complex matrix
# Matching keeps 20 bits of each value's significand, a relative 4.8e-7: far finer than the
# catalog's dimensions, its guessed span and earth, or a case file's printed values.
_BITS = 20
# A height the line sets is rounded up to 2**-12 m, a quarter millimeter: it keeps its clearance.
_STEP = 2.0**-12


def _kept(values: Complexes) -> Complexes:
    """``values`` rounded to the nearest ``_BITS`` bits of significand, each part alike."""
    bits = np.ascontiguousarray(values).view(np.uint64)
    drop = np.uint64(52 - _BITS)
    half = np.uint64(1) << (drop - np.uint64(1))
    kept: Complexes = ((bits + half) >> drop << drop).view(np.complex128)
    return kept


class _Wires(NamedTuple):
    """Conductors a line can be strung with, and what a line calculation takes of each."""

    conductors: tuple[Conductor, ...]
    """The conductors."""
    strung: tuple[Strung, ...]
    """How each is strung."""
    radius: Floats
    """Each one's radius, in meters."""
    internal: Complexes
    """Each one's internal impedance, in Ω/m."""
    mean: Floats
    """Each one's sag averaged along the span, in meters."""
    middle: Floats
    """Each one's sag at midspan, in meters."""
    clear: Floats
    """Each one's sag at midspan at the ground clearance's temperature, in meters."""


class _Table(NamedTuple):
    """Candidate lines on one structure and their positive-sequence values, a row each. A row's
    line is built when it is asked for (``line``)."""

    structure: Structure[Any]
    """The original structure, whose reference installation supports the line."""
    voltage_class: Voltage
    """Equipment class used to build these physical rows."""
    shields: tuple[Shield, ...]
    """Its shield wires."""
    ways: tuple[Hung, ...]
    """Each way its lines are held."""
    conductors: tuple[Conductor, ...]
    """The conductors its lines are strung with."""
    strung: tuple[Strung, ...]
    """The stringing condition of each conductor."""
    way: Ints
    """Each row's way."""
    circuit: Ints
    """Each row's circuit, by its place among the circuits its way strings."""
    conductor: Ints
    """Each row's conductor."""
    height: Floats
    """Each row's datum height, in meters."""
    key: Complexes
    """Squared characteristic admittance of each row's circuit, in S²."""
    gamma: Complexes
    """Propagation constant of each row's circuit, in 1/m."""

    def line(self, row: int, *, voltage: Voltage | None = None) -> Line:
        """Build a row at the requested operating voltage, nominal by default."""
        stand = self.structure.reference_installation
        k, meters = int(self.conductor[row]), float(self.height[row])
        listed = (h for h in stand.datum.heights if h.si == meters)
        return Line(
            structure=stand,
            height=next(listed, m(meters)),
            span=SPAN,
            circuits=_circuits(
                stand,
                self.ways[int(self.way[row])],
                self.conductors[k],
                self.strung[k],
                self.voltage_class,
                voltage=voltage,
            ),
            shields=self.shields,
            earth=EARTH,
        )

    def fitted(self, row: int, *, voltage: Voltage | None = None) -> tuple[Line, str]:
        """A row's line, and the name of the circuit fitted."""
        line = self.line(row, voltage=voltage)
        return line, line.circuit_names[int(self.circuit[row])]


class Catalog(NamedTuple):
    """Physical tables in catalog order and their contiguous electrical columns."""

    voltage: Voltage
    """Requested operating voltage, applied when materializing a match."""
    tables: tuple[_Table, ...]
    key: Complexes
    gamma: Complexes

    @classmethod
    def from_tables(cls, voltage: Voltage, tables: Sequence[_Table]) -> "Catalog":
        return cls(
            voltage,
            tuple(tables),
            np.concatenate([table.key for table in tables]),
            np.concatenate([table.gamma for table in tables]),
        )


def by_voltage() -> dict[Voltage, list[Structure[Any]]]:
    """Structures at each catalog rating, in ascending voltage and catalog order."""
    groups: dict[Voltage, list[Structure[Any]]] = {}
    for structure in catalog.of(Structure):
        for voltage in structure.voltages:
            groups.setdefault(voltage, []).append(structure)
    return dict(sorted(groups.items()))


def build(
    voltage: Voltage,
    chosen: tuple[Structure[Any], ...] | None = None,
    strung: tuple[Conductor, ...] | None = None,
    strings: tuple[InsulatorString, ...] | None = None,
    yokes: tuple[Yoke, ...] | None = None,
    temperature: Temperature = TEMPERATURE,
    frequency: Frequency = FREQUENCY,
) -> Catalog:
    """The selected voltage class and its candidate tables. Without explicit structures,
    try each catalog class at or above the operating voltage until one can carry a line.
    An explicit structure takes the lowest class it lists at or above that voltage, or else
    the voltage. Structures alike in supports, datum, circuit voltages and class are tabulated
    once."""
    strung = _phase_conductors() if strung is None else strung
    yokes = catalog.of(Yoke) if yokes is None else yokes
    reasons: dict[str, list[str]] = {}
    if chosen is None:
        groups = [[(at, s) for s in stands] for at, stands in by_voltage().items() if at >= voltage]
    else:
        groups = [
            [(min((v for v in s.voltages if v >= voltage), default=voltage), s) for s in chosen]
        ]
    for group in groups:
        found: list[_Table] = []
        seen = set()
        for at, structure in group:
            try:
                stand = _stand(structure)
                if (stand.supports, stand.datum, stand.circuit_voltages, at) in seen:
                    continue
                seen.add((stand.supports, stand.datum, stand.circuit_voltages, at))
                settings = _settings(stand, voltage)
                lines = strung_circuits(stand, at)
                tried = _strings(at) if strings is None else strings
                table = _table(
                    stand, *settings, strung, tried, yokes, temperature, frequency, lines, at
                )
                found.append(table._replace(structure=structure))
            except Missing as reason:
                reasons.setdefault(str(reason), []).append(structure.name)
                continue
            if not len(found[-1].way):
                reasons.setdefault("its wires reach the earth", []).append(structure.name)
        if any(len(table.way) for table in found):
            return Catalog.from_tables(voltage, found)
    why = "; ".join(f"{why} ({', '.join(names)})" for why, names in reasons.items())
    raise Missing(f"no structure can carry a line at {voltage}: {why or 'none is rated for it'}")


@cache
def _strings(voltage: Voltage) -> tuple[InsulatorString, ...]:
    """Every catalog insulator string of a voltage class."""
    return tuple(each for each in catalog.of(InsulatorString) if each.voltage == voltage)


@lru_cache(maxsize=4096)
def _table(
    structure: Structure[Any],
    shield: Conductor | None,
    clearance: Length | None,
    strung: tuple[Conductor, ...],
    strings: tuple[InsulatorString, ...],
    yokes: tuple[Yoke, ...],
    temperature: Temperature,
    frequency: Frequency,
    circuits: tuple[int, ...],
    voltage_class: Voltage,
) -> _Table:
    """Candidates on one structure, for each of the conductors ``strung`` on each way its
    ``strings`` and ``yokes`` hold its ``circuits`` (``held_with``), and each of those
    circuits with distinct wire geometry."""
    wires = _wires(strung, temperature, frequency)
    ways = held_with(structure, strings, yokes, circuits)
    return _entries(
        structure, shield, clearance, wires, ways, temperature, frequency, voltage_class
    )


def _settings(
    structure: Structure[Any], voltage: Voltage
) -> tuple[Conductor | None, Length | None]:
    """A line voltage's shield wire on a structure, none where it holds none, and its ground
    clearance where the structure lists no height."""
    shield = _shield_wire(voltage) if structure.shields else None
    return shield, None if structure.datum.heights else GROUND.at(voltage)


@cache
def _phase_conductors() -> tuple[Conductor, ...]:
    """Every catalog conductor of a phase-conductor family."""
    return tuple(found for family in PHASES for found in catalog.of(family))


def strung_circuits(structure: Structure[Any], voltage: Voltage) -> tuple[int, ...]:
    """Indices of the circuits to string together at the selected voltage class."""
    circuits = structure.circuits
    if not structure.circuit_voltages:
        return tuple(range(len(circuits)))
    rated = tuple(
        i for i, supports in enumerate(circuits) if voltage in structure.rated(supports[0].circuit)
    )
    if not rated:
        raise Missing(f"no circuit is rated for {voltage}")
    return rated


def _distinct(structure: Structure[Any], hung: Hung) -> tuple[int, ...]:
    """Circuit indices to fit for this arrangement, counting mirror images once."""
    every = tuple(range(len(hung)))
    if len(hung) < 2:
        return every
    # A way uses one bundle throughout. It mirrors itself at multiples of half its angular pitch.
    yoke = hung[0][0][2]
    if yoke is not None and math.remainder(yoke.bundle.rotation.si, math.pi / yoke.bundle.count):
        return every
    if _laid(structure.shields, mirrored=False) != _laid(structure.shields, mirrored=True):
        return every
    circuits = [tuple(s for s, _, _ in circuit) for circuit in hung]
    layouts = [_laid(circuit, mirrored=False) for circuit in circuits]
    images = [_laid(circuit, mirrored=True) for circuit in circuits]
    if Counter(layouts) != Counter(images):
        return every
    return tuple(i for i, image in enumerate(images) if image not in layouts[:i])


def _laid(supports: Iterable[Support], *, mirrored: bool) -> frozenset[tuple[object, ...]]:
    """Where ``supports`` hold their wires and how, whatever their circuits, or where their
    mirror images across the centerline would."""

    def side(point: Point | TransversePoint) -> Point | TransversePoint:
        return replace(point, across=-point.across) if mirrored else point

    return frozenset(
        (s.wire, s.hold, s.seat, side(s.point), frozenset(map(side, s.mounts))) for s in supports
    )


def held_with(
    structure: Structure[Any],
    strings: Iterable[InsulatorString],
    yokes: Iterable[Yoke],
    circuits: Sequence[int] | None = None,
) -> tuple[Hung, ...]:
    """Each way a line on ``structure`` holds its ``circuits``, by their place among its
    circuits, every one by default, with ``strings`` and ``yokes``: each string that fits every
    support its phases hang from, or none where none hangs, at each support it fits; with each
    of the ``bundled`` ways. Raises ``Missing`` where no string fits the supports that need
    one."""
    every = structure.circuits
    chosen = [every[i] for i in (range(len(every)) if circuits is None else circuits)]
    phases = [support for supports in chosen for support in supports]
    hanging = [support for support in phases if support.hangs or support.seat is not None]
    options: list[InsulatorString | None] = [None]
    if hanging:
        options = [s for s in strings if all(s.fits(at) for at in hanging)]
        if not options:
            raise Missing("no insulator string given suits its supports")
    ways = []
    for string, by_phase in product(options, bundled(phases, yokes)):
        at = dict(zip(phases, by_phase, strict=True))
        ways.append(
            tuple(
                tuple(
                    (support, string if string and string.fits(support) else None, at[support])
                    for support in supports
                )
                for supports in chosen
            )
        )
    if not ways:
        raise Missing("no compatible yokes")
    return tuple(ways)


@lru_cache(maxsize=64)
def _wires(given: tuple[Conductor, ...], temperature: Temperature, frequency: Frequency) -> _Wires:
    """The conductors given that a line can be strung with, and their values at
    ``temperature`` and ``frequency``."""
    kept = [
        (each, found) for each in given if (found := _strung_values(each, temperature, frequency))
    ]
    return _Wires(
        conductors=tuple(each for each, _ in kept),
        strung=tuple(found[0] for _, found in kept),
        radius=np.array([each.diameter.si / 2 for each, _ in kept]),
        internal=np.array([found[1] for _, found in kept], dtype=complex),
        mean=np.array([found[2] for _, found in kept], dtype=float),
        middle=np.array([found[3] for _, found in kept], dtype=float),
        clear=np.array([found[4] for _, found in kept], dtype=float),
    )


@lru_cache(maxsize=8192)
def _strung_values(
    conductor: Conductor, temperature: Temperature, frequency: Frequency
) -> tuple[Strung, complex, float, float, float] | None:
    """Stringing, internal impedance, mean sag and midspan sag at the two temperatures."""
    # Where a design leaves the core grade open, use the first grade its standard lists.
    core = conductor.grades[0] if conductor.grades else None
    try:
        strung = mechanical.strung(conductor, FINAL_UNLOADED, span=SPAN, core=core)
        impedance = internal_impedance(conductor, temperature=temperature, frequency=frequency)
        mean = layout.mean_sag(conductor, strung, span=SPAN, temperature=temperature)
        middle = mechanical.sag(conductor, strung, span=SPAN, temperature=temperature)
        clear = mechanical.sag(conductor, strung, span=SPAN, temperature=GROUND.temperature)
    except ValueError:  # missing conductor data or a span too long for the tension limit
        return None
    return strung, impedance.to(ohm_per_m), mean, middle.si, clear.si


def _entries(
    structure: Structure[Any],
    wire: Conductor | None,
    clearance: Length | None,
    phase: _Wires,
    ways: tuple[Hung, ...],
    temperature: Temperature,
    frequency: Frequency,
    voltage_class: Voltage,
    blocks: tuple[int, ...] | None = None,
) -> _Table:
    """Candidates on one structure, for each conductor given on each of the ``ways`` it is
    held, with ``wire`` its shield wire, at each height the structure lists or else at the
    height that keeps ``clearance``. Fit the requested circuit indices, or each distinct
    circuit by default. A candidate whose wires would reach the earth is left out."""
    shield = None if wire is None else _wires((wire,), temperature, frequency)
    shields = (
        ()
        if shield is None
        else Shield.each(shield.conductors[0], at=structure.shields, strung=shield.strung[0])
    )
    count = len(phase.conductors)
    every = np.arange(count)
    way: list[Ints] = [np.zeros(0, dtype=np.intp)]
    circuit: list[Ints] = [np.zeros(0, dtype=np.intp)]
    conductor: list[Ints] = [np.zeros(0, dtype=np.intp)]
    height: list[Floats] = [np.zeros(0)]
    z, y = [np.zeros(0, dtype=complex)], [np.zeros(0, dtype=complex)]
    for index, hung in enumerate(ways if count else ()):
        circuits = _circuits(structure, hung, phase.conductors[0], phase.strung[0], voltage_class)
        fitted = _distinct(structure, hung) if blocks is None else blocks
        if clearance is None:
            lifts = [np.full(count, height.si) for height in structure.datum.heights]
        else:
            lowest = min(at.height.si for c in circuits for p in c.phases for at in p.held)
            lifts = [np.ceil((clearance.si + phase.clear - lowest) / _STEP) * _STEP]
        for lift in lifts:
            listed = (h for h in structure.datum.heights if h.si == lift[0])
            first = Line(
                structure=structure,
                height=next(listed, m(float(lift[0]))),
                span=SPAN,
                circuits=circuits,
                shields=shields,
                earth=EARTH,
            )
            dry, zs, ys = _values(first, lift, phase, shield, frequency, fitted)
            kept = int(dry.sum())
            for column, block in enumerate(fitted):
                way.append(np.full(kept, index, dtype=np.intp))
                circuit.append(np.full(kept, block, dtype=np.intp))
                conductor.append(every[dry])
                height.append(lift[dry])
                z.append(zs[:, column])
                y.append(ys[:, column])
    series, shunt = np.concatenate(z), np.concatenate(y)
    with np.errstate(all="ignore"):
        key = _kept(shunt / series)
        gamma = _kept(np.sqrt(series * shunt))
    return _Table(
        structure,
        voltage_class,
        shields,
        ways,
        phase.conductors,
        phase.strung,
        np.concatenate(way),
        np.concatenate(circuit),
        np.concatenate(conductor),
        np.concatenate(height),
        key,
        gamma,
    )


def _values(
    first: Line,
    lift: Floats,
    phase: _Wires,
    shield: _Wires | None,
    frequency: Frequency,
    blocks: tuple[int, ...] = (0,),
) -> tuple[NDArray[np.bool_], Complexes, Complexes]:
    """Which conductors stay clear of the earth on a structure, and their lines' positive-
    sequence impedance and admittance (``solve_batch``) in each of the
    circuits ``blocks`` names, a column each.

    ``first`` is the first conductor's line; ``lift`` is each line's datum height."""
    wires = layout.attached(first)
    phased = np.array([wire.phase >= 0 for wire in wires])
    held = np.array([wire.height for wire in wires]) - first.height.si
    dry = layout.clear_above_earth(held[phased].min() + lift, phase.middle, phase.radius)
    if shield is not None:
        dry &= layout.clear_above_earth(
            held[~phased].min() + lift, shield.middle[:1], shield.radius[:1]
        )
    # The shield wire's values, which no wire takes on a structure without one.
    grounded = shield if shield is not None else phase

    rows = np.flatnonzero(dry)
    z, y = (np.empty((len(rows), len(blocks)), dtype=complex) for _ in range(2))
    together = max(1, _ENTRIES // len(wires) ** 2)  # lines a chunk: its matrices' size bound
    for start in range(0, len(rows), together):
        some = rows[start : start + together]
        at = layout.Geometry.from_wires(
            wires,
            base=first.height.si,
            sets=phased.astype(np.intp),
            datum=lift[some],
            sags=np.column_stack((np.full(len(some), grounded.mean[0]), phase.mean[some])),
            radii=np.where(phased, phase.radius[some, None], grounded.radius[0]),
        )
        own = np.where(phased, phase.internal[some, None], grounded.internal[0])
        series, shunt = solve_batch(at, own, earth=EARTH, frequency=frequency)
        for column, block in enumerate(blocks):
            phases = slice(3 * block, 3 * block + 3)
            z[start : start + together, column] = sequence_diagonal(series[:, phases, phases], 1)
            y[start : start + together, column] = sequence_diagonal(shunt[:, phases, phases], 1)
    return dry, z, y


def _circuits(
    structure: Structure[Any],
    hung: Hung,
    conductor: Conductor,
    strung: Strung,
    voltage_class: Voltage,
    *,
    voltage: Voltage | None = None,
) -> tuple[Circuit, ...]:
    """Each circuit, its phases strung alike and held as ``hung`` gives, named by its number on
    a structure of more than one."""
    numbered = len(structure.circuits) > 1
    return tuple(
        Circuit(
            voltage=voltage or voltage_class,
            voltage_class=voltage_class,
            name=str(circuit[0][0].circuit) if numbered else None,
            phases=tuple(
                Phase(
                    conductor=conductor,
                    supports=(support,),
                    strung=strung,
                    insulator=string,
                    yoke=yoke,
                )
                for support, string, yoke in circuit
            ),
        )
        for circuit in hung
    )


def _stand(structure: Structure[Any]) -> Structure[Any]:
    """The structure a line hangs on: a davit pole on its reference pole. Raises ``Missing``
    with the reason when no line fits on it."""
    stand = structure.reference_installation
    if isinstance(stand, Pole) and stand.unlocated:
        raise Missing("its davits' pole is left to the line (Pole.fitted)")
    try:
        circuits = stand.circuits
    except Missing:
        raise Missing("circuits not settled by the drawing") from None
    if not stand.phases:
        raise Missing("no phase positions entered")
    if any(len(circuit) != 3 for circuit in circuits):
        raise Missing("no three-phase circuit")
    return stand


# USBR Transmission Line Design Manual, p. 108: "On transmission lines for voltages up to and
# including 161 kV, 10-mm (3/8-in), 7-wire, high-strength galvanized steel strand is used for
# overhead ground wires. On 230 kV and above lines, 13-mm (1/2-in), 7-wire, high-strength
# galvanized steel strand overhead ground wires are used." Educated guess: between 161 kV and
# 230 kV, which it does not name, the smaller strand.
def _shield_wire(voltage: Voltage) -> Conductor:
    """The shield wire for a line voltage."""
    return a475_hs.IN_3_8 if voltage < kv(230) else a475_hs.IN_1_2
