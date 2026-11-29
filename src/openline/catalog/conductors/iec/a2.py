"""IEC 61089, A2: Aluminium alloy A2."""

from openline.catalog._group import Group
from openline.conductors.designations import Code
from openline.conductors.iec import A2
from openline.conductors.strands import Round
from openline.materials import AluminumA2
from openline.units import mm

_entries: dict[str, A2] = {}

CODE_16_7 = _entries["CODE_16_7"] = A2(
    code_words=(), designation=Code(16), wires=Round(AluminumA2, 7, mm(1.83))
)

CODE_25_7 = _entries["CODE_25_7"] = A2(
    code_words=(), designation=Code(25), wires=Round(AluminumA2, 7, mm(2.29))
)

CODE_40_7 = _entries["CODE_40_7"] = A2(
    code_words=(), designation=Code(40), wires=Round(AluminumA2, 7, mm(2.89))
)

CODE_63_7 = _entries["CODE_63_7"] = A2(
    code_words=(), designation=Code(63), wires=Round(AluminumA2, 7, mm(3.63))
)

CODE_100_19 = _entries["CODE_100_19"] = A2(
    code_words=(), designation=Code(100), wires=Round(AluminumA2, 19, mm(2.78))
)

CODE_125_19 = _entries["CODE_125_19"] = A2(
    code_words=(), designation=Code(125), wires=Round(AluminumA2, 19, mm(3.1))
)

CODE_160_19 = _entries["CODE_160_19"] = A2(
    code_words=(), designation=Code(160), wires=Round(AluminumA2, 19, mm(3.51))
)

CODE_200_19 = _entries["CODE_200_19"] = A2(
    code_words=(), designation=Code(200), wires=Round(AluminumA2, 19, mm(3.93))
)

CODE_250_19 = _entries["CODE_250_19"] = A2(
    code_words=(), designation=Code(250), wires=Round(AluminumA2, 19, mm(4.39))
)

CODE_315_37 = _entries["CODE_315_37"] = A2(
    code_words=(), designation=Code(315), wires=Round(AluminumA2, 37, mm(3.53))
)

CODE_400_37 = _entries["CODE_400_37"] = A2(
    code_words=(), designation=Code(400), wires=Round(AluminumA2, 37, mm(3.98))
)

CODE_450_37 = _entries["CODE_450_37"] = A2(
    code_words=(), designation=Code(450), wires=Round(AluminumA2, 37, mm(4.22))
)

CODE_500_37 = _entries["CODE_500_37"] = A2(
    code_words=(), designation=Code(500), wires=Round(AluminumA2, 37, mm(4.45))
)

CODE_560_61 = _entries["CODE_560_61"] = A2(
    code_words=(), designation=Code(560), wires=Round(AluminumA2, 61, mm(3.67))
)

CODE_630_61 = _entries["CODE_630_61"] = A2(
    code_words=(), designation=Code(630), wires=Round(AluminumA2, 61, mm(3.89))
)

CODE_710_61 = _entries["CODE_710_61"] = A2(
    code_words=(), designation=Code(710), wires=Round(AluminumA2, 61, mm(4.13))
)

CODE_800_61 = _entries["CODE_800_61"] = A2(
    code_words=(), designation=Code(800), wires=Round(AluminumA2, 61, mm(4.38))
)

CODE_900_91 = _entries["CODE_900_91"] = A2(
    code_words=(), designation=Code(900), wires=Round(AluminumA2, 91, mm(3.81))
)

CODE_1000_91 = _entries["CODE_1000_91"] = A2(
    code_words=(), designation=Code(1000), wires=Round(AluminumA2, 91, mm(4.01))
)

CODE_1120_91 = _entries["CODE_1120_91"] = A2(
    code_words=(), designation=Code(1120), wires=Round(AluminumA2, 91, mm(4.25))
)

CODE_1250_91 = _entries["CODE_1250_91"] = A2(
    code_words=(), designation=Code(1250), wires=Round(AluminumA2, 91, mm(4.49))
)


group = Group("conductors.iec.a2", A2, __file__, _entries)
