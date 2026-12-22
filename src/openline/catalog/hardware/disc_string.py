"""Disc strings for overhead transmission lines."""

from openline.catalog._group import Group
from openline.hardware import DiscString, Fittings
from openline.materials import Glass
from openline.structures.supports import Hold
from openline.units import Length, ft_in, inch, kv, m, mm

_entries: dict[str, DiscString] = {}

_SPACING = inch(5.75)
_DIAMETER = inch(10.75)
_NAMES = ("TM-1A", "TM-1B", "TM-2A", "TM-2B")


def _row(voltage: float, discs: int, *design_lengths: Length) -> tuple[DiscString, ...]:
    """The tangent strings of one voltage class, TM-1A to TM-2B."""
    return tuple(
        DiscString(
            name=name,
            voltage=kv(voltage),
            hold=Hold.SUSPENSION,
            discs=discs,
            diameter=_DIAMETER,
            length=discs * _SPACING,
            design_length=design_length,
        )
        for name, design_length in zip(_NAMES, design_lengths, strict=True)
    )


TM_1A_34, TM_1B_34, TM_2A_34, TM_2B_34 = _row(
    34.5, 3, ft_in(2, 0), ft_in(2, 1), ft_in(2, 2), ft_in(2, 3)
)
_entries.update(
    {"TM_1A_34": TM_1A_34, "TM_1B_34": TM_1B_34, "TM_2A_34": TM_2A_34, "TM_2B_34": TM_2B_34}
)
TM_1A_46, TM_1B_46, TM_2A_46, TM_2B_46 = _row(
    46, 3, ft_in(2, 0), ft_in(2, 1), ft_in(2, 2), ft_in(2, 3)
)
_entries.update(
    {"TM_1A_46": TM_1A_46, "TM_1B_46": TM_1B_46, "TM_2A_46": TM_2A_46, "TM_2B_46": TM_2B_46}
)
TM_1A_69, TM_1B_69, TM_2A_69, TM_2B_69 = _row(
    69, 4, ft_in(2, 6), ft_in(2, 7), ft_in(2, 8), ft_in(2, 9)
)
_entries.update(
    {"TM_1A_69": TM_1A_69, "TM_1B_69": TM_1B_69, "TM_2A_69": TM_2A_69, "TM_2B_69": TM_2B_69}
)
TM_1A_115, TM_1B_115, TM_2A_115, TM_2B_115 = _row(
    115, 7, ft_in(3, 11), ft_in(4, 0), ft_in(4, 1), ft_in(4, 2)
)
_entries.update(
    {"TM_1A_115": TM_1A_115, "TM_1B_115": TM_1B_115, "TM_2A_115": TM_2A_115, "TM_2B_115": TM_2B_115}
)
TM_1A_138, TM_1B_138, TM_2A_138, TM_2B_138 = _row(
    138, 8, ft_in(4, 5), ft_in(4, 6), ft_in(4, 7), ft_in(4, 8)
)
_entries.update(
    {"TM_1A_138": TM_1A_138, "TM_1B_138": TM_1B_138, "TM_2A_138": TM_2A_138, "TM_2B_138": TM_2B_138}
)
TM_1A_161, TM_1B_161, TM_2A_161, TM_2B_161 = _row(
    161, 10, ft_in(5, 4), ft_in(5, 5), ft_in(5, 6), ft_in(5, 7)
)
_entries.update(
    {"TM_1A_161": TM_1A_161, "TM_1B_161": TM_1B_161, "TM_2A_161": TM_2A_161, "TM_2B_161": TM_2B_161}
)
TM_1A_230_12, TM_1B_230_12, TM_2A_230_12, TM_2B_230_12 = _row(
    230, 12, ft_in(6, 4), ft_in(6, 5), ft_in(6, 6), ft_in(6, 7)
)
_entries.update(
    {
        "TM_1A_230_12": TM_1A_230_12,
        "TM_1B_230_12": TM_1B_230_12,
        "TM_2A_230_12": TM_2A_230_12,
        "TM_2B_230_12": TM_2B_230_12,
    }
)
TM_1A_230_14, TM_1B_230_14, TM_2A_230_14, TM_2B_230_14 = _row(
    230, 14, ft_in(7, 3), ft_in(7, 4), ft_in(7, 5), ft_in(7, 6)
)
_entries.update(
    {
        "TM_1A_230_14": TM_1A_230_14,
        "TM_1B_230_14": TM_1B_230_14,
        "TM_2A_230_14": TM_2A_230_14,
        "TM_2B_230_14": TM_2B_230_14,
    }
)

SUSPENSION_345_18 = _entries["SUSPENSION_345_18"] = DiscString(
    voltage=kv(345),
    hold=Hold.SUSPENSION,
    discs=18,
    diameter=inch(10.5),
    length=18 * _SPACING,
    design_length=inch(122),
)

SUSPENSION_400_24 = _entries["SUSPENSION_400_24"] = DiscString(
    voltage=kv(400),
    hold=Hold.SUSPENSION,
    discs=24,
    design_length=m(6),
)
STRAIN_400_22 = _entries["STRAIN_400_22"] = DiscString(
    voltage=kv(400),
    hold=Hold.STRAIN,
    discs=22,
    design_length=m(7.6),
)

SUSPENSION_765_34 = _entries["SUSPENSION_765_34"] = DiscString(
    voltage=kv(765), hold=Hold.SUSPENSION, discs=34, diameter=inch(8), length=ft_in(15, 4)
)

SUSPENSION_765_35 = _entries["SUSPENSION_765_35"] = DiscString(
    voltage=kv(765),
    hold=Hold.SUSPENSION,
    discs=35,
    diameter=mm(280),
    length=35 * mm(170),
    fittings=Fittings(mm(720), mm(270)),
    material=Glass,
)

group = Group("hardware.disc_string", DiscString, __file__, _entries)
