"""Hardware in the documentation: a family's catalog table, a design's specification and its
elevation; insulator strings by voltage class, yokes by the bundle they hold."""

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from openline import catalog
from openline.drawing._elevation import Elevations
from openline.hardware import Accessory, DiscString, InsulatorString, Spacer, Yoke
from openline.records import Design
from openline.units import Conversion, Length, kn, kv, m, mm

from ..figures import elevation
from . import Block, Choice, Figure, Grid, Header, Sheet, family_name

type Hardware = InsulatorString | Yoke | Accessory

NONE = "\u2014"  # shown for a value a design does not give
STRING = "Insulator string"  # what a structure figure's string option chooses
BUNDLE = "Bundle"  # what its bundle option chooses
STRINGS: tuple[Header, ...] = (
    ("Name", ""),
    ("Voltage class", kv.symbol),
    ("Hold", ""),
    ("Discs", ""),
    ("Disc diameter", mm.symbol),
    ("Design length", m.symbol),
)
YOKES: tuple[Header, ...] = (
    ("Name", ""),
    ("Conductors", ""),
    ("Spacing", mm.symbol),
    ("Hold", ""),
    ("Strings", ""),
    ("Drop", mm.symbol),
    ("Strength", kn.symbol),
)


@dataclass(frozen=True, slots=True)
class HardwareFigure:
    """A string's or a yoke's elevation, drawn as on a structure."""

    record: InsulatorString | Yoke

    @property
    def heading(self) -> str:
        return "Elevation"

    @property
    def drawing(self) -> Elevations:
        if isinstance(self.record, Yoke):
            return elevation.yoked(self.record)
        return elevation.hung(self.record)

    @property
    def dimensioned(self) -> bool:
        return self.drawing.dimensioned

    def svg(self, *, interactive: bool, occurrence: str) -> str:
        return elevation.draw(self.drawing, interactive=interactive, occurrence=occurrence)


def figures(design: Hardware) -> tuple[Figure, ...]:
    """Its elevation."""
    return () if isinstance(design, Accessory) else (HardwareFigure(design),)


def voltage(string: InsulatorString) -> str:
    """Voltage class in kilovolts."""
    return format(string.voltage.to(kv), "g") if string.voltage is not None else NONE


def number(length: Length | None, unit: Conversion[Length] = m) -> str:
    """A length in ``unit``, or a dash where none is given."""
    return format(length.to(unit), ".4g") if length is not None else NONE


def order(string: InsulatorString) -> tuple[float, int, float, str]:
    """Sort key: voltage class, number of discs, design length, then name."""
    volts = string.voltage.si if string.voltage is not None else math.inf
    return (
        volts,
        string.discs if isinstance(string, DiscString) else 0,
        string.order,
        string.name or "",
    )


def dimensions(string: InsulatorString, *, discs: bool) -> list[str]:
    """One string family's specification columns, in catalog units."""
    row = [string.name or NONE, voltage(string), str(string.hold)]
    if discs:
        row.extend(
            [str(string.discs), number(string.diameter, mm)]
            if isinstance(string, DiscString)
            else [NONE, NONE]
        )
    return [*row, number(string.design_length)]


def held(yoke: Yoke) -> list[str]:
    """A yoke's specification columns, in catalog units."""
    strength = format(yoke.strength.to(kn), ".4g") if yoke.strength is not None else NONE
    return [
        yoke.name or NONE,
        str(yoke.bundle.count),
        number(yoke.bundle.spacing, mm),
        str(yoke.serves),
        str(yoke.strings),
        number(yoke.drop, mm),
        strength,
    ]


def grids(listed: Sequence[tuple[str, Hardware]]) -> list[Grid]:
    """A family's designs: strings by voltage class, then number of discs and design length;
    yokes by their conductors, then spacing."""
    fittings = [(key, each) for key, each in listed if isinstance(each, Accessory)]
    if fittings:
        columns = [("Name", ""), ("Wire diameter", mm.symbol)]
        if isinstance(fittings[0][1], Spacer):
            columns += [("Conductors", ""), ("Spacing", mm.symbol)]
        accessories = []
        for key, fitting in sorted(fittings, key=lambda pair: pair[1].diameter.si):
            row = [fitting.name or type(fitting).__name__, number(fitting.diameter, mm)]
            if isinstance(fitting, Spacer):
                row += [str(fitting.bundle.count), number(fitting.bundle.spacing, mm)]
            accessories.append((key, row))
        return [Grid(columns, accessories, frozenset(range(1, len(columns))))]
    yokes = [(key, each) for key, each in listed if isinstance(each, Yoke)]
    if yokes:
        rows = [(key, held(each)) for key, each in sorted(yokes, key=lambda item: item[1].order)]
        return [Grid(list(YOKES), rows, frozenset({1, 2, 4, 5, 6}))]
    strings = sorted(
        ((key, each) for key, each in listed if isinstance(each, InsulatorString)),
        key=lambda item: order(item[1]),
    )
    discs = any(isinstance(string, DiscString) for _, string in strings)
    headers = list(STRINGS) if discs else [*STRINGS[:3], STRINGS[-1]]
    rows = [(key, dimensions(string, discs=discs)) for key, string in strings]
    return [Grid(headers, rows, frozenset({1, *range(3, len(headers))}))]


def reference(design: Design) -> str:
    """A design's catalog reference, ``hardware.disc_string.TM_1A_69``; empty where the
    catalog does not list it."""
    try:
        return catalog.reference(design)
    except ValueError:
        return ""


def choices(strings: Sequence[InsulatorString]) -> list[tuple[Choice, InsulatorString]]:
    """Selectable strings in catalog order; a string the catalog does not list keeps its place's
    key."""
    listed = {
        reference(string) or f"string-{index}": string for index, string in enumerate(strings, 1)
    }
    names = Counter(string.name for string in listed.values())
    labels = {}
    for key, string in listed.items():
        if not isinstance(string, DiscString):
            labels[key] = string.title
            continue
        discs = f"{string.discs} discs"
        labels[key] = (
            f"{string.name}, {discs}"
            if string.name and names[string.name] > 1
            else string.name or discs
        )
    repeated = Counter(labels.values())
    for key, string in listed.items():
        if repeated[labels[key]] > 1:
            labels[key] = f"{string.title}, {number(string.design_length)} m"
    repeated = Counter(labels.values())
    options = [
        (
            Choice(
                STRING, key, f"{labels[key]} ({i})" if repeated[labels[key]] > 1 else labels[key]
            ),
            string,
        )
        for i, (key, string) in enumerate(listed.items(), start=1)
    ]
    return sorted(options, key=lambda item: order(item[1]))


def listed(strings: Sequence[InsulatorString]) -> Block:
    """Strings in the catalog table's columns, each linked to its page."""
    (grid,) = grids([(reference(string), string) for string in strings])
    return Block(
        "Insulators",
        grid.headers,
        [row for _, row in grid.rows],
        grid.numeric,
        (),
        tuple(reference for reference, _ in grid.rows),
    )


def sheet(design: Hardware) -> Sheet:
    """A design's specification: its family, then each field it gives, with its unit."""
    facts = [("Family", family_name(type(design)))]
    if isinstance(design, Accessory):
        facts.append(("Wire diameter", f"{number(design.diameter, mm)}\u202f{mm.symbol}"))
        if design.conductor:
            facts.append(("Conductor", design.conductor.title))
        if isinstance(design, Spacer):
            facts.append(("Bundle", str(design.bundle)))
        return Sheet(facts, [])
    if isinstance(design, Yoke):
        facts.append(("Conductors", str(design.bundle.count)))
        facts.append(("Spacing", f"{number(design.bundle.spacing, mm)}\u202f{mm.symbol}"))
        facts.append(("Hold", str(design.serves)))
        facts.append(("Strings", str(design.strings)))
        if seat := design.seat:
            facts.append(("Pin spacing", f"{number(seat.spacing, mm)}\u202f{mm.symbol}"))
            facts.append(("Pins above bundle center", f"{number(seat.rise, mm)}\u202f{mm.symbol}"))
        if design.drop is not None:
            facts.append(("Drop", f"{number(design.drop, mm)}\u202f{mm.symbol}"))
        if design.strength is not None:
            facts.append(("Strength", f"{design.strength.to(kn):.4g}\u202f{kn.symbol}"))
        return Sheet(facts, [])
    if design.voltage is not None:
        facts.append(("Voltage class", f"{voltage(design)}\u202f{kv.symbol}"))
    facts.append(("Hold", str(design.hold)))
    if isinstance(design, DiscString):
        facts.append(("Discs", str(design.discs)))
        if design.material:
            facts.append(("Disc material", design.material.name))
        if design.fittings:
            facts.extend(
                [
                    ("Disc pitch", f"{number(design.pitch, mm)}\u202f{mm.symbol}"),
                    ("Tower end", f"{number(design.fittings.tower_end, mm)}\u202f{mm.symbol}"),
                    ("Line end", f"{number(design.fittings.line_end, mm)}\u202f{mm.symbol}"),
                    ("Pin to pin", f"{number(design.span)}\u202f{m.symbol}"),
                ]
            )
        if design.diameter is not None:
            facts.append(("Disc diameter", f"{number(design.diameter, mm)}\u202f{mm.symbol}"))
        if design.length is not None:
            facts.append(("Stacked length", f"{number(design.length)}\u202f{m.symbol}"))
    if design.design_length is not None:
        facts.append(("Design length", f"{number(design.design_length)}\u202f{m.symbol}"))
    return Sheet(facts, [])
