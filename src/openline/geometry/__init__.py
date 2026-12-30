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
from ._strike import Separation, Strike, separation, strike
from .framing import framing as _framing
from .span import span as _span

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
    """Place a structure or a complete level span.

    Heights are above the structure datum for a structure and above ground for a line.
    Wires hang as strung unless you give a temperature for the span.
    """
    if isinstance(design, Structure):
        if temperature is not None:
            raise ValueError("temperature applies to a line with strung wires")
        local = design.reference_installation
        return Assembly(
            design=design, structure=local, items=(*_framing(local), *fittings(local, local))
        )

    if not isinstance(design, Line):
        raise TypeError("assemble expects a structure or a line")
    if not 0 < design.span.si < math.inf:
        raise ValueError("the span must be positive and finite")
    wires, curves = _span(design, temperature)
    local = design.structure.installed(design.height)
    parts = (
        *_framing(local, design.height),
        *wrap(
            tuple(fittings(design, local)),
            wires,
            design.height,
        ),
    )
    return Assembly(
        design=design,
        structure=local,
        items=(
            *installed(parts, m(0), design.height),
            *installed(parts, design.span, design.height),
            *curves,
        ),
        wires=wires,
    )
