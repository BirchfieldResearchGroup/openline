"""DXF working lines and location points in millimetres, with Z up."""

import re
from pathlib import Path

from ezdxf import units, zoom
from ezdxf.entities.dxfgfx import DXFGraphic
from ezdxf.filemanagement import new

from openline.geometry import Item, Segment
from openline.geometry.span import wire_path
from openline.records import Missing
from openline.structures.components import Owner
from openline.structures.geometry import Point
from openline.structures.sections import EqualAngle
from openline.structures.solids import Tube
from openline.structures.spatial import xyz
from openline.units import Length

from ._selection import Index, Key


def _layer(index: Index, item: Item) -> str:
    piece = index.pieces.get(item.mark)
    if piece is None or not isinstance(piece.section, EqualAngle):
        return item.group
    angle = piece.section
    leg = round(1000 * angle.leg.si)
    thickness = round(1000 * angle.thickness.si)
    return f"{item.group}_L{leg}x{leg}x{thickness}"


def _identify(entity: DXFGraphic, mark: str, phase: str | None, station: Length | None) -> None:
    tags: list[tuple[int, str | float]] = [(1000, mark)]
    if phase is not None:
        tags.append((1000, phase))
    if station is not None:
        tags.append((1040, 1000 * station.si))
    entity.set_xdata("OPENLINE", tags)


def save(target: Path, index: Index, keys: tuple[Key, ...], tolerance: float) -> None:
    doc = new("R2018", units=units.MM)
    doc.appids.add("OPENLINE")
    space = doc.modelspace()
    layers: dict[str, str] = {}

    def attributes(group: str) -> dict[str, str]:
        if group not in layers:
            base = re.sub(r'[<>/\\":;?*|=\x00-\x1f]', "_", group).strip() or "Geometry"
            name = base[:255]
            number = 1
            while name in doc.layers:
                number += 1
                suffix = f"_{number}"
                name = base[: 255 - len(suffix)] + suffix
            doc.layers.add(name)
            layers[group] = name
        return {"layer": layers[group]}

    for key in keys:
        items = index.parts[key]
        first = items[0]
        if first.anchor is not None:
            location = space.add_point(xyz(first.anchor) * 1000, dxfattribs=attributes(first.group))
            _identify(location, first.mark, first.phase, first.station)
            continue
        for item in items:
            shape = item.shape
            axis = shape if isinstance(shape, Segment) else item.axis
            entity: DXFGraphic
            if axis is not None:
                entity = space.add_line(
                    xyz(axis.start) * 1000,
                    xyz(axis.end) * 1000,
                    dxfattribs=attributes(_layer(index, item)),
                )
            elif isinstance(shape, Point):
                entity = space.add_point(xyz(shape) * 1000, dxfattribs=attributes(item.group))
            elif isinstance(shape, Tube) and item.owner is Owner.CONDUCTOR:
                wire = index.wires.get(item.mark)
                path = (
                    wire_path(wire, shape, tolerance) * 1000
                    if wire is not None
                    else [xyz(p) * 1000 for p in shape.path]
                )
                entity = space.add_polyline3d(
                    path, close=shape.closed, dxfattribs=attributes(item.group)
                )
            else:
                continue
            _identify(entity, item.mark, item.phase, item.station)

    selected = set(keys)
    for joint in index.joints:
        if selected.issuperset(joint.participants):
            point = space.add_point(xyz(joint.point) * 1000, dxfattribs=attributes("Connections"))
            _identify(point, joint.connection.mark, None, joint.station)

    if len(space) == 0:
        raise Missing("DXF needs a working line, wire or location point in the selection")
    zoom.extents(space)
    doc.saveas(target)
