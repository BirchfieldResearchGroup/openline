"""Composite strain strings."""

from openline.catalog._group import Group
from openline.hardware import CompositeString
from openline.structures.supports import Hold
from openline.units import kv, m

_entries: dict[str, CompositeString] = {}

STRAIN_110_3650 = _entries["STRAIN_110_3650"] = CompositeString(
    voltage=kv(110), hold=Hold.STRAIN, design_length=m(3.65)
)
STRAIN_380_6500 = _entries["STRAIN_380_6500"] = CompositeString(
    voltage=kv(380), hold=Hold.STRAIN, design_length=m(6.50)
)


group = Group("hardware.composite_string", CompositeString, __file__, _entries)
