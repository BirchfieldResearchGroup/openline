"""Build local Open CASCADE shapes in millimetres, separately from STEP assembly labels."""

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakePolygon,
    BRepBuilderAPI_MakeSolid,
    BRepBuilderAPI_MakeVertex,
    BRepBuilderAPI_MakeWire,
)
from OCP.BRepLib import BRepLib
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol
from OCP.collections import Array1_double, Array1_int, Array2_double, Array2_gp_Pnt
from OCP.Geom import Geom_BSplineSurface
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Face, TopoDS_Shape, TopoDS_Shell, TopoDS_Solid

from openline.geometry._span import wire_path
from openline.structures._spatial import Array, basis, prism_frame, section_axes, xyz
from openline.structures.geometry import Point
from openline.structures.schedule import Bolt, Cylinder, Prism, Revolution

from ._model import Item, Segment, SpanWire


@dataclass(frozen=True, slots=True)
class Placed:
    """Lazy definition so repeated occurrences only need their own rigid transform."""

    key: tuple[object, ...]
    location: TopLoc_Location
    build: Callable[[], TopoDS_Shape]


def _location(origin: Array, rotation: Array | None = None) -> TopLoc_Location:
    transform = gp_Trsf()
    if rotation is None:
        transform.SetTranslation(gp_Vec(*origin))
    else:
        transform.SetValues(*np.column_stack((rotation, origin)).ravel())
    return TopLoc_Location(transform)


def _signature(values: Array) -> bytes:
    # Quantize only the lookup key, at OCCT's linear precision (1e-7 mm).
    # Normalize signed zeros and roundoff from subtracting a span's station.
    return np.rint(values * 1e7).astype(np.int64).tobytes()


def _cylinder(start: Array, end: Array, radius: float) -> Placed:
    axis = end - start
    length = float(np.linalg.norm(axis))
    return Placed(
        ("cylinder", radius, round(length, 7)),
        _location(start, basis(axis / length)),
        lambda: BRepPrimAPI_MakeCylinder(radius, length).Shape(),
    )


def _face(profile: Array) -> TopoDS_Face:
    polygon = BRepBuilderAPI_MakePolygon()
    for i, p in enumerate(profile):
        polygon.Add(gp_Pnt(*p))
        if i and not polygon.Added():
            raise ValueError("profile edge below CAD precision")
    polygon.Close()
    if not polygon.Added():
        raise ValueError("profile edge below CAD precision")
    face = BRepBuilderAPI_MakeFace(polygon.Wire(), True)
    if not face.IsDone():
        raise ValueError("expected a planar profile")
    return face.Face()


def _revolve(profile: Array) -> TopoDS_Shape:
    axis = gp_Ax1(gp_Pnt(), gp_Dir(0, 0, 1))
    return BRepPrimAPI_MakeRevol(_face(profile), axis).Shape()


def _knots(count: int, degree: int) -> tuple[Array1_double, Array1_int]:
    """Clamped ends and independent Bezier spans sharing their boundary poles."""
    knots = Array1_double(1, count)
    multiplicities = Array1_int(1, count)
    for i in range(1, count + 1):
        knots.SetValue(i, float(i - 1))
        multiplicities.SetValue(i, degree + int(i == 1 or i == count))
    return knots, multiplicities


def _tube(path: Array, radii: Array, closed: bool) -> TopoDS_Solid:
    """Loft exact circular sections with a single ruled B-spline surface.

    Four rational quadratic quarter circles run around each station. Linear
    interpolation along the path retains the supplied radii and every bend.
    Repeating the initial section closes a ring without coincident end caps.
    """
    u, v = section_axes(path, radii, closed)
    offsets = np.stack([u, u + v, v, v - u, -u, -u - v, -v, u - v, u])
    points = path + offsets
    if closed:
        points = np.concatenate((points, points[:, :1]), axis=1)
    n = points.shape[1]
    poles = Array2_gp_Pnt(1, 9, 1, n)
    weights = Array2_double(1, 9, 1, n)
    for i, row in enumerate(points, 1):
        w = 1.0 if i % 2 else math.sqrt(0.5)
        for j, p in enumerate(row, 1):
            poles.SetValue(i, j, gp_Pnt(*p))
            weights.SetValue(i, j, w)
    uk, um = _knots(5, 2)
    vk, vm = _knots(n, 1)
    surface = Geom_BSplineSurface(poles, weights, uk, vk, um, vm, 2, 1)
    side = BRepBuilderAPI_MakeFace(surface, 1e-7).Face()
    shell = TopoDS_Shell()
    builder = BRep_Builder()
    builder.MakeShell(shell)
    builder.Add(shell, side)
    # Share each open boundary edge with its cap, skipping periodic seams.
    edges = TopExp_Explorer(side, TopAbs_EDGE)
    while edges.More():
        edge = TopoDS.Edge(edges.Current())
        if not BRep_Tool.IsClosed_s(edge, side):
            wire = BRepBuilderAPI_MakeWire(TopoDS.Edge(edge.Reversed())).Wire()
            cap = BRepBuilderAPI_MakeFace(wire, True).Face()
            builder.Add(shell, cap)
        edges.Next()
    solid = BRepBuilderAPI_MakeSolid(shell).Solid()
    if not BRepLib.OrientClosedSolid_s(solid):
        raise ValueError("open tube shell")
    return solid


def place(item: Item, wire: SpanWire | None = None, tolerance: float | None = None) -> Placed:
    shape = item.shape
    if isinstance(shape, Point):
        return Placed(
            ("point",),
            _location(xyz(shape) * 1000),
            lambda: BRepBuilderAPI_MakeVertex(gp_Pnt()).Shape(),
        )
    if isinstance(shape, Segment):
        start = xyz(shape.start) * 1000
        delta = xyz(shape.end) * 1000 - start
        return Placed(
            ("segment", _signature(delta)),
            _location(start),
            lambda: BRepBuilderAPI_MakeEdge(gp_Pnt(), gp_Pnt(*delta)).Shape(),
        )
    if isinstance(shape, Bolt | Cylinder):
        radius = shape.radius.si if isinstance(shape, Cylinder) else shape.diameter.si / 2
        return _cylinder(xyz(shape.start) * 1000, xyz(shape.end) * 1000, radius * 1000)
    if isinstance(shape, Revolution):
        axis = xyz(shape.end) - xyz(shape.start)
        profile = np.array([(r.si, 0.0, z.si) for r, z in shape.profile]) * 1000
        return Placed(
            ("revolution", _signature(profile)),
            _location(xyz(shape.start) * 1000, basis(axis / np.linalg.norm(axis))),
            lambda: _revolve(profile),
        )
    if isinstance(shape, Prism):
        corners = np.array([xyz(p) for p in (*shape.first, shape.last[0])]) * 1000
        local, axes = prism_frame(corners)
        return Placed(
            ("prism", _signature(local)),
            _location(corners[0], axes),
            lambda: BRepPrimAPI_MakePrism(_face(local[:-1]), gp_Vec(*local[-1])).Shape(),
        )
    if wire is None:
        path = np.array([xyz(p) for p in shape.path]) * 1000
        radii = np.array([r.si for r in shape.radii]) * 1000
    else:
        if tolerance is None:
            raise ValueError("a span wire requires the scene chord tolerance")
        path = wire_path(wire, shape, tolerance) * 1000
        radii = np.full(len(path), wire.radius.si * 1000)
    if len(path) == 2 and radii[0] == radii[1]:
        return _cylinder(path[0], path[1], float(radii[0]))
    centerline = path - path[0]
    return Placed(
        ("tube", shape.closed, _signature(centerline), _signature(radii)),
        _location(path[0]),
        lambda: _tube(centerline, radii, shape.closed),
    )
