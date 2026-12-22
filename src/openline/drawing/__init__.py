"""Standalone diagrams and spatial scenes of structures and their installed spans.

SVG and GLB output need only OpenLine.
Install ``openline[drawing]`` for PNG, ``openline[step]`` for STEP or ``openline[dxf]`` for DXF.
"""

from typing import Any

from openline.geometry import Assembly, assemble
from openline.lines import Line
from openline.structures import Structure
from openline.units import Length, Temperature, mm

from . import _elevation
from ._projection import View, render
from ._scene import Scene
from ._sheet import Drawing, sheet

__all__ = ["Drawing", "Scene", "elevation", "isometric", "plan", "profile", "scene"]

_TOLERANCE = mm(0.5)


def elevation(design: Structure[Any] | Line) -> Drawing:
    """Dimensioned working lines, supports and schematic hardware at the structure.

    Draw front and side at a common scale where both views are documented.
    A line shows the hardware selected for its circuits and its installed height.
    A tower alone shows its documented mountings.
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
    """Prepare a structure or installed span for selection and GLB, STEP or DXF export.

    The default chord tolerance is 0.5 mm. Only shapes located in space are included.
    Pass a line to select a temperature or an assembly to reuse its resolved geometry.
    """
    return Scene._build(_resolve(design, temperature), tolerance)


def plan(
    design: Structure[Any] | Line | Assembly, *, temperature: Temperature | None = None
) -> Drawing:
    """Look down on a structure or span, showing parts located in space.

    Across the line runs to the right on a structure plan. A span runs to the right on
    a line plan. The wire temperature may be set when drawing directly from a line.
    """
    return render(_resolve(design, temperature), View.PLAN)


def isometric(
    design: Structure[Any] | Line | Assembly, *, temperature: Temperature | None = None
) -> Drawing:
    """A three-axis view of the spatial parts, with equal foreshortening on all axes.

    Pass a line with an optional wire temperature, a structure, or an assembled model.
    """
    return render(_resolve(design, temperature), View.ISOMETRIC)


def profile(line: Line | Assembly, *, temperature: Temperature | None = None) -> Drawing:
    """Side view of one level span, with wire sag, dimensions and accessory stations.

    Wires hang at their stringing conditions unless given a common temperature.
    A resolved assembly already fixes each wire's tension.
    """
    resolved = _resolve(line, temperature)
    if not isinstance(resolved.design, Line):
        raise TypeError("a profile requires a line or its assembly")
    return render(resolved, View.PROFILE)
