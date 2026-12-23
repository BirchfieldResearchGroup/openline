"""Where the parts of a structure or span lie across, along and above the line."""

import math
from typing import Any

from openline.lines import Line
from openline.structures import Structure
from openline.units import Temperature, m

from ._armour import wrap
from ._hardware import fittings
from ._model import Assembly, Item, Segment, SpanWire
from ._placement import installed
from ._span import span
from ._strike import Separation, Strike, separation, strike
from ._structure import framing

__all__ = [
    "Assembly",
    "Item",
    "Segment",
    "Separation",
    "SpanWire",
    "Strike",
    "assemble",
    "separation",
    "strike",
]


def assemble(
    design: Structure[Any] | Line,
    *,
    temperature: Temperature | None = None,
) -> Assembly:
    """Place the parts of a structure or span.

    Heights are above the structure datum for a structure and above ground for a line.
    Wires hang as strung unless you give a temperature for the span.
    """
    if isinstance(design, Structure):
        if temperature is not None:
            raise ValueError("temperature applies to a line with strung wires")
        drawing = design.reference_installation
        return Assembly(design=design, items=(*framing(drawing), *fittings(drawing)))

    if not isinstance(design, Line):
        raise TypeError("assemble expects a structure or a line")
    if not 0 < design.span.si < math.inf:
        raise ValueError("the span must be positive and finite")
    wires, curves = span(design, temperature)
    parts = (
        *framing(design.structure, design.height),
        *wrap(tuple(fittings(design.structure, design)), wires, design.height),
    )
    return Assembly(
        design=design,
        items=(
            *installed(parts, m(0), design.height),
            *installed(parts, design.span, design.height),
            *curves,
        ),
        wires=wires,
    )
