"""IEC 61089, A1: Aluminium A1."""

from openline.catalog._group import Group
from openline.conductors.designations import Code
from openline.conductors.iec import A1
from openline.conductors.strands import Round
from openline.materials import AluminumA1
from openline.units import mm

_entries: dict[str, A1] = {}

CODE_10_7 = _entries["CODE_10_7"] = A1(
    code_words=(), designation=Code(10), wires=Round(AluminumA1, 7, mm(1.35))
)

CODE_16_7 = _entries["CODE_16_7"] = A1(
    code_words=(), designation=Code(16), wires=Round(AluminumA1, 7, mm(1.71))
)

CODE_25_7 = _entries["CODE_25_7"] = A1(
    code_words=(), designation=Code(25), wires=Round(AluminumA1, 7, mm(2.13))
)

CODE_40_7 = _entries["CODE_40_7"] = A1(
    code_words=(), designation=Code(40), wires=Round(AluminumA1, 7, mm(2.7))
)

CODE_63_7 = _entries["CODE_63_7"] = A1(
    code_words=(), designation=Code(63), wires=Round(AluminumA1, 7, mm(3.39))
)

CODE_100_19 = _entries["CODE_100_19"] = A1(
    code_words=(), designation=Code(100), wires=Round(AluminumA1, 19, mm(2.59))
)

CODE_125_19 = _entries["CODE_125_19"] = A1(
    code_words=(), designation=Code(125), wires=Round(AluminumA1, 19, mm(2.89))
)

CODE_160_19 = _entries["CODE_160_19"] = A1(
    code_words=(), designation=Code(160), wires=Round(AluminumA1, 19, mm(3.27))
)

CODE_200_19 = _entries["CODE_200_19"] = A1(
    code_words=(), designation=Code(200), wires=Round(AluminumA1, 19, mm(3.66))
)

CODE_250_19 = _entries["CODE_250_19"] = A1(
    code_words=(), designation=Code(250), wires=Round(AluminumA1, 19, mm(4.09))
)

CODE_315_37 = _entries["CODE_315_37"] = A1(
    code_words=(), designation=Code(315), wires=Round(AluminumA1, 37, mm(3.29))
)

CODE_400_37 = _entries["CODE_400_37"] = A1(
    code_words=(), designation=Code(400), wires=Round(AluminumA1, 37, mm(3.71))
)

CODE_450_37 = _entries["CODE_450_37"] = A1(
    code_words=(), designation=Code(450), wires=Round(AluminumA1, 37, mm(3.94))
)

CODE_500_37 = _entries["CODE_500_37"] = A1(
    code_words=(), designation=Code(500), wires=Round(AluminumA1, 37, mm(4.15))
)

CODE_560_37 = _entries["CODE_560_37"] = A1(
    code_words=(), designation=Code(560), wires=Round(AluminumA1, 37, mm(4.39))
)

CODE_630_61 = _entries["CODE_630_61"] = A1(
    code_words=(), designation=Code(630), wires=Round(AluminumA1, 61, mm(3.63))
)

CODE_710_61 = _entries["CODE_710_61"] = A1(
    code_words=(), designation=Code(710), wires=Round(AluminumA1, 61, mm(3.85))
)

CODE_800_61 = _entries["CODE_800_61"] = A1(
    code_words=(), designation=Code(800), wires=Round(AluminumA1, 61, mm(4.09))
)

CODE_900_61 = _entries["CODE_900_61"] = A1(
    code_words=(), designation=Code(900), wires=Round(AluminumA1, 61, mm(4.33))
)

CODE_1000_61 = _entries["CODE_1000_61"] = A1(
    code_words=(), designation=Code(1000), wires=Round(AluminumA1, 61, mm(4.57))
)

CODE_1120_91 = _entries["CODE_1120_91"] = A1(
    code_words=(), designation=Code(1120), wires=Round(AluminumA1, 91, mm(3.96))
)

CODE_1250_91 = _entries["CODE_1250_91"] = A1(
    code_words=(), designation=Code(1250), wires=Round(AluminumA1, 91, mm(4.18))
)

CODE_1400_91 = _entries["CODE_1400_91"] = A1(
    code_words=(), designation=Code(1400), wires=Round(AluminumA1, 91, mm(4.43))
)

CODE_1500_91 = _entries["CODE_1500_91"] = A1(
    code_words=(), designation=Code(1500), wires=Round(AluminumA1, 91, mm(4.58))
)


group = Group("conductors.iec.a1", A1, __file__, _entries)
