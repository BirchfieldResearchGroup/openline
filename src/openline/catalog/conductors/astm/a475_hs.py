"""ASTM A475, High-Strength: Zinc-coated steel wire strand."""

from openline.catalog._group import Group
from openline.conductors.astm import A475_HS
from openline.conductors.designations import Inch
from openline.conductors.strands import Round
from openline.materials import SteelHS
from openline.units import inch

_entries: dict[str, A475_HS] = {}

IN_3_8 = _entries["IN_3_8"] = A475_HS(
    code_words=(), designation=Inch("3/8"), wires=Round(SteelHS, 7, inch(0.120))
)

IN_7_16 = _entries["IN_7_16"] = A475_HS(
    code_words=(), designation=Inch("7/16"), wires=Round(SteelHS, 7, inch(0.145))
)

IN_1_2 = _entries["IN_1_2"] = A475_HS(
    code_words=(), designation=Inch("1/2"), wires=Round(SteelHS, 7, inch(0.165))
)


group = Group("conductors.astm.a475_hs", A475_HS, __file__, _entries)
