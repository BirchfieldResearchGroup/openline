"""Draw a structure or a span."""

from typing import Any

from openline.geometry import Assembly, assemble
from openline.lines import Line
from openline.structures import Structure
from openline.units import Length, Temperature, mm

from . import _elevation
from ._actions import connection, convergence, swing
from ._engineering import buckling, foundation, gaps, member
from ._projection import View, render
from ._scene import Scene
from ._sheet import Drawing, sheet
from ._structural import axial, deformed, loads, mode, moment, reactions, utilization

__all__ = [
    "Drawing",
    "Scene",
    "axial",
    "buckling",
    "connection",
    "convergence",
    "deformed",
    "elevation",
    "foundation",
    "gaps",
    "isometric",
    "loads",
    "member",
    "mode",
    "moment",
    "plan",
    "profile",
    "reactions",
    "scene",
    "swing",
    "utilization",
]

_TOLERANCE = mm(0.5)


def elevation(design: Structure[Any] | Line) -> Drawing:
    """Front and side views at the same scale, where both are known.

    A structure shows its own hardware. A line shows what you hung on it.
    """
    layout = _elevation.installed(design)
    name = design.structure.name if isinstance(design, Line) else design.name
    return sheet(
        name,
        "Elevation",
        _elevation.WIDTH,
        _elevation.HEIGHT,
        _elevation.draw(layout),
        layout.description,
    )


def _resolve(design: Structure[Any] | Line | Assembly, temperature: Temperature | None) -> Assembly:
    if isinstance(design, Assembly):
        if temperature is not None:
            raise ValueError("an assembly already has its wires resolved")
        return design
    return assemble(design, temperature=temperature)


def scene(
    design: Structure[Any] | Line | Assembly,
    *,
    temperature: Temperature | None = None,
    tolerance: Length = _TOLERANCE,
) -> Scene:
    """A structure or span in three dimensions.

    Only parts located in all three coordinates appear. The tolerance limits
    the chord error on circular sections and span wires, by default 0.5 mm.
    """
    return Scene._build(_resolve(design, temperature), tolerance)


def plan(
    design: Structure[Any] | Line | Assembly, *, temperature: Temperature | None = None
) -> Drawing:
    """Look down on the structure or along the span from above."""
    return render(_resolve(design, temperature), View.PLAN)


def isometric(
    design: Structure[Any] | Line | Assembly, *, temperature: Temperature | None = None
) -> Drawing:
    """An isometric view of the structure or span."""
    return render(_resolve(design, temperature), View.ISOMETRIC)


def profile(line: Line | Assembly, *, temperature: Temperature | None = None) -> Drawing:
    """A span from the side, showing the sag of its wires."""
    resolved = _resolve(line, temperature)
    if not isinstance(resolved.design, Line):
        raise TypeError("a profile requires a line or its assembly")
    return render(resolved, View.PROFILE)
