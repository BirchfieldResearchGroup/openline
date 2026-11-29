"""Insulator strings known by their length alone."""

from openline.catalog._group import Group
from openline.hardware import InsulatorString
from openline.structures.supports import Hold
from openline.units import kv, m, mm

_entries: dict[str, InsulatorString] = {}

SUSPENSION_110_2150 = _entries["SUSPENSION_110_2150"] = InsulatorString(
    voltage=kv(110), hold=Hold.SUSPENSION, design_length=m(2.15)
)
SUSPENSION_400_4060 = _entries["SUSPENSION_400_4060"] = InsulatorString(
    voltage=kv(400), hold=Hold.SUSPENSION, design_length=mm(4060)
)


group = Group("hardware.insulator_string", InsulatorString, __file__, _entries)
