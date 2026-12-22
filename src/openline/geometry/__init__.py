"""Resolve a structure drawing or an installed level span in across, along and up coordinates."""

import math
from typing import Any

from openline.lines import Line
from openline.structures import Structure
from openline.units import Temperature, m

from ._hardware import fittings
from ._model import Assembly, Item, Segment, SpanWire
from ._placement import installed
from ._span import span
from ._strike import Strike, strike
from ._structure import framing

__all__ = ["Assembly", "Item", "Segment", "SpanWire", "Strike", "assemble", "strike"]


def assemble(
    design: Structure[Any] | Line,
    *,
    temperature: Temperature | None = None,
) -> Assembly:
    """Locate a design's parts or a line's two structures, equipment and sagging wires.

    A standalone drawing uses structure coordinates and the hardware drawn with it.
    A line uses heights above ground and the selected circuits and shields. Each wire
    hangs at its own stringing condition unless a common temperature is requested.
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
    parts = (*framing(design.structure, design.height), *fittings(design.structure, design))
    return Assembly(
        design=design,
        items=(
            *installed(parts, m(0), design.height),
            *installed(parts, design.span, design.height),
            *curves,
        ),
        wires=wires,
    )
