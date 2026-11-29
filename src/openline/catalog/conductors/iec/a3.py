"""IEC 61089, A3: Aluminium alloy A3."""

from openline.catalog._group import Group
from openline.conductors.designations import Code
from openline.conductors.iec import A3
from openline.conductors.strands import Round
from openline.materials import AluminumA3
from openline.units import mm

_entries: dict[str, A3] = {}

CODE_16_7 = _entries["CODE_16_7"] = A3(
    code_words=(), designation=Code(16), wires=Round(AluminumA3, 7, mm(1.84))
)

CODE_25_7 = _entries["CODE_25_7"] = A3(
    code_words=(), designation=Code(25), wires=Round(AluminumA3, 7, mm(2.3))
)

CODE_40_7 = _entries["CODE_40_7"] = A3(
    code_words=(), designation=Code(40), wires=Round(AluminumA3, 7, mm(2.91))
)

CODE_63_7 = _entries["CODE_63_7"] = A3(
    code_words=(), designation=Code(63), wires=Round(AluminumA3, 7, mm(3.65))
)

CODE_100_19 = _entries["CODE_100_19"] = A3(
    code_words=(), designation=Code(100), wires=Round(AluminumA3, 19, mm(2.79))
)

CODE_125_19 = _entries["CODE_125_19"] = A3(
    code_words=(), designation=Code(125), wires=Round(AluminumA3, 19, mm(3.12))
)

CODE_160_19 = _entries["CODE_160_19"] = A3(
    code_words=(), designation=Code(160), wires=Round(AluminumA3, 19, mm(3.53))
)

CODE_200_19 = _entries["CODE_200_19"] = A3(
    code_words=(), designation=Code(200), wires=Round(AluminumA3, 19, mm(3.95))
)

CODE_250_19 = _entries["CODE_250_19"] = A3(
    code_words=(), designation=Code(250), wires=Round(AluminumA3, 19, mm(4.41))
)

CODE_315_37 = _entries["CODE_315_37"] = A3(
    code_words=(), designation=Code(315), wires=Round(AluminumA3, 37, mm(3.55))
)

CODE_400_37 = _entries["CODE_400_37"] = A3(
    code_words=(), designation=Code(400), wires=Round(AluminumA3, 37, mm(4))
)

CODE_450_37 = _entries["CODE_450_37"] = A3(
    code_words=(), designation=Code(450), wires=Round(AluminumA3, 37, mm(4.24))
)

CODE_500_37 = _entries["CODE_500_37"] = A3(
    code_words=(), designation=Code(500), wires=Round(AluminumA3, 37, mm(4.47))
)

CODE_560_61 = _entries["CODE_560_61"] = A3(
    code_words=(), designation=Code(560), wires=Round(AluminumA3, 61, mm(3.69))
)

CODE_630_61 = _entries["CODE_630_61"] = A3(
    code_words=(), designation=Code(630), wires=Round(AluminumA3, 61, mm(3.91))
)

CODE_710_61 = _entries["CODE_710_61"] = A3(
    code_words=(), designation=Code(710), wires=Round(AluminumA3, 61, mm(4.15))
)

CODE_800_61 = _entries["CODE_800_61"] = A3(
    code_words=(), designation=Code(800), wires=Round(AluminumA3, 61, mm(4.4))
)

CODE_900_91 = _entries["CODE_900_91"] = A3(
    code_words=(), designation=Code(900), wires=Round(AluminumA3, 91, mm(3.83))
)

CODE_1000_91 = _entries["CODE_1000_91"] = A3(
    code_words=(), designation=Code(1000), wires=Round(AluminumA3, 91, mm(4.03))
)

CODE_1120_91 = _entries["CODE_1120_91"] = A3(
    code_words=(), designation=Code(1120), wires=Round(AluminumA3, 91, mm(4.27))
)


group = Group("conductors.iec.a3", A3, __file__, _entries)
