"""STEP AP242 assembly exchange with named occurrences and shared definitions."""

from io import BytesIO
from pathlib import Path
from threading import Lock

import numpy as np
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.collections import List_TopoDS_Shape
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
from OCP.STEPCAFControl import STEPCAFControl_Controller, STEPCAFControl_Writer
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Shape
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_DocumentTool

from openline.geometry import Item
from openline.geometry._brep import Placed, _cylinder, place
from openline.structures._spatial import unit, xyz
from openline.structures.connections import Hole

from ._materials import finish
from ._selection import Index, Key

_transfer_lock = Lock()


def _name(label: TDF_Label, name: str) -> None:
    TDataStd_Name.Set_s(label, TCollection_ExtendedString(name, True))


def _bore(placed: Placed, holes: list[Hole], item: Item, index: Index) -> TopoDS_Shape:
    """Cut the installed holes in definition coordinates so both stations reuse the part."""
    local = placed.location.Inverted()
    shift = np.array([0.0, item.station.si if item.station else 0.0, index.height.si])
    tools = List_TopoDS_Shape()
    for hole in holes:
        a, b = (1000 * (xyz(p) + shift) for p in (hole.start, hole.end))
        radius = hole.diameter.si * 500
        overrun = unit(b - a) * radius
        tool = _cylinder(a - overrun, b + overrun, radius)
        tools.Append(tool.build().Moved(local.Multiplied(tool.location)))
    args = List_TopoDS_Shape()
    args.Append(placed.build())
    operation = BRepAlgoAPI_Cut()
    operation.SetArguments(args)
    operation.SetTools(tools)
    operation.Build()
    if not operation.IsDone():
        raise ValueError("drilling failed")
    return operation.Shape()


class _Assembly:
    def __init__(self, title: str) -> None:
        self.document = TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
        XCAFDoc_DocumentTool.SetLengthUnit_s(self.document, 0.001)
        self.shapes = XCAFDoc_DocumentTool.ShapeTool_s(self.document.Main())
        self.colors = XCAFDoc_DocumentTool.ColorTool_s(self.document.Main())
        root = self.shapes.NewShape()
        _name(root, title)
        self.groups: dict[tuple[str, ...], TDF_Label] = {(): root}
        self.definitions: dict[tuple[object, ...], TDF_Label] = {}

    def group(self, path: tuple[str, ...]) -> TDF_Label:
        if path not in self.groups:
            parent = self.group(path[:-1])
            label = self.shapes.NewShape()
            _name(label, path[-1])
            _name(self.shapes.AddComponent(parent, label, TopLoc_Location()), path[-1])
            self.groups[path] = label
        return self.groups[path]

    def add(self, parent: TDF_Label, mark: str, item: Item, index: Index, tolerance: float) -> None:
        placed = place(item, index.wires.get(item.mark), tolerance)
        color = finish(item).color
        holes = index.holes.get(item.mark)
        key = item.name, color, placed.key, item.mark if holes else None
        if key not in self.definitions:
            shape = _bore(placed, holes, item, index) if holes else placed.build()
            if shape.IsNull() or not BRepCheck_Analyzer(shape).IsValid():
                raise ValueError("invalid boundary representation")
            definition = self.shapes.AddShape(shape, False)
            _name(definition, item.name)
            rgb = Quantity_Color(*[c / 255 for c in color.to_bytes(3)], Quantity_TOC_sRGB)
            self.colors.SetColor(definition, rgb, XCAFDoc_ColorGen)
            self.definitions[key] = definition
        occurrence = self.shapes.AddComponent(parent, self.definitions[key], placed.location)
        _name(occurrence, mark)


def _write(document: TDocStd_Document, target: Path) -> None:
    # These writer defaults are process-wide in the Python bindings. Keep
    # changes local to transfer, including when the writer reports failure.
    stream = BytesIO()
    with _transfer_lock:
        STEPCAFControl_Controller.Init_s()
        settings = {
            "write.step.schema": "AP242DIS",
            "write.step.unit": "MM",
            "write.step.assembly": "Auto",
        }
        previous = {k: Interface_Static.CVal_s(k) for k in settings}
        try:
            for key, value in settings.items():
                if not Interface_Static.SetCVal_s(key, value):
                    raise RuntimeError(f"cannot set {key} to {value}")
            writer = STEPCAFControl_Writer()
            if not writer.Transfer(document) or writer.WriteStream(stream) != IFSelect_RetDone:
                raise OSError(f"STEP export failed for {target}")
        finally:
            for key, value in previous.items():
                Interface_Static.SetCVal_s(key, value)
    target.write_bytes(stream.getbuffer())


def save(target: Path, index: Index, keys: tuple[Key, ...], tolerance: float) -> None:
    assembly = _Assembly(index.title)
    for key in keys:
        items = index.parts[key]
        path = index.path(items[0])
        mark, station = key
        if len(items) > 1:
            path = (*path, mark)
        parent = assembly.group(path)
        for i, item in enumerate(items, 1):
            name = mark if len(items) == 1 else f"{mark}/{i}"
            try:
                assembly.add(parent, name, item, index, tolerance)
            except Exception as exc:
                # Native OCCT failures have several unrelated Python exception types.
                where = "" if station is None else f" at {station.si:g} m"
                raise ValueError(f"cannot export {name}{where} to STEP: {exc}") from exc
    assembly.shapes.UpdateAssemblies()
    _write(assembly.document, target)
