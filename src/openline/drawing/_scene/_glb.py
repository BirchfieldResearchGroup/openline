"""Write a single-buffer glTF 2.0 scene. All placement up to the root is Z-up."""

import json
import math
import struct
from typing import Any

import numpy as np

from openline.geometry import Item
from openline.hardware import Armour, Ring, Spacer
from openline.structures.attachments import AtJoint, Stay
from openline.structures.sections import Circle, EqualAngle, Pipe, Rectangle
from openline.structures.solids import Bolt, Cylinder, Revolution, Tube
from openline.structures.spatial import Array, xyz

from ._materials import Finish, finish
from ._mesh import Mesher, Placed
from ._primitives import Indices
from ._selection import Index, Joint, Key

type Object = dict[str, Any]


def _linear(byte: int) -> float:
    s = byte / 255
    return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4


class _Asset:
    """Share identical accessors and meshes, including between the two installations."""

    def __init__(self) -> None:
        self.nodes: list[Object] = []
        self.materials: list[Object] = []
        self.meshes: list[Object] = []
        self.views: list[Object] = []
        self.accessors: list[Object] = []
        self.binary = bytearray()
        self._materials: dict[Finish, int] = {}
        self._data: dict[tuple[str, int, bytes], int] = {}
        self._meshes: dict[tuple[int, int | None, int | None, int], int] = {}

    def node(self, info: Object, parent: int | None = None) -> int:
        index = len(self.nodes)
        if parent is not None:
            self.nodes[parent].setdefault("children", []).append(index)
        self.nodes.append(info)
        return index

    def material(self, style: Finish) -> int:
        if style not in self._materials:
            rgb = [_linear((style.color >> shift) & 255) for shift in (16, 8, 0)]
            self._materials[style] = len(self.materials)
            self.materials.append(
                {
                    "name": style.name,
                    "pbrMetallicRoughness": {
                        "baseColorFactor": [*rgb, 1.0],
                        "metallicFactor": style.metal,
                        "roughnessFactor": style.roughness,
                    },
                }
            )
        return self._materials[style]

    def accessor(self, role: str, values: Array | Indices) -> int:
        index = role == "indices"
        if index:
            small = values.max() < 65535
            data = values.astype("<u2" if small else "<u4").ravel()
            component = 5123 if small else 5125
        else:
            data = values.astype("<f4")
            component = 5126
        key = (role, component, data.tobytes())
        if key in self._data:
            return self._data[key]
        block = key[2]
        record: Object = {
            "bufferView": len(self.views),
            "componentType": component,
            "count": len(data),
            "type": "SCALAR" if index else "VEC3",
        }
        if role == "POSITION":
            record.update(min=data.min(axis=0).tolist(), max=data.max(axis=0).tolist())
        self.views.append(
            {
                "buffer": 0,
                "byteOffset": len(self.binary),
                "byteLength": len(block),
                "target": 34963 if index else 34962,
            }
        )
        self.binary.extend(block)
        self.binary.extend(b"\0" * (-len(block) % 4))
        self._data[key] = len(self.accessors)
        self.accessors.append(record)
        return self._data[key]

    def attach(self, node: int, placed: Placed, style: Finish) -> None:
        shape = placed.mesh
        position = self.accessor("POSITION", shape.points)
        normal = None if shape.normals is None else self.accessor("NORMAL", shape.normals)
        indices = None if shape.triangles is None else self.accessor("indices", shape.triangles)
        material = self.material(style)
        key = position, normal, indices, material
        if key not in self._meshes:
            attrs = {"POSITION": position}
            primitive: Object = {"attributes": attrs, "material": material}
            if normal is not None:
                attrs["NORMAL"] = normal
            if indices is not None:
                primitive["indices"] = indices
            else:
                primitive["mode"] = 0 if len(shape.points) == 1 else 1
            self._meshes[key] = len(self.meshes)
            self.meshes.append({"primitives": [primitive]})
        target = self.nodes[node]
        target["mesh"] = self._meshes[key]
        if placed.axes is None:
            target["translation"] = placed.origin.tolist()
        else:
            transform = np.eye(4)
            transform[:3, :3] = placed.axes
            transform[:3, 3] = placed.origin
            target["matrix"] = transform.T.ravel().tolist()

    def pack(self, scene: Object) -> bytes:
        document = {
            "asset": {"version": "2.0", "generator": "OpenLine"},
            "scene": 0,
            "scenes": [scene],
            "nodes": self.nodes,
            "materials": self.materials,
            "meshes": self.meshes,
            "accessors": self.accessors,
            "bufferViews": self.views,
            "buffers": [{"byteLength": len(self.binary)}],
        }
        data = json.dumps(document, separators=(",", ":"), allow_nan=False).encode()
        data += b" " * (-len(data) % 4)
        size = 28 + len(data) + len(self.binary)
        return b"".join(
            (
                struct.pack("<4sIII4s", b"glTF", 2, size, len(data), b"JSON"),
                data,
                struct.pack("<I4s", len(self.binary), b"BIN\0"),
                self.binary,
            )
        )


def _properties(index: Index, items: tuple[Item, ...]) -> Object:
    first = items[0]
    info: Object = {"mark": first.mark, "name": first.name, "group": first.group}
    if first.station is not None:
        info["station"] = first.station.si
    if first.material is not None:
        info["material"] = first.material.__name__
    if first.owner is not None:
        info["owner"] = first.owner.name.lower()
    fitting = first.fitting
    if fitting is not None:
        properties: Object = {"kind": type(fitting).__name__}
        if isinstance(fitting, Ring):
            properties.update(purpose=fitting.purpose, tubeDiameter=fitting.tube_diameter.si)
        else:
            properties["wireDiameter"] = fitting.diameter.si
            if isinstance(fitting, Armour):
                properties["rodDiameter"] = fitting.rod_diameter.si
            if isinstance(fitting, Spacer):
                properties["count"] = fitting.bundle.count
                if fitting.bundle.spacing is not None:
                    properties["spacing"] = fitting.bundle.spacing.si
        info["fitting"] = properties
    if first.phase is not None:
        info["phase"] = first.phase
    piece = index.pieces.get(first.mark)
    shape = first.shape
    if piece is not None:
        info.update(cut=piece.cut.si, working=piece.working_length.si)
        info["role"] = piece.role.value
        if isinstance(piece.section, EqualAngle):
            info.update(leg=piece.section.leg.si, thickness=piece.section.thickness.si)
        elif isinstance(piece.section, Rectangle):
            info.update(width=piece.section.width.si, depth=piece.section.depth.si)
        elif isinstance(piece.section, Circle) and isinstance(shape, Revolution):
            info.update(diameter=piece.section.diameter.si)
            if isinstance(piece.section, Pipe):
                info["thickness"] = piece.section.thickness.si
            elif shape.profile[1][0] != shape.profile[2][0]:
                info["endDiameter"] = shape.profile[2][0].si * 2
    elif isinstance(shape, Bolt):
        info.update(diameter=shape.diameter.si, grip=shape.grip.si)
        if shape.pitch is not None:
            info["pitch"] = shape.pitch.si
    elif len(items) == 1:
        if isinstance(shape, Cylinder):
            info.update(diameter=2 * shape.radius.si, length=shape.start.distance(shape.end))
        elif isinstance(shape, Tube) and len(set(shape.radii)) == 1:
            info["diameter"] = 2 * shape.radii[0].si
        elif isinstance(shape, Revolution) and isinstance(section := shape.section, Pipe):
            info.update(
                diameter=section.diameter.si,
                thickness=section.thickness.si,
                length=shape.start.distance(shape.end),
            )
    part = index.components.get(first.mark)
    if part and part.support is not None:
        info["support"] = part.support
    if part and isinstance(part.attachment, AtJoint):
        info["anchor"] = part.attachment.joint
    if part and isinstance(part.attachment, Stay):
        info["anchor"] = part.attachment.joint
        if part.attachment.terminals is not None:
            info["terminals"] = part.attachment.terminals.si
        if part.attachment.ends is not None:
            info["ends"] = [
                {"path": e.path, "pin": e.pin.si, "bearing": e.bearing.si, "throat": e.throat.si}
                for e in part.attachment.ends
            ]
        core = part.attachment.core
        if core:
            info["core"] = {"diameter": core.diameter.si}
            if isinstance(core, Pipe):
                info["core"]["thickness"] = core.thickness.si
    wire = index.wires.get(first.mark)
    if wire is not None:
        info.update(sag=wire.sag.si, tension=wire.tension.si)
    return info


def _joint(placed: Joint, nodes: dict[Key, int]) -> Object:
    """Reference occurrence nodes directly, restricting edges to exported parts."""
    joint, station = placed.connection, placed.station

    def refs(marks: tuple[str, ...]) -> list[int]:
        return [nodes[m, station] for m in marks if (m, station) in nodes]

    members = []
    for end in joint.members:
        if (end.member, station) not in nodes:
            continue
        member: Object = {"node": nodes[end.member, station], "at": end.at}
        if end.reinforcement and (end.reinforcement, station) in nodes:
            member["reinforcement"] = nodes[end.reinforcement, station]
        if end.welds:
            shift = xyz(placed.point) - xyz(joint.point)
            member["welds"] = [
                {
                    "start": (xyz(run.start) + shift).tolist(),
                    "end": (xyz(run.end) + shift).tolist(),
                    "throat": run.throat.si,
                }
                for run in end.welds
            ]
        members.append(member)
    record: Object = {
        "mark": joint.mark,
        "name": joint.name,
        "point": xyz(placed.point).tolist(),
        "members": members,
        "parts": refs(joint.parts),
        "boltGroups": [
            {"members": refs(g.members), "parts": refs(g.parts), "bolts": bolts}
            for g in joint.bolt_groups
            if (bolts := refs(g.bolts))
        ],
    }
    if station is not None:
        record["station"] = station.si
    if any(k not in nodes for k in placed.participants):
        record["partial"] = True
    return record


def encode(index: Index, keys: tuple[Key, ...], tolerance: float) -> bytes:
    asset = _Asset()
    mesher = Mesher(tolerance)
    # One right-handed rotation maps (across, along, up) to (across, up, -along).
    q = math.sqrt(0.5)
    root = asset.node({"name": index.title, "rotation": [-q, 0, 0, q]})
    groups: dict[tuple[int, str], int] = {}
    nodes: dict[Key, int] = {}
    for key in keys:
        items = index.parts[key]
        item = items[0]
        parent = root
        for label in index.path(item):
            group = parent, label
            if group not in groups:
                groups[group] = asset.node({"name": label}, parent)
            parent = groups[group]
        info = _properties(index, items)
        node = asset.node({"name": item.mark, "extras": {"openline": info}}, parent)
        nodes[key] = node
        for i, part in enumerate(items):
            target = node
            if len(items) > 1:
                target = asset.node({"name": f"{item.mark}/{i + 1}"}, node)
            placement = mesher.place(part, index.wires.get(part.mark), i)
            style = finish(part)
            asset.attach(target, placement, style)

    metadata: Object = {
        "connections": [
            _joint(j, nodes) for j in index.joints if any(k in nodes for k in j.participants)
        ],
    }
    if index.span is not None:
        metadata["span"] = index.span.si
    return asset.pack({"name": index.title, "nodes": [root], "extras": {"openline": metadata}})
