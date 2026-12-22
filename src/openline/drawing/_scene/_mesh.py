"""Tessellate each placed shape, retaining local precision and shared round sections."""

from dataclasses import dataclass

import numpy as np

from openline.geometry import Item, Segment, SpanWire
from openline.geometry._span import wire_path
from openline.structures._spatial import Array, basis, prism_frame, xyz
from openline.structures.geometry import Point
from openline.structures.schedule import Cylinder, Meridian, Prism, Revolution, Tube

from ._primitives import Mesh, prism, revolve, sides, sweep


@dataclass(frozen=True, slots=True)
class Placed:
    mesh: Mesh
    origin: Array
    axes: Array | None = None


class Mesher:
    def __init__(self, tolerance: float) -> None:
        self.tolerance = tolerance
        self.rounds: dict[int, Mesh] = {}
        self.turned: dict[Meridian, Mesh] = {}
        self.prisms: dict[bytes, Mesh] = {}
        self.point = Mesh(np.zeros((1, 3)))
        self.templates: dict[tuple[str, int, type, bool], tuple[Array, Placed]] = {}

    def place(self, item: Item, wire: SpanWire | None, ordinal: int) -> Placed:
        shape = item.shape
        if isinstance(shape, Point):
            return Placed(self.point, xyz(shape))
        if isinstance(shape, Prism | Tube | Segment):
            if isinstance(shape, Prism):
                points = np.array([xyz(p) for p in (*shape.first, shape.last[0])])
            elif isinstance(shape, Segment):
                points = np.array([xyz(shape.start), xyz(shape.end)])
            else:
                points = np.array([xyz(p) for p in shape.path])
            origin = points[0]
            local = points - origin
            profile = (
                np.column_stack((local, [r.si for r in shape.radii]))
                if isinstance(shape, Tube)
                else local
            )
            # A second installation translates the first. Check the actual profile
            # too, since a caller can supply an independently assembled span.
            key = item.mark, ordinal, type(shape), isinstance(shape, Tube) and shape.closed
            if item.station is not None and key in self.templates:
                other, placed = self.templates[key]
                if other.shape == profile.shape and np.allclose(profile, other, rtol=0, atol=1e-10):
                    return Placed(placed.mesh, origin, placed.axes)
            if isinstance(shape, Prism):
                corners, rotation = prism_frame(points)
                signature = np.rint(corners * 1e10).astype(np.int64).tobytes()
                if signature not in self.prisms:
                    self.prisms[signature] = prism(corners[:-1], corners[-1])
                placed = Placed(self.prisms[signature], origin, rotation)
            elif isinstance(shape, Segment):
                placed = Placed(Mesh(local), origin)
            else:
                placed = Placed(self._tube(shape, local, wire), origin)
            if item.station is not None:
                self.templates[key] = profile, placed
            return placed

        origin = xyz(shape.start)
        axis = xyz(shape.end) - origin
        if isinstance(shape, Revolution):
            if shape.profile not in self.turned:
                profile = np.array([(r.si, z.si) for r, z in shape.boundary])
                count = sides(float(profile[:, 0].max()), self.tolerance)
                self.turned[shape.profile] = revolve(profile, count)
            return Placed(self.turned[shape.profile], origin, basis(axis / np.linalg.norm(axis)))
        radius = shape.radius.si if isinstance(shape, Cylinder) else shape.diameter.si / 2
        count = sides(radius, self.tolerance)
        if count not in self.rounds:
            self.rounds[count] = sweep(
                np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 1.0]]), np.ones(2), count, False
            )
        length = np.linalg.norm(axis)
        axes = basis(axis / length) * [radius, radius, length]
        return Placed(self.rounds[count], origin, axes)

    def _tube(self, shape: Tube, path: Array, wire: SpanWire | None) -> Mesh:
        error = self.tolerance
        if wire is None:
            radii = np.array([r.si for r in shape.radii])
        else:
            error *= 0.5
            path = wire_path(wire, shape, error)
            path = path - path[0]
            radii = np.full(len(path), wire.radius.si)
        count = sides(float(radii.max()), error)
        return sweep(path, radii, count, shape.closed)
