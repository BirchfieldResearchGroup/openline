"""Structures in the documentation: a family's catalog table, by voltage, and a structure's
specification: where it holds its wires, the parts its family has, and its elevations, with the
catalog's hardware a line hangs there."""

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from itertools import combinations
from typing import Any

from openline import catalog
from openline.drawing import _elevation
from openline.hardware import InsulatorString, Yoke, bundled
from openline.structures import Datum, Frame, Pole, Structure, Tower
from openline.structures.geometry import Face, Point, TransversePoint, apart
from openline.structures.members import Bar, Beam, Davit, Role, Truss
from openline.structures.panels import Part
from openline.structures.schedule import Schedule
from openline.structures.sections import Rectangle
from openline.structures.supports import Support
from openline.units import Length, degrees, ft, inch, kg, kv, m, mm

from ..figures import elevation
from ..figures.elevation import Strings, Yokes
from . import Block, Choice, Figure, Grid, Header, Sheet, family_name, hardware

NONE = "\u2014"


@dataclass(frozen=True, slots=True)
class StructureFigure:
    """A structure's elevations, drawn from its catalog parts and points."""

    record: Structure[Any]

    @property
    def heading(self) -> str:
        """A tower's whole elevation; of a frame or pole, what stands above the ground, whose
        depth in it the line sets."""
        if isinstance(self.record, Pole) and any(
            isinstance(a, Davit) for a in self.record.crossarms
        ):
            return "Upper structure (schematic)"
        if isinstance(self.record, Frame) and not (self.record.poles or self.record.crossarms):
            return "Wire layout"
        return "Elevation" if isinstance(self.record, Tower) else "Upper structure"

    @property
    def dimensioned(self) -> bool:
        return _elevation.plan(self.record).dimensioned

    def svg(self, *, interactive: bool, occurrence: str) -> str:
        return elevation.draw(
            _elevation.plan(self.record),
            interactive=interactive,
            occurrence=occurrence,
            options=elevation.options(
                self.record, string_choices(self.record), bundle_choices(self.record)
            ),
        )


def figures(record: Structure[Any]) -> tuple[Figure, ...]:
    """Its elevations, where its parts or points draw one."""
    record = record.reference_installation
    return (StructureFigure(record),) if _elevation.plan(record).views else ()


def suits(structure: Structure[Any], support: Support, string: InsulatorString) -> bool:
    """Whether a string fits a support and is made for a voltage its circuit is drawn for."""
    return string.fits(support) and string.voltage in structure.rated(support.circuit)


@cache
def _strings() -> tuple[InsulatorString, ...]:
    return catalog.of(InsulatorString)


def offered(structure: Structure[Any]) -> tuple[InsulatorString, ...]:
    """The catalog's strings that fit one of its phase supports, made for a voltage it is drawn
    for there."""
    return tuple(
        string
        for string in _strings()
        if any(suits(structure, support, string) for support in structure.phases)
    )


def strung(
    structure: Structure[Any], chosen: InsulatorString, others: Sequence[InsulatorString]
) -> Strings:
    """A string at each phase support: ``chosen`` where it suits it, or else the first of
    ``others`` that does; none where none does."""
    return tuple(
        chosen
        if suits(structure, support, chosen)
        else next((s for s in others if suits(structure, support, s)), None)
        for support in structure.phases
    )


def string_choices(structure: Structure[Any]) -> list[tuple[Choice, Strings]]:
    """Each string the catalog offers it, with the strings it is drawn with at each support."""
    others = offered(structure)
    return [
        (choice, strung(structure, string, others)) for choice, string in hardware.choices(others)
    ]


def bundle_choices(structure: Structure[Any]) -> list[tuple[Choice, Yokes]]:
    """Each way the catalog's yokes hold its phases' bundles, as ``matching.matches`` tries
    them (``bundled``). A fixed two-pin seat requires a matching yoke."""
    found = []
    for i, yokes in enumerate(bundled(structure.phases, catalog.of(Yoke)), start=1):
        first = next((yoke for yoke in yokes if yoke is not None), None)
        label = "1 conductor" if first is None else str(first.bundle)
        found.append((Choice(hardware.BUNDLE, f"bundle-{i}", label), yokes))
    return found


def meters(length: Length) -> str:
    return format(length.to(m), ".4g")


def millimeters(length: Length) -> str:
    return format(length.to(mm), ".4g")


def datum(given: Datum) -> str:
    """What a datum is, from its class: ``Lowest crossarm``."""
    return re.sub(r"(?<!^)(?=[A-Z])", " ", type(given).__name__).capitalize()


def heights(given: Datum) -> str:
    return ", ".join(meters(height) for height in given.heights) or NONE


def voltages(structure: Structure[Any]) -> str:
    return ", ".join(format(v.to(kv), "g") for v in sorted(structure.voltages)) or NONE


def holds(supports: Sequence[Support]) -> str:
    return ", ".join(dict.fromkeys(str(s.hold) for s in supports)) or NONE


def material(structure: Structure[Any]) -> str:
    """What a frame's or pole's poles are made of; a tower names none."""
    return structure.material.name if isinstance(structure, Frame | Pole) else NONE


def grids(listed: Sequence[tuple[str, Structure[Any]]]) -> list[Grid]:
    """A family's structures by lowest listed voltage, then name; unrated entries come last."""
    records = sorted(
        listed,
        key=lambda item: (
            min((v.si for v in item[1].voltages), default=float("inf")),
            item[1].name,
        ),
    )
    poled = any(isinstance(value, Frame | Pole) for _, value in records)
    headers: list[Header] = [
        ("Name", ""),
        ("Voltage", kv.symbol),
        *([("Material", "")] if poled else []),
        ("Phases", ""),
        ("Shield wires", ""),
        ("Phase hold", ""),
    ]
    rows = []
    for name, value in records:
        installed = value.reference_installation
        phases = max(len(installed.phases), len(installed.jumpers))
        cells = [
            value.name,
            voltages(value),
            *([material(value)] if poled else []),
            str(phases) if phases else NONE,
            str(len(value.shields)) if value.supports else NONE,
            holds((*installed.phases, *installed.jumpers)),
        ]
        rows.append((name, cells))
    shift = int(poled)
    return [Grid(headers, rows, frozenset({1, 2 + shift, 3 + shift}))]


def point(at: Point | TransversePoint, face: Face | None = None) -> list[str]:
    """Across, along, where it is known, and up, in meters."""
    across = NONE if face is Face.LONGITUDINAL else meters(at.across)
    along = meters(at.along) if isinstance(at, Point) and face is not Face.TRANSVERSE else NONE
    return [across, along, meters(at.height)]


def section(given: Rectangle) -> str:
    """A section's sides, in millimetres."""
    return f"{millimeters(given.width)} \u00d7 {millimeters(given.depth)}"


def beams(title: str, given: Sequence[Beam[Any] | Bar]) -> Block:
    """Crossarm or brace endpoints and the beam sections specified in the drawing."""
    headers: list[Header] = [
        ("Material", ""),
        ("Start", m.symbol),
        ("End", m.symbol),
        ("Section", mm.symbol),
        ("Count", ""),
    ]
    rows = [
        [
            arm.material.name if isinstance(arm, Beam) else NONE,
            ", ".join(point(arm.start, arm.face)),
            ", ".join(point(arm.end, arm.face)),
            section(arm.section) if isinstance(arm, Beam) else NONE,
            str(arm.count) if isinstance(arm, Beam) else NONE,
        ]
        for arm in given
    ]
    return Block(title, headers, rows, frozenset({4}), ())


def davits(given: Sequence[Davit]) -> Block:
    """Arm dimensions from the pole face and the structure datum, in the drawing's units."""
    headers: list[Header] = [
        ("Pole face", ""),
        ("Reach from face", ft.symbol),
        ("Mount height", ft.symbol),
        ("Minimum rise", inch.symbol),
    ]
    rows = [
        [
            "Right" if arm.reach.si > 0 else "Left",
            f"{abs(arm.reach).to(ft):g}",
            f"{arm.height.to(ft):g}",
            f"{arm.minimum_rise.to(inch):g}",
        ]
        for arm in given
    ]
    return Block("Steel davits", headers, rows, frozenset({1, 2, 3}), ())


def ends(
    structure: Structure[Any], strings: Strings
) -> list[tuple[int, Support, Point | TransversePoint]]:
    """Where each phase support holds one conductor with its string, by its place among the
    phase supports; a support a phase hangs from without a string holds none."""
    return [
        (index, support, support.end(string))
        for index, (support, string) in enumerate(zip(structure.phases, strings, strict=True))
        if not (support.hangs and string is None)
    ]


def conductor_positions(structure: Structure[Any]) -> Block | None:
    """Where each phase support holds its conductor, with each string the catalog offers."""
    options = string_choices(structure)
    if not options:
        return None
    circuits = len({s.circuit for s in structure.phases}) > 1
    headers: list[Header] = [
        ("Insulator string", ""),
        *([("Circuit", "")] if circuits else []),
        ("Transverse offset", m.symbol),
        ("Longitudinal offset", m.symbol),
        ("Height above datum", m.symbol),
    ]
    rows, keys, choices = [], [], []
    for choice, strings in options:
        for index, support, end in ends(structure, strings):
            circuit = str(support.circuit) if support.circuit is not None else NONE
            rows.append([choice.label, *([circuit] if circuits else []), *point(end)])
            keys.append(choice.row_key(index))
            choices.append(choice)
    if not rows:
        return None
    first = len(headers) - 3
    return Block(
        "Bundle centers" if all(s.seat for s in structure.phases) else "Conductor positions",
        headers,
        rows,
        frozenset(range(first, len(headers))),
        tuple(keys),
        choices=tuple(choices),
        selection_column=first,
    )


def spacings(structure: Structure[Any]) -> Block | None:
    """The distance between each two phases of a circuit, with each string the catalog offers,
    or else where the structure holds them."""
    options: list[tuple[Choice | None, Strings]] = [
        (choice, strings) for choice, strings in string_choices(structure)
    ] or [(None, tuple(None for _ in structure.phases))]
    selectable = len(options) > 1
    pairs = [
        (choice, s.circuit, a, b)
        for choice, strings in options
        for (_, s, a), (_, t, b) in combinations(ends(structure, strings), 2)
        if s.circuit == t.circuit
    ]
    if not pairs:
        return None
    circuits = len({circuit for _, circuit, _, _ in pairs}) > 1
    spatial = any(isinstance(a, Point) and isinstance(b, Point) for _, _, a, b in pairs)
    rows, choices = [], []
    for choice, circuit, a, b in pairs:
        both = isinstance(a, Point) and isinstance(b, Point)
        rows.append(
            [
                *([choice.label] if choice and selectable else []),
                *([str(circuit) if circuit is not None else NONE] if circuits else []),
                *(f"{meters(p.across)}, {meters(p.height)}" for p in (a, b)),
                meters(m(apart(a.transverse, b.transverse))),
                *([meters(m(apart(a, b))) if both else NONE] if spatial else []),
            ]
        )
        if choice and selectable:
            choices.append(choice)
    title = "Phase spacings"
    if any(s.circuit is None for s in structure.phases):
        title += " (circuits unassigned)"
    headers: list[Header] = [
        *([("Insulator string", "")] if selectable else []),
        *([("Circuit", "")] if circuits else []),
        ("From (across, up)", m.symbol),
        ("To (across, up)", m.symbol),
        ("Transverse spacing", m.symbol),
        *([("Spatial spacing", m.symbol)] if spatial else []),
    ]
    return Block(
        title,
        headers,
        rows,
        frozenset(range(len(headers) - 2 - spatial, len(headers))),
        (),
        choices=tuple(choices),
    )


def angles(schedules: tuple[Schedule, ...]) -> Block:
    """Totals per drawing group, including every physical leg and peak once."""
    groups: dict[str, list[Schedule]] = {}
    for schedule in schedules:
        groups.setdefault(schedule.group, []).append(schedule)
    return Block(
        "Angle schedule",
        [("Group", ""), ("Pieces", ""), ("Cut length", m.symbol), ("Mass", kg.symbol)],
        [
            [
                name,
                str(sum(len(s.pieces) for s in parts)),
                f"{sum(s.cut_length.to(m) for s in parts):.3f}",
                f"{sum(s.mass.to(kg) for s in parts):.2f}",
            ]
            for name, parts in groups.items()
        ],
        frozenset({1, 2, 3}),
        (),
    )


def inventory(tower: Tower[Any]) -> list[Block]:
    """Physical components and their shapes have different totals. Count bolts by joint."""
    blocks = []
    if tower.components:
        parts = Counter(c.group for c in tower.components.values())
        solids = Counter(c.group for c in tower.components.values() for _ in c.shapes)
        blocks.append(
            Block(
                "Component inventory",
                [("Group", ""), ("Components", ""), ("Solids", "")],
                [[name, str(count), str(solids[name])] for name, count in parts.items()],
                frozenset({1, 2}),
                (),
            )
        )
    if tower.connections:
        joints = Counter(c.name for c in tower.connections)
        bolts = Counter(c.name for c in tower.connections for _ in c.bolts)
        blocks.append(
            Block(
                "Physical connections",
                [("Type", ""), ("Joints", ""), ("Bolts", "")],
                [
                    [name.capitalize(), str(count), str(bolts[name])]
                    for name, count in joints.items()
                ],
                frozenset({1, 2}),
                (),
            )
        )
    return blocks


def pins(structure: Structure[Any]) -> Block | None:
    """Upper and lower attachment points of each seated V, in the tower's coordinates."""
    rows = [
        [str(index), *point(mount), *point(pin), meters(length)]
        for index, support in enumerate(structure.phases, 1)
        if support.seat is not None
        for mount, pin, length in zip(support.mounts, support.pins, support.legs, strict=True)
    ]
    if not rows:
        return None
    return Block(
        "V-string pins",
        [
            ("Support", ""),
            *(
                (f"{end} {axis}", m.symbol)
                for end in ("Upper", "Lower")
                for axis in ("across", "along", "height")
            ),
            ("Length", m.symbol),
        ],
        rows,
        frozenset(range(1, 8)),
        (),
    )


def bars(given: tuple[Part, ...]) -> Block | None:
    """One row per trussed part, counting the individual bars in each role."""
    rows: list[list[str]] = []
    counts: Counter[str] = Counter()
    for part in given:
        name = type(part).__name__
        counts[name] += 1
        if not isinstance(part.construction, Truss):
            continue
        roles = Counter(bar.role for bar in part.construction.bars)
        rows.append(
            [
                f"{name} {counts[name]}",
                part.construction.material.name,
                str(roles[Role.CHORD]),
                str(roles[Role.DIAGONAL_BRACE]),
                str(roles[Role.TRANSVERSE_BRACE]),
            ]
        )
    if not rows:
        return None
    headers: list[Header] = [
        ("Part", ""),
        ("Material", ""),
        ("Chord bars", ""),
        ("Diagonal braces", ""),
        ("Transverse braces", ""),
    ]
    return Block("Bars", headers, rows, frozenset({2, 3, 4}), ())


def supports(structure: Structure[Any]) -> Block | None:
    """Where it holds each wire, and how: a row each, selecting its point in the figure."""
    if not structure.supports:
        return None
    headers: list[Header] = [
        ("Wire", ""),
        ("Hold", ""),
        ("Transverse offset", m.symbol),
        ("Longitudinal offset", m.symbol),
        ("Height", m.symbol),
    ]
    rows = [[str(s.wire), str(s.hold), *point(s.point)] for s in structure.supports]
    keys = tuple(str(i) for i in range(len(rows)))
    return Block("Supports", headers, rows, frozenset({2, 3, 4}), keys)


def sheet(structure: Structure[Any]) -> Sheet:
    """A structure's specification: its facts, where it holds its wires, and its family's
    parts, where its drawing gives them."""
    facts = [
        ("Family", family_name(type(structure))),
        *([("Material", material(structure))] if isinstance(structure, Frame | Pole) else []),
        ("Datum", datum(structure.datum)),
        *(
            [("Heights", f"{heights(structure.datum)}\u202f{m.symbol}")]
            if structure.datum.heights
            else []
        ),
        *([("Voltages", f"{voltages(structure)}\u202f{kv.symbol}")] if structure.voltages else []),
        *(
            ("Line angles", f"{a.low.to(degrees):g} to {a.high.to(degrees):g}{degrees.symbol}")
            for a in structure.line_angles
        ),
        *(
            (f"Base at {meters(b.height)}\u202f{m.symbol}", f"{meters(b.width)}\u202f{m.symbol}")
            for b in (structure.bases if isinstance(structure, Tower) else ())
        ),
    ]
    installed = structure.reference_installation
    if isinstance(structure, Pole) and installed is not structure:
        assert structure.reference_pole is not None
        facts.append(("Reference pole", structure.reference_pole.name))
    structure = installed
    if structure.circuit_voltages:
        facts.extend((f"Circuit {i}", str(v)) for i, v in enumerate(structure.circuit_voltages, 1))
    blocks: list[Block] = []
    drawing = _elevation.plan(structure)
    if isinstance(structure, Tower) and drawing.views:
        blocks.append(
            Block(
                "Dimensions",
                [("View", ""), ("Width", m.symbol), ("Height", m.symbol)],
                [
                    [view.name, f"{view.bounds.width:.4g}", f"{view.bounds.height:.4g}"]
                    for view in drawing.views
                ],
                frozenset({1, 2}),
                (),
            )
        )
    if block := supports(structure):
        blocks.append(block)
    if block := pins(structure):
        blocks.append(block)
    if strings := offered(structure):
        blocks.append(hardware.listed(strings))
    if positions := conductor_positions(structure):
        blocks.append(positions)
    if distances := spacings(structure):
        blocks.append(distances)
    if isinstance(structure, Frame) and structure.poles:
        blocks.append(
            Block(
                "Pole tops",
                [
                    ("Pole", ""),
                    ("Transverse offset", m.symbol),
                    ("Longitudinal offset", m.symbol),
                    ("Height", m.symbol),
                ],
                [[str(n), *point(top)] for n, top in enumerate(structure.poles, start=1)],
                frozenset({1, 2, 3}),
                (),
            )
        )
    if isinstance(structure, Frame | Pole):
        if members := [arm for arm in structure.crossarms if isinstance(arm, Beam)]:
            blocks.append(beams("Crossarms", members))
        if structure.braces:
            blocks.append(beams("Braces", structure.braces))
        if arms := [arm for arm in structure.crossarms if isinstance(arm, Davit)]:
            blocks.append(davits(arms))
    if isinstance(structure, Tower) and structure.schedules:
        blocks.append(angles(structure.schedules))
    if isinstance(structure, Tower) and structure.inventory is not None:
        blocks.extend(inventory(structure))
    if block := bars(structure.parts):
        blocks.append(block)
    return Sheet(facts, blocks)
