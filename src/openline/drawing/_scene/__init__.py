"""Three-dimensional drawings and their parts."""

import math
from dataclasses import dataclass, field, replace
from functools import cached_property
from os import PathLike
from pathlib import Path

from openline.geometry import Assembly
from openline.hardware import Fitting
from openline.records import Missing
from openline.units import Length

from ._linework import Linework, View, project
from ._selection import Index, Key


@dataclass(frozen=True)
class Scene:
    """A structure or span in three dimensions."""

    title: str
    """Structure name."""
    tolerance: Length
    """Chord tolerance for meshes and sampled analytic wires."""
    _index: Index = field(repr=False)
    _keys: tuple[Key, ...] = field(repr=False)

    @classmethod
    def _build(cls, assembly: Assembly, tolerance: Length) -> "Scene":
        if not isinstance(tolerance, Length) or not 0 < tolerance.si < math.inf:
            raise ValueError("scene tolerance must be a positive finite length")
        index = Index(assembly)
        return cls(index.title, tolerance, index, tuple(index.parts))

    def select(
        self,
        *,
        mark: str | None = None,
        group: str | None = None,
        phase: str | None = None,
        station: Length | None = None,
        connection: str | None = None,
        fitting: type[Fitting] | None = None,
    ) -> "Scene":
        """A new scene with the parts that meet all the given conditions.

        A connection includes its members, plates and bolts. Give a station
        to choose one end of a span. Raises ``Missing`` if no parts match.
        """
        filters = self._index.select(mark, group, phase, station, connection, fitting)
        selected = set(self._keys).intersection(*filters)
        if not selected:
            raise Missing("no spatial parts match this selection")
        return replace(self, _keys=tuple(key for key in self._keys if key in selected))

    def project(self, view: View, *, cut: Length | None = None) -> Linework:
        """Project selected solids to XZ, YZ or XY with hidden edges separated.

        A cut at a specified Y, X or Z coordinate also returns the section
        curves on that plane. The view itself shows the complete selection.
        Use the scene chord tolerance to sample curves. Requires openline[step].
        """
        if cut is not None and (not isinstance(cut, Length) or not math.isfinite(cut.si)):
            raise ValueError("a cut needs a finite coordinate")
        try:
            return project(self._index, self._keys, view, cut, self.tolerance)
        except ModuleNotFoundError as exc:
            if exc.name != "OCP":
                raise
            raise ImportError("solid projection requires openline[step]") from exc

    @cached_property
    def _binary(self) -> bytes:
        from ._glb import encode

        return encode(self._index, self._keys, self.tolerance.si)

    def glb(self) -> bytes:
        """Return the self-contained binary glTF 2.0 asset, in meters."""
        return self._binary

    def save(self, path: str | PathLike[str]) -> None:
        """Save a GLB scene in meters, or a STEP assembly or DXF working lines in millimeters.

        The extension chooses the format. STEP and DXF take X across the line, Y along it
        and Z up. DXF uses the members' working lines and STEP their cut faces.
        """
        target = Path(path)
        match target.suffix.lower():
            case ".glb":
                target.write_bytes(self.glb())
            case ".dxf":
                try:
                    from . import _dxf
                except ModuleNotFoundError as exc:
                    if exc.name != "ezdxf":
                        raise
                    raise ImportError("DXF export requires openline[dxf]") from exc
                _dxf.save(target, self._index, self._keys, self.tolerance.si)
            case ".step" | ".stp":
                try:
                    from . import _step
                except ModuleNotFoundError as exc:
                    if exc.name != "OCP":
                        raise
                    raise ImportError("STEP export requires openline[step]") from exc
                _step.save(target, self._index, self._keys, self.tolerance.si)
            case _:
                raise ValueError("use a .glb, .step, .stp or .dxf file extension")
