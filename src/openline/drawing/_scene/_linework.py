"""Orthographic edges of the same drilled solids written to STEP."""

from collections.abc import Iterable, Iterator
from typing import Literal, NamedTuple

from openline.units import Length

from ._selection import Index, Key

type View = Literal["front", "side", "plan"]
type Polyline = tuple[tuple[float, float], ...]


class Linework(NamedTuple):
    """Visible edges, hidden lines and cut intersections in drawing millimetres."""

    visible: tuple[Polyline, ...]
    hidden: tuple[Polyline, ...]
    section: tuple[Polyline, ...]


def project(
    index: Index, keys: tuple[Key, ...], view: View, cut: Length | None, tolerance: Length
) -> Linework:
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pln, gp_Pnt
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.HLRBRep import HLRBRep_PolyAlgo, HLRBRep_PolyHLRToShape
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS, TopoDS_Shape

    from openline.geometry._brep import place

    from ._step import _bore

    axes = {"front": (0, 2, 1, -1), "side": (1, 2, 0, 1), "plan": (0, 1, 2, 1)}
    if view not in axes:
        raise ValueError("select front, side or plan")
    x, y, z, sign = axes[view]
    direction = gp_Dir(*(sign * int(i == z) for i in range(3)))
    right = gp_Dir(*(int(i == x) for i in range(3)))
    camera = gp_Ax2(gp_Pnt(), direction, right)
    hlr = HLRBRep_PolyAlgo()
    hlr.Projector(HLRAlgo_Projector(camera))
    cuts = []
    for key in keys:
        for item in index.parts[key]:
            placed = place(item, index.wires.get(item.mark), tolerance.si)
            holes = index.holes.get(item.mark)
            body = _bore(placed, holes, item, index) if holes else placed.build()
            shape = body.Moved(placed.location)
            BRepMesh_IncrementalMesh(shape, 1000 * tolerance.si, False, 0.08, False)
            hlr.Load(shape)
            if cut is not None:
                origin = gp_Pnt(*(1000 * cut.si * int(i == z) for i in range(3)))
                section = BRepAlgoAPI_Section(shape, gp_Pln(origin, direction), True)
                if not section.IsDone():
                    raise ValueError(f"section failed for {item.mark}")
                cuts.append(section.Shape())
    hlr.Update()
    edges = HLRBRep_PolyHLRToShape()
    edges.Update(hlr)

    def lines(shapes: Iterable[TopoDS_Shape], a: int = 0, b: int = 1) -> Iterator[Polyline]:
        for shape in shapes:
            if shape.IsNull():
                continue
            walker = TopExp_Explorer(shape, TopAbs_EDGE)
            while walker.More():
                edge = TopoDS.Edge(walker.Current())
                curve = BRepAdaptor_Curve(edge)
                samples = GCPnts_QuasiUniformDeflection(curve, 1000 * tolerance.si)
                if not samples.IsDone():
                    raise ValueError("could not sample a projected edge")
                points = (samples.Value(i).Coord() for i in range(1, samples.NbPoints() + 1))
                yield tuple((p[a], p[b]) for p in points)
                walker.Next()

    return Linework(
        tuple(lines((edges.VCompound(), edges.OutLineVCompound()))),
        tuple(lines((edges.HCompound(), edges.OutLineHCompound()))),
        tuple(lines(cuts, x, y)),
    )
