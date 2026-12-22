"""Immutable spatial selections for 3D exchange."""

import math
from dataclasses import dataclass, field, replace
from functools import cached_property
from os import PathLike
from pathlib import Path

from openline.geometry import Assembly
from openline.hardware import Fitting
from openline.records import Missing
from openline.units import Length

from ._selection import Index, Key


@dataclass(frozen=True)
class Scene:
    """A spatial view created by ``drawing.scene``. Isolating parts leaves this view intact."""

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

    def isolate(
        self,
        *,
        mark: str | None = None,
        group: str | None = None,
        phase: str | None = None,
        station: Length | None = None,
        connection: str | None = None,
        fitting: type[Fitting] | None = None,
    ) -> "Scene":
        """Keep occurrences matching every supplied filter within this view.

        Pass a fitting type such as ``Ring`` to select all components of that kind.
        A connection includes its participating members, plates and fasteners. Without
        a station both ends of a span are included. An empty selection raises Missing.
        """
        filters = self._index.select(mark, group, phase, station, connection, fitting)
        selected = set(self._keys).intersection(*filters)
        if not selected:
            raise Missing("no spatial parts match this selection")
        return replace(self, _keys=tuple(key for key in self._keys if key in selected))

    @cached_property
    def _binary(self) -> bytes:
        from ._glb import encode

        return encode(self._index, self._keys, self.tolerance.si)

    def glb(self) -> bytes:
        """Return the self-contained binary glTF 2.0 asset, in meters."""
        return self._binary

    def save(self, path: str | PathLike[str]) -> None:
        """Write GLB geometry, a STEP assembly or DXF working lines by file extension.

        STEP and DXF require the corresponding ``openline[step]`` or ``openline[dxf]`` extra.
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
