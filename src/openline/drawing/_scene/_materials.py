"""Display finishes, separate from the specified material and grade."""

from typing import NamedTuple

from openline import materials as mat
from openline.geometry import Item
from openline.structures.schedule import Bolt, Revolution


class Finish(NamedTuple):
    name: str
    color: int
    metal: float
    roughness: float


_STEEL = Finish("Galvanized steel", 0x63869A, 0.42, 0.46)
_BASE = (
    (mat.Steel, _STEEL),
    (mat.Aluminum, Finish("Aluminum", 0xADBCC7, 0.58, 0.35)),
    (mat.Copper, Finish("Copper", 0xC16C43, 0.6, 0.4)),
    (mat.Concrete, Finish("Concrete", 0xA5ACB0, 0.0, 0.92)),
    (mat.Glass, Finish("Glass", 0x119787, 0.05, 0.19)),
    (mat.Porcelain, Finish("Porcelain", 0xE3E9E8, 0.0, 0.25)),
    (mat.Wood, Finish("Wood", 0xA57A52, 0.0, 0.85)),
)
_GROUPS = {
    "Conductors": Finish("Phase wire", 0xCE651E, 0.25, 0.48),
    "ShieldWires": Finish("Shield", 0x4266A0, 0.32, 0.46),
    "Gussets": Finish("Plate", 0x7C97AA, 0.36, 0.48),
    "Accessories": Finish("Accessory", 0xAF5320, 0.1, 0.52),
    "Insulators": Finish("Insulator", 0x16867C, 0.05, 0.31),
}
_HOUSING = Finish("Insulated housing", 0xDAE1DD, 0.0, 0.36)
_BOLT = Finish("Fastener", 0x405C6B, 0.46, 0.43)
_UNKNOWN = Finish("Unspecified", 0x587487, 0.0, 0.6)


def finish(item: Item) -> Finish:
    if isinstance(item.shape, Bolt):
        return _BOLT
    if item.group == "Stays" and item.material is None:
        return _HOUSING if isinstance(item.shape, Revolution) else _STEEL
    if item.group in _GROUPS and (item.material is None or issubclass(item.material, mat.Steel)):
        return _GROUPS[item.group]
    if item.material is not None:
        for base, style in _BASE:
            if issubclass(item.material, base):
                return style
    return _UNKNOWN
