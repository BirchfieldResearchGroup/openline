"""ASTM B524: ACAR, aluminum 1350 around aluminum alloy 6201-T81."""

from openline.catalog._group import Group
from openline.conductors.astm import B524
from openline.conductors.designations import Kcmil, Mm2
from openline.conductors.strands import Round
from openline.materials import Aluminum1350H19, Aluminum6201T81
from openline.units import inch, mm

_entries: dict[str, B524] = {}

KCMIL_30_58_4_3 = _entries["KCMIL_30_58_4_3"] = B524(
    code_words=(),
    designation=Kcmil(30.58),
    outer=Round(Aluminum1350H19, 4, inch(0.0661)),
    core=Round(Aluminum6201T81, 3, inch(0.0661)),
)

MM2_16_4_3 = _entries["MM2_16_4_3"] = B524(
    code_words=(),
    designation=Mm2(16),
    outer=Round(Aluminum1350H19, 4, mm(1.71)),
    core=Round(Aluminum6201T81, 3, mm(1.71)),
)

MM2_20_4_3 = _entries["MM2_20_4_3"] = B524(
    code_words=(),
    designation=Mm2(20),
    outer=Round(Aluminum1350H19, 4, mm(1.91)),
    core=Round(Aluminum6201T81, 3, mm(1.91)),
)

KCMIL_41_74_4_3 = _entries["KCMIL_41_74_4_3"] = B524(
    code_words=(),
    designation=Kcmil(41.74),
    outer=Round(Aluminum1350H19, 4, inch(0.0772)),
    core=Round(Aluminum6201T81, 3, inch(0.0772)),
)

KCMIL_48_69_4_3 = _entries["KCMIL_48_69_4_3"] = B524(
    code_words=(),
    designation=Kcmil(48.69),
    outer=Round(Aluminum1350H19, 4, inch(0.0834)),
    core=Round(Aluminum6201T81, 3, inch(0.0834)),
)

MM2_25_4_3 = _entries["MM2_25_4_3"] = B524(
    code_words=(),
    designation=Mm2(25),
    outer=Round(Aluminum1350H19, 4, mm(2.13)),
    core=Round(Aluminum6201T81, 3, mm(2.13)),
)

MM2_31_5_4_3 = _entries["MM2_31_5_4_3"] = B524(
    code_words=(),
    designation=Mm2(31.5),
    outer=Round(Aluminum1350H19, 4, mm(2.39)),
    core=Round(Aluminum6201T81, 3, mm(2.39)),
)

KCMIL_66_36_4_3 = _entries["KCMIL_66_36_4_3"] = B524(
    code_words=(),
    designation=Kcmil(66.36),
    outer=Round(Aluminum1350H19, 4, inch(0.0974)),
    core=Round(Aluminum6201T81, 3, inch(0.0974)),
)

KCMIL_77_47_4_3 = _entries["KCMIL_77_47_4_3"] = B524(
    code_words=(),
    designation=Kcmil(77.47),
    outer=Round(Aluminum1350H19, 4, inch(0.1052)),
    core=Round(Aluminum6201T81, 3, inch(0.1052)),
)

MM2_40_4_3 = _entries["MM2_40_4_3"] = B524(
    code_words=(),
    designation=Mm2(40),
    outer=Round(Aluminum1350H19, 4, mm(2.7)),
    core=Round(Aluminum6201T81, 3, mm(2.7)),
)

MM2_50_4_3 = _entries["MM2_50_4_3"] = B524(
    code_words=(),
    designation=Mm2(50),
    outer=Round(Aluminum1350H19, 4, mm(3.02)),
    core=Round(Aluminum6201T81, 3, mm(3.02)),
)

KCMIL_105_6_4_3 = _entries["KCMIL_105_6_4_3"] = B524(
    code_words=(),
    designation=Kcmil(105.6),
    outer=Round(Aluminum1350H19, 4, inch(0.1228)),
    core=Round(Aluminum6201T81, 3, inch(0.1228)),
)

KCMIL_123_3_4_3 = _entries["KCMIL_123_3_4_3"] = B524(
    code_words=(),
    designation=Kcmil(123.3),
    outer=Round(Aluminum1350H19, 4, inch(0.1327)),
    core=Round(Aluminum6201T81, 3, inch(0.1327)),
)

MM2_63_4_3 = _entries["MM2_63_4_3"] = B524(
    code_words=(),
    designation=Mm2(63),
    outer=Round(Aluminum1350H19, 4, mm(3.39)),
    core=Round(Aluminum6201T81, 3, mm(3.39)),
)

KCMIL_133_1_4_3 = _entries["KCMIL_133_1_4_3"] = B524(
    code_words=(),
    designation=Kcmil(133.1),
    outer=Round(Aluminum1350H19, 4, inch(0.1379)),
    core=Round(Aluminum6201T81, 3, inch(0.1379)),
)

KCMIL_155_4_4_3 = _entries["KCMIL_155_4_4_3"] = B524(
    code_words=(),
    designation=Kcmil(155.4),
    outer=Round(Aluminum1350H19, 4, inch(0.149)),
    core=Round(Aluminum6201T81, 3, inch(0.149)),
)

MM2_80_4_3 = _entries["MM2_80_4_3"] = B524(
    code_words=(),
    designation=Mm2(80),
    outer=Round(Aluminum1350H19, 4, mm(3.81)),
    core=Round(Aluminum6201T81, 3, mm(3.81)),
)

KCMIL_167_8_4_3 = _entries["KCMIL_167_8_4_3"] = B524(
    code_words=(),
    designation=Kcmil(167.8),
    outer=Round(Aluminum1350H19, 4, inch(0.1548)),
    core=Round(Aluminum6201T81, 3, inch(0.1548)),
)

KCMIL_195_7_4_3 = _entries["KCMIL_195_7_4_3"] = B524(
    code_words=(),
    designation=Kcmil(195.7),
    outer=Round(Aluminum1350H19, 4, inch(0.1672)),
    core=Round(Aluminum6201T81, 3, inch(0.1672)),
)

MM2_100_4_3 = _entries["MM2_100_4_3"] = B524(
    code_words=(),
    designation=Mm2(100),
    outer=Round(Aluminum1350H19, 4, mm(4.26)),
    core=Round(Aluminum6201T81, 3, mm(4.26)),
)

KCMIL_211_6_4_3 = _entries["KCMIL_211_6_4_3"] = B524(
    code_words=(),
    designation=Kcmil(211.6),
    outer=Round(Aluminum1350H19, 4, inch(0.1739)),
    core=Round(Aluminum6201T81, 3, inch(0.1739)),
)

MM2_112_4_3 = _entries["MM2_112_4_3"] = B524(
    code_words=(),
    designation=Mm2(112),
    outer=Round(Aluminum1350H19, 4, mm(4.51)),
    core=Round(Aluminum6201T81, 3, mm(4.51)),
)

KCMIL_246_9_4_3 = _entries["KCMIL_246_9_4_3"] = B524(
    code_words=(),
    designation=Kcmil(246.9),
    outer=Round(Aluminum1350H19, 4, inch(0.1878)),
    core=Round(Aluminum6201T81, 3, inch(0.1878)),
)

KCMIL_250_12_7 = _entries["KCMIL_250_12_7"] = B524(
    code_words=(),
    designation=Kcmil(250),
    outer=Round(Aluminum1350H19, 12, inch(0.1147)),
    core=Round(Aluminum6201T81, 7, inch(0.1147)),
)

KCMIL_250_15_4 = _entries["KCMIL_250_15_4"] = B524(
    code_words=(),
    designation=Kcmil(250),
    outer=Round(Aluminum1350H19, 15, inch(0.1147)),
    core=Round(Aluminum6201T81, 4, inch(0.1147)),
)

MM2_140_15_4 = _entries["MM2_140_15_4"] = B524(
    code_words=(),
    designation=Mm2(140),
    outer=Round(Aluminum1350H19, 15, mm(3.06)),
    core=Round(Aluminum6201T81, 4, mm(3.06)),
)

MM2_140_12_7 = _entries["MM2_140_12_7"] = B524(
    code_words=(),
    designation=Mm2(140),
    outer=Round(Aluminum1350H19, 12, mm(3.06)),
    core=Round(Aluminum6201T81, 7, mm(3.06)),
)

KCMIL_300_12_7 = _entries["KCMIL_300_12_7"] = B524(
    code_words=(),
    designation=Kcmil(300),
    outer=Round(Aluminum1350H19, 12, inch(0.1257)),
    core=Round(Aluminum6201T81, 7, inch(0.1257)),
)

KCMIL_300_15_4 = _entries["KCMIL_300_15_4"] = B524(
    code_words=(),
    designation=Kcmil(300),
    outer=Round(Aluminum1350H19, 15, inch(0.1257)),
    core=Round(Aluminum6201T81, 4, inch(0.1257)),
)

MM2_160_12_7 = _entries["MM2_160_12_7"] = B524(
    code_words=(),
    designation=Mm2(160),
    outer=Round(Aluminum1350H19, 12, mm(3.27)),
    core=Round(Aluminum6201T81, 7, mm(3.27)),
)

MM2_160_15_4 = _entries["MM2_160_15_4"] = B524(
    code_words=(),
    designation=Mm2(160),
    outer=Round(Aluminum1350H19, 15, mm(3.27)),
    core=Round(Aluminum6201T81, 4, mm(3.27)),
)

KCMIL_350_15_4 = _entries["KCMIL_350_15_4"] = B524(
    code_words=(),
    designation=Kcmil(350),
    outer=Round(Aluminum1350H19, 15, inch(0.1357)),
    core=Round(Aluminum6201T81, 4, inch(0.1357)),
)

KCMIL_350_12_7 = _entries["KCMIL_350_12_7"] = B524(
    code_words=(),
    designation=Kcmil(350),
    outer=Round(Aluminum1350H19, 12, inch(0.1357)),
    core=Round(Aluminum6201T81, 7, inch(0.1357)),
)

MM2_180_15_4 = _entries["MM2_180_15_4"] = B524(
    code_words=(),
    designation=Mm2(180),
    outer=Round(Aluminum1350H19, 15, mm(3.47)),
    core=Round(Aluminum6201T81, 4, mm(3.47)),
)

MM2_180_12_7 = _entries["MM2_180_12_7"] = B524(
    code_words=(),
    designation=Mm2(180),
    outer=Round(Aluminum1350H19, 12, mm(3.47)),
    core=Round(Aluminum6201T81, 7, mm(3.47)),
)

MM2_200_15_4 = _entries["MM2_200_15_4"] = B524(
    code_words=(),
    designation=Mm2(200),
    outer=Round(Aluminum1350H19, 15, mm(3.66)),
    core=Round(Aluminum6201T81, 4, mm(3.66)),
)

MM2_200_12_7 = _entries["MM2_200_12_7"] = B524(
    code_words=(),
    designation=Mm2(200),
    outer=Round(Aluminum1350H19, 12, mm(3.66)),
    core=Round(Aluminum6201T81, 7, mm(3.66)),
)

KCMIL_400_15_4 = _entries["KCMIL_400_15_4"] = B524(
    code_words=(),
    designation=Kcmil(400),
    outer=Round(Aluminum1350H19, 15, inch(0.1451)),
    core=Round(Aluminum6201T81, 4, inch(0.1451)),
)

KCMIL_400_12_7 = _entries["KCMIL_400_12_7"] = B524(
    code_words=(),
    designation=Kcmil(400),
    outer=Round(Aluminum1350H19, 12, inch(0.1451)),
    core=Round(Aluminum6201T81, 7, inch(0.1451)),
)

MM2_224_15_4 = _entries["MM2_224_15_4"] = B524(
    code_words=(),
    designation=Mm2(224),
    outer=Round(Aluminum1350H19, 15, mm(3.87)),
    core=Round(Aluminum6201T81, 4, mm(3.87)),
)

MM2_224_12_7 = _entries["MM2_224_12_7"] = B524(
    code_words=(),
    designation=Mm2(224),
    outer=Round(Aluminum1350H19, 12, mm(3.87)),
    core=Round(Aluminum6201T81, 7, mm(3.87)),
)

KCMIL_450_12_7 = _entries["KCMIL_450_12_7"] = B524(
    code_words=(),
    designation=Kcmil(450),
    outer=Round(Aluminum1350H19, 12, inch(0.1539)),
    core=Round(Aluminum6201T81, 7, inch(0.1539)),
)

KCMIL_450_15_4 = _entries["KCMIL_450_15_4"] = B524(
    code_words=(),
    designation=Kcmil(450),
    outer=Round(Aluminum1350H19, 15, inch(0.1539)),
    core=Round(Aluminum6201T81, 4, inch(0.1539)),
)

MM2_250_18_19 = _entries["MM2_250_18_19"] = B524(
    code_words=(),
    designation=Mm2(250),
    outer=Round(Aluminum1350H19, 18, mm(2.93)),
    core=Round(Aluminum6201T81, 19, mm(2.93)),
)

MM2_250_24_13 = _entries["MM2_250_24_13"] = B524(
    code_words=(),
    designation=Mm2(250),
    outer=Round(Aluminum1350H19, 24, mm(2.93)),
    core=Round(Aluminum6201T81, 13, mm(2.93)),
)

MM2_250_30_7 = _entries["MM2_250_30_7"] = B524(
    code_words=(),
    designation=Mm2(250),
    outer=Round(Aluminum1350H19, 30, mm(2.93)),
    core=Round(Aluminum6201T81, 7, mm(2.93)),
)

MM2_250_33_4 = _entries["MM2_250_33_4"] = B524(
    code_words=(),
    designation=Mm2(250),
    outer=Round(Aluminum1350H19, 33, mm(2.93)),
    core=Round(Aluminum6201T81, 4, mm(2.93)),
)

MM2_250_15_4 = _entries["MM2_250_15_4"] = B524(
    code_words=(),
    designation=Mm2(250),
    outer=Round(Aluminum1350H19, 15, mm(4.09)),
    core=Round(Aluminum6201T81, 4, mm(4.09)),
)

MM2_250_12_7 = _entries["MM2_250_12_7"] = B524(
    code_words=(),
    designation=Mm2(250),
    outer=Round(Aluminum1350H19, 12, mm(4.09)),
    core=Round(Aluminum6201T81, 7, mm(4.09)),
)

KCMIL_500_18_19 = _entries["KCMIL_500_18_19"] = B524(
    code_words=(),
    designation=Kcmil(500),
    outer=Round(Aluminum1350H19, 18, inch(0.1162)),
    core=Round(Aluminum6201T81, 19, inch(0.1162)),
)

KCMIL_500_30_7 = _entries["KCMIL_500_30_7"] = B524(
    code_words=(),
    designation=Kcmil(500),
    outer=Round(Aluminum1350H19, 30, inch(0.1162)),
    core=Round(Aluminum6201T81, 7, inch(0.1162)),
)

KCMIL_500_24_13 = _entries["KCMIL_500_24_13"] = B524(
    code_words=(),
    designation=Kcmil(500),
    outer=Round(Aluminum1350H19, 24, inch(0.1162)),
    core=Round(Aluminum6201T81, 13, inch(0.1162)),
)

KCMIL_500_33_4 = _entries["KCMIL_500_33_4"] = B524(
    code_words=(),
    designation=Kcmil(500),
    outer=Round(Aluminum1350H19, 33, inch(0.1162)),
    core=Round(Aluminum6201T81, 4, inch(0.1162)),
)

KCMIL_500_12_7 = _entries["KCMIL_500_12_7"] = B524(
    code_words=(),
    designation=Kcmil(500),
    outer=Round(Aluminum1350H19, 12, inch(0.1622)),
    core=Round(Aluminum6201T81, 7, inch(0.1622)),
)

KCMIL_500_15_4 = _entries["KCMIL_500_15_4"] = B524(
    code_words=(),
    designation=Kcmil(500),
    outer=Round(Aluminum1350H19, 15, inch(0.1622)),
    core=Round(Aluminum6201T81, 4, inch(0.1622)),
)

KCMIL_503_6_15_4 = _entries["KCMIL_503_6_15_4"] = B524(
    code_words=(),
    designation=Kcmil(503.6),
    outer=Round(Aluminum1350H19, 15, inch(0.1628)),
    core=Round(Aluminum6201T81, 4, inch(0.1628)),
)

KCMIL_550_15_4 = _entries["KCMIL_550_15_4"] = B524(
    code_words=(),
    designation=Kcmil(550),
    outer=Round(Aluminum1350H19, 15, inch(0.1701)),
    core=Round(Aluminum6201T81, 4, inch(0.1701)),
)

KCMIL_550_12_7 = _entries["KCMIL_550_12_7"] = B524(
    code_words=(),
    designation=Kcmil(550),
    outer=Round(Aluminum1350H19, 12, inch(0.1701)),
    core=Round(Aluminum6201T81, 7, inch(0.1701)),
)

KCMIL_550_30_7 = _entries["KCMIL_550_30_7"] = B524(
    code_words=(),
    designation=Kcmil(550),
    outer=Round(Aluminum1350H19, 30, inch(0.1219)),
    core=Round(Aluminum6201T81, 7, inch(0.1219)),
)

KCMIL_550_33_4 = _entries["KCMIL_550_33_4"] = B524(
    code_words=(),
    designation=Kcmil(550),
    outer=Round(Aluminum1350H19, 33, inch(0.1219)),
    core=Round(Aluminum6201T81, 4, inch(0.1219)),
)

KCMIL_550_18_19 = _entries["KCMIL_550_18_19"] = B524(
    code_words=(),
    designation=Kcmil(550),
    outer=Round(Aluminum1350H19, 18, inch(0.1219)),
    core=Round(Aluminum6201T81, 19, inch(0.1219)),
)

KCMIL_550_24_13 = _entries["KCMIL_550_24_13"] = B524(
    code_words=(),
    designation=Kcmil(550),
    outer=Round(Aluminum1350H19, 24, inch(0.1219)),
    core=Round(Aluminum6201T81, 13, inch(0.1219)),
)

MM2_280_18_19 = _entries["MM2_280_18_19"] = B524(
    code_words=(),
    designation=Mm2(280),
    outer=Round(Aluminum1350H19, 18, mm(3.1)),
    core=Round(Aluminum6201T81, 19, mm(3.1)),
)

MM2_280_24_13 = _entries["MM2_280_24_13"] = B524(
    code_words=(),
    designation=Mm2(280),
    outer=Round(Aluminum1350H19, 24, mm(3.1)),
    core=Round(Aluminum6201T81, 13, mm(3.1)),
)

MM2_280_30_7 = _entries["MM2_280_30_7"] = B524(
    code_words=(),
    designation=Mm2(280),
    outer=Round(Aluminum1350H19, 30, mm(3.1)),
    core=Round(Aluminum6201T81, 7, mm(3.1)),
)

MM2_280_33_4 = _entries["MM2_280_33_4"] = B524(
    code_words=(),
    designation=Mm2(280),
    outer=Round(Aluminum1350H19, 33, mm(3.1)),
    core=Round(Aluminum6201T81, 4, mm(3.1)),
)

MM2_280_12_7 = _entries["MM2_280_12_7"] = B524(
    code_words=(),
    designation=Mm2(280),
    outer=Round(Aluminum1350H19, 12, mm(4.33)),
    core=Round(Aluminum6201T81, 7, mm(4.33)),
)

MM2_280_15_4 = _entries["MM2_280_15_4"] = B524(
    code_words=(),
    designation=Mm2(280),
    outer=Round(Aluminum1350H19, 15, mm(4.33)),
    core=Round(Aluminum6201T81, 4, mm(4.33)),
)

KCMIL_587_2_15_4 = _entries["KCMIL_587_2_15_4"] = B524(
    code_words=(),
    designation=Kcmil(587.2),
    outer=Round(Aluminum1350H19, 15, inch(0.1758)),
    core=Round(Aluminum6201T81, 4, inch(0.1758)),
)

KCMIL_600_18_19 = _entries["KCMIL_600_18_19"] = B524(
    code_words=(),
    designation=Kcmil(600),
    outer=Round(Aluminum1350H19, 18, inch(0.1273)),
    core=Round(Aluminum6201T81, 19, inch(0.1273)),
)

KCMIL_600_24_13 = _entries["KCMIL_600_24_13"] = B524(
    code_words=(),
    designation=Kcmil(600),
    outer=Round(Aluminum1350H19, 24, inch(0.1273)),
    core=Round(Aluminum6201T81, 13, inch(0.1273)),
)

KCMIL_600_30_7 = _entries["KCMIL_600_30_7"] = B524(
    code_words=(),
    designation=Kcmil(600),
    outer=Round(Aluminum1350H19, 30, inch(0.1273)),
    core=Round(Aluminum6201T81, 7, inch(0.1273)),
)

KCMIL_600_33_4 = _entries["KCMIL_600_33_4"] = B524(
    code_words=(),
    designation=Kcmil(600),
    outer=Round(Aluminum1350H19, 33, inch(0.1273)),
    core=Round(Aluminum6201T81, 4, inch(0.1273)),
)

KCMIL_600_12_7 = _entries["KCMIL_600_12_7"] = B524(
    code_words=(),
    designation=Kcmil(600),
    outer=Round(Aluminum1350H19, 12, inch(0.1777)),
    core=Round(Aluminum6201T81, 7, inch(0.1777)),
)

KCMIL_600_15_4 = _entries["KCMIL_600_15_4"] = B524(
    code_words=(),
    designation=Kcmil(600),
    outer=Round(Aluminum1350H19, 15, inch(0.1777)),
    core=Round(Aluminum6201T81, 4, inch(0.1777)),
)

MM2_315_18_19 = _entries["MM2_315_18_19"] = B524(
    code_words=(),
    designation=Mm2(315),
    outer=Round(Aluminum1350H19, 18, mm(3.29)),
    core=Round(Aluminum6201T81, 19, mm(3.29)),
)

MM2_315_24_13 = _entries["MM2_315_24_13"] = B524(
    code_words=(),
    designation=Mm2(315),
    outer=Round(Aluminum1350H19, 24, mm(3.29)),
    core=Round(Aluminum6201T81, 13, mm(3.29)),
)

MM2_315_30_7 = _entries["MM2_315_30_7"] = B524(
    code_words=(),
    designation=Mm2(315),
    outer=Round(Aluminum1350H19, 30, mm(3.29)),
    core=Round(Aluminum6201T81, 7, mm(3.29)),
)

MM2_315_33_4 = _entries["MM2_315_33_4"] = B524(
    code_words=(),
    designation=Mm2(315),
    outer=Round(Aluminum1350H19, 33, mm(3.29)),
    core=Round(Aluminum6201T81, 4, mm(3.29)),
)

KCMIL_649_5_18_19 = _entries["KCMIL_649_5_18_19"] = B524(
    code_words=(),
    designation=Kcmil(649.5),
    outer=Round(Aluminum1350H19, 18, inch(0.1325)),
    core=Round(Aluminum6201T81, 19, inch(0.1325)),
)

KCMIL_650_24_13 = _entries["KCMIL_650_24_13"] = B524(
    code_words=(),
    designation=Kcmil(650),
    outer=Round(Aluminum1350H19, 24, inch(0.1325)),
    core=Round(Aluminum6201T81, 13, inch(0.1325)),
)

KCMIL_650_30_7 = _entries["KCMIL_650_30_7"] = B524(
    code_words=(),
    designation=Kcmil(650),
    outer=Round(Aluminum1350H19, 30, inch(0.1325)),
    core=Round(Aluminum6201T81, 7, inch(0.1325)),
)

KCMIL_650_33_4 = _entries["KCMIL_650_33_4"] = B524(
    code_words=(),
    designation=Kcmil(650),
    outer=Round(Aluminum1350H19, 33, inch(0.1325)),
    core=Round(Aluminum6201T81, 4, inch(0.1325)),
)

KCMIL_653_1_12_7 = _entries["KCMIL_653_1_12_7"] = B524(
    code_words=(),
    designation=Kcmil(653.1),
    outer=Round(Aluminum1350H19, 12, inch(0.1854)),
    core=Round(Aluminum6201T81, 7, inch(0.1854)),
)

KCMIL_700_18_19 = _entries["KCMIL_700_18_19"] = B524(
    code_words=(),
    designation=Kcmil(700),
    outer=Round(Aluminum1350H19, 18, inch(0.1375)),
    core=Round(Aluminum6201T81, 19, inch(0.1375)),
)

KCMIL_700_24_13 = _entries["KCMIL_700_24_13"] = B524(
    code_words=(),
    designation=Kcmil(700),
    outer=Round(Aluminum1350H19, 24, inch(0.1375)),
    core=Round(Aluminum6201T81, 13, inch(0.1375)),
)

KCMIL_700_30_7 = _entries["KCMIL_700_30_7"] = B524(
    code_words=(),
    designation=Kcmil(700),
    outer=Round(Aluminum1350H19, 30, inch(0.1375)),
    core=Round(Aluminum6201T81, 7, inch(0.1375)),
)

KCMIL_700_33_4 = _entries["KCMIL_700_33_4"] = B524(
    code_words=(),
    designation=Kcmil(700),
    outer=Round(Aluminum1350H19, 33, inch(0.1375)),
    core=Round(Aluminum6201T81, 4, inch(0.1375)),
)

MM2_355_18_19 = _entries["MM2_355_18_19"] = B524(
    code_words=(),
    designation=Mm2(355),
    outer=Round(Aluminum1350H19, 18, mm(3.5)),
    core=Round(Aluminum6201T81, 19, mm(3.5)),
)

MM2_355_24_13 = _entries["MM2_355_24_13"] = B524(
    code_words=(),
    designation=Mm2(355),
    outer=Round(Aluminum1350H19, 24, mm(3.5)),
    core=Round(Aluminum6201T81, 13, mm(3.5)),
)

MM2_355_30_7 = _entries["MM2_355_30_7"] = B524(
    code_words=(),
    designation=Mm2(355),
    outer=Round(Aluminum1350H19, 30, mm(3.5)),
    core=Round(Aluminum6201T81, 7, mm(3.5)),
)

MM2_355_33_4 = _entries["MM2_355_33_4"] = B524(
    code_words=(),
    designation=Mm2(355),
    outer=Round(Aluminum1350H19, 33, mm(3.5)),
    core=Round(Aluminum6201T81, 4, mm(3.5)),
)

KCMIL_739_8_18_19 = _entries["KCMIL_739_8_18_19"] = B524(
    code_words=(),
    designation=Kcmil(739.8),
    outer=Round(Aluminum1350H19, 18, inch(0.1414)),
    core=Round(Aluminum6201T81, 19, inch(0.1414)),
)

KCMIL_750_18_19 = _entries["KCMIL_750_18_19"] = B524(
    code_words=(),
    designation=Kcmil(750),
    outer=Round(Aluminum1350H19, 18, inch(0.1424)),
    core=Round(Aluminum6201T81, 19, inch(0.1424)),
)

KCMIL_750_24_13 = _entries["KCMIL_750_24_13"] = B524(
    code_words=(),
    designation=Kcmil(750),
    outer=Round(Aluminum1350H19, 24, inch(0.1424)),
    core=Round(Aluminum6201T81, 13, inch(0.1424)),
)

KCMIL_750_30_7 = _entries["KCMIL_750_30_7"] = B524(
    code_words=(),
    designation=Kcmil(750),
    outer=Round(Aluminum1350H19, 30, inch(0.1424)),
    core=Round(Aluminum6201T81, 7, inch(0.1424)),
)

KCMIL_750_33_4 = _entries["KCMIL_750_33_4"] = B524(
    code_words=(),
    designation=Kcmil(750),
    outer=Round(Aluminum1350H19, 33, inch(0.1424)),
    core=Round(Aluminum6201T81, 4, inch(0.1424)),
)

MM2_400_30_7 = _entries["MM2_400_30_7"] = B524(
    code_words=(),
    designation=Mm2(400),
    outer=Round(Aluminum1350H19, 30, mm(3.71)),
    core=Round(Aluminum6201T81, 7, mm(3.71)),
)

MM2_400_24_13 = _entries["MM2_400_24_13"] = B524(
    code_words=(),
    designation=Mm2(400),
    outer=Round(Aluminum1350H19, 24, mm(3.71)),
    core=Round(Aluminum6201T81, 13, mm(3.71)),
)

MM2_400_33_4 = _entries["MM2_400_33_4"] = B524(
    code_words=(),
    designation=Mm2(400),
    outer=Round(Aluminum1350H19, 33, mm(3.71)),
    core=Round(Aluminum6201T81, 4, mm(3.71)),
)

KCMIL_800_30_7 = _entries["KCMIL_800_30_7"] = B524(
    code_words=(),
    designation=Kcmil(800),
    outer=Round(Aluminum1350H19, 30, inch(0.147)),
    core=Round(Aluminum6201T81, 7, inch(0.147)),
)

KCMIL_800_18_19 = _entries["KCMIL_800_18_19"] = B524(
    code_words=(),
    designation=Kcmil(800),
    outer=Round(Aluminum1350H19, 18, inch(0.147)),
    core=Round(Aluminum6201T81, 19, inch(0.147)),
)

KCMIL_800_24_13 = _entries["KCMIL_800_24_13"] = B524(
    code_words=(),
    designation=Kcmil(800),
    outer=Round(Aluminum1350H19, 24, inch(0.147)),
    core=Round(Aluminum6201T81, 13, inch(0.147)),
)

KCMIL_800_33_4 = _entries["KCMIL_800_33_4"] = B524(
    code_words=(),
    designation=Kcmil(800),
    outer=Round(Aluminum1350H19, 33, inch(0.147)),
    core=Round(Aluminum6201T81, 4, inch(0.147)),
)

KCMIL_850_18_19 = _entries["KCMIL_850_18_19"] = B524(
    code_words=(),
    designation=Kcmil(850),
    outer=Round(Aluminum1350H19, 18, inch(0.1516)),
    core=Round(Aluminum6201T81, 19, inch(0.1516)),
)

KCMIL_850_30_7 = _entries["KCMIL_850_30_7"] = B524(
    code_words=(),
    designation=Kcmil(850),
    outer=Round(Aluminum1350H19, 30, inch(0.1516)),
    core=Round(Aluminum6201T81, 7, inch(0.1516)),
)

KCMIL_850_24_13 = _entries["KCMIL_850_24_13"] = B524(
    code_words=(),
    designation=Kcmil(850),
    outer=Round(Aluminum1350H19, 24, inch(0.1516)),
    core=Round(Aluminum6201T81, 13, inch(0.1516)),
)

KCMIL_850_33_4 = _entries["KCMIL_850_33_4"] = B524(
    code_words=(),
    designation=Kcmil(850),
    outer=Round(Aluminum1350H19, 33, inch(0.1516)),
    core=Round(Aluminum6201T81, 4, inch(0.1516)),
)

KCMIL_853_7_24_13 = _entries["KCMIL_853_7_24_13"] = B524(
    code_words=(),
    designation=Kcmil(853.7),
    outer=Round(Aluminum1350H19, 24, inch(0.1519)),
    core=Round(Aluminum6201T81, 13, inch(0.1519)),
)

KCMIL_853_7_30_7 = _entries["KCMIL_853_7_30_7"] = B524(
    code_words=(),
    designation=Kcmil(853.7),
    outer=Round(Aluminum1350H19, 30, inch(0.1519)),
    core=Round(Aluminum6201T81, 7, inch(0.1519)),
)

MM2_450_18_19 = _entries["MM2_450_18_19"] = B524(
    code_words=(),
    designation=Mm2(450),
    outer=Round(Aluminum1350H19, 18, mm(3.94)),
    core=Round(Aluminum6201T81, 19, mm(3.94)),
)

MM2_450_24_13 = _entries["MM2_450_24_13"] = B524(
    code_words=(),
    designation=Mm2(450),
    outer=Round(Aluminum1350H19, 24, mm(3.94)),
    core=Round(Aluminum6201T81, 13, mm(3.94)),
)

MM2_450_30_7 = _entries["MM2_450_30_7"] = B524(
    code_words=(),
    designation=Mm2(450),
    outer=Round(Aluminum1350H19, 30, mm(3.94)),
    core=Round(Aluminum6201T81, 7, mm(3.94)),
)

MM2_450_33_4 = _entries["MM2_450_33_4"] = B524(
    code_words=(),
    designation=Mm2(450),
    outer=Round(Aluminum1350H19, 33, mm(3.94)),
    core=Round(Aluminum6201T81, 4, mm(3.94)),
)

KCMIL_900_30_7 = _entries["KCMIL_900_30_7"] = B524(
    code_words=(),
    designation=Kcmil(900),
    outer=Round(Aluminum1350H19, 30, inch(0.156)),
    core=Round(Aluminum6201T81, 7, inch(0.156)),
)

KCMIL_900_18_19 = _entries["KCMIL_900_18_19"] = B524(
    code_words=(),
    designation=Kcmil(900),
    outer=Round(Aluminum1350H19, 18, inch(0.156)),
    core=Round(Aluminum6201T81, 19, inch(0.156)),
)

KCMIL_900_24_13 = _entries["KCMIL_900_24_13"] = B524(
    code_words=(),
    designation=Kcmil(900),
    outer=Round(Aluminum1350H19, 24, inch(0.156)),
    core=Round(Aluminum6201T81, 13, inch(0.156)),
)

KCMIL_900_33_4 = _entries["KCMIL_900_33_4"] = B524(
    code_words=(),
    designation=Kcmil(900),
    outer=Round(Aluminum1350H19, 33, inch(0.156)),
    core=Round(Aluminum6201T81, 4, inch(0.156)),
)

KCMIL_927_2_24_13 = _entries["KCMIL_927_2_24_13"] = B524(
    code_words=(),
    designation=Kcmil(927.2),
    outer=Round(Aluminum1350H19, 24, inch(0.1583)),
    core=Round(Aluminum6201T81, 13, inch(0.1583)),
)

KCMIL_950_30_7 = _entries["KCMIL_950_30_7"] = B524(
    code_words=(),
    designation=Kcmil(950),
    outer=Round(Aluminum1350H19, 30, inch(0.1602)),
    core=Round(Aluminum6201T81, 7, inch(0.1602)),
)

KCMIL_950_18_19 = _entries["KCMIL_950_18_19"] = B524(
    code_words=(),
    designation=Kcmil(950),
    outer=Round(Aluminum1350H19, 18, inch(0.1602)),
    core=Round(Aluminum6201T81, 19, inch(0.1602)),
)

KCMIL_950_24_13 = _entries["KCMIL_950_24_13"] = B524(
    code_words=(),
    designation=Kcmil(950),
    outer=Round(Aluminum1350H19, 24, inch(0.1602)),
    core=Round(Aluminum6201T81, 13, inch(0.1602)),
)

KCMIL_950_33_4 = _entries["KCMIL_950_33_4"] = B524(
    code_words=(),
    designation=Kcmil(950),
    outer=Round(Aluminum1350H19, 33, inch(0.1602)),
    core=Round(Aluminum6201T81, 4, inch(0.1602)),
)

MM2_500_33_28 = _entries["MM2_500_33_28"] = B524(
    code_words=(),
    designation=Mm2(500),
    outer=Round(Aluminum1350H19, 33, mm(3.23)),
    core=Round(Aluminum6201T81, 28, mm(3.23)),
)

MM2_500_42_19 = _entries["MM2_500_42_19"] = B524(
    code_words=(),
    designation=Mm2(500),
    outer=Round(Aluminum1350H19, 42, mm(3.23)),
    core=Round(Aluminum6201T81, 19, mm(3.23)),
)

MM2_500_48_13 = _entries["MM2_500_48_13"] = B524(
    code_words=(),
    designation=Mm2(500),
    outer=Round(Aluminum1350H19, 48, mm(3.23)),
    core=Round(Aluminum6201T81, 13, mm(3.23)),
)

MM2_500_54_7 = _entries["MM2_500_54_7"] = B524(
    code_words=(),
    designation=Mm2(500),
    outer=Round(Aluminum1350H19, 54, mm(3.23)),
    core=Round(Aluminum6201T81, 7, mm(3.23)),
)

MM2_500_18_19 = _entries["MM2_500_18_19"] = B524(
    code_words=(),
    designation=Mm2(500),
    outer=Round(Aluminum1350H19, 18, mm(4.15)),
    core=Round(Aluminum6201T81, 19, mm(4.15)),
)

MM2_500_24_13 = _entries["MM2_500_24_13"] = B524(
    code_words=(),
    designation=Mm2(500),
    outer=Round(Aluminum1350H19, 24, mm(4.15)),
    core=Round(Aluminum6201T81, 13, mm(4.15)),
)

MM2_500_30_7 = _entries["MM2_500_30_7"] = B524(
    code_words=(),
    designation=Mm2(500),
    outer=Round(Aluminum1350H19, 30, mm(4.15)),
    core=Round(Aluminum6201T81, 7, mm(4.15)),
)

MM2_500_33_4 = _entries["MM2_500_33_4"] = B524(
    code_words=(),
    designation=Mm2(500),
    outer=Round(Aluminum1350H19, 33, mm(4.15)),
    core=Round(Aluminum6201T81, 4, mm(4.15)),
)

KCMIL_1000_54_7 = _entries["KCMIL_1000_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1000),
    outer=Round(Aluminum1350H19, 54, inch(0.128)),
    core=Round(Aluminum6201T81, 7, inch(0.128)),
)

KCMIL_1000_33_28 = _entries["KCMIL_1000_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1000),
    outer=Round(Aluminum1350H19, 33, inch(0.128)),
    core=Round(Aluminum6201T81, 28, inch(0.128)),
)

KCMIL_1000_42_19 = _entries["KCMIL_1000_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1000),
    outer=Round(Aluminum1350H19, 42, inch(0.128)),
    core=Round(Aluminum6201T81, 19, inch(0.128)),
)

KCMIL_1000_48_13 = _entries["KCMIL_1000_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1000),
    outer=Round(Aluminum1350H19, 48, inch(0.128)),
    core=Round(Aluminum6201T81, 13, inch(0.128)),
)

KCMIL_1000_18_19 = _entries["KCMIL_1000_18_19"] = B524(
    code_words=(),
    designation=Kcmil(1000),
    outer=Round(Aluminum1350H19, 18, inch(0.1644)),
    core=Round(Aluminum6201T81, 19, inch(0.1644)),
)

KCMIL_1000_30_7 = _entries["KCMIL_1000_30_7"] = B524(
    code_words=(),
    designation=Kcmil(1000),
    outer=Round(Aluminum1350H19, 30, inch(0.1644)),
    core=Round(Aluminum6201T81, 7, inch(0.1644)),
)

KCMIL_1000_33_4 = _entries["KCMIL_1000_33_4"] = B524(
    code_words=(),
    designation=Kcmil(1000),
    outer=Round(Aluminum1350H19, 33, inch(0.1644)),
    core=Round(Aluminum6201T81, 4, inch(0.1644)),
)

KCMIL_1000_24_13 = _entries["KCMIL_1000_24_13"] = B524(
    code_words=(),
    designation=Kcmil(1000),
    outer=Round(Aluminum1350H19, 24, inch(0.1644)),
    core=Round(Aluminum6201T81, 13, inch(0.1644)),
)

KCMIL_1024_5_24_13 = _entries["KCMIL_1024_5_24_13"] = B524(
    code_words=(),
    designation=Kcmil(1024.5),
    outer=Round(Aluminum1350H19, 24, inch(0.1664)),
    core=Round(Aluminum6201T81, 13, inch(0.1664)),
)

KCMIL_1024_5_30_7 = _entries["KCMIL_1024_5_30_7"] = B524(
    code_words=(),
    designation=Kcmil(1024.5),
    outer=Round(Aluminum1350H19, 30, inch(0.1664)),
    core=Round(Aluminum6201T81, 7, inch(0.1664)),
)

KCMIL_1080_6_18_19 = _entries["KCMIL_1080_6_18_19"] = B524(
    code_words=(),
    designation=Kcmil(1080.6),
    outer=Round(Aluminum1350H19, 18, inch(0.1709)),
    core=Round(Aluminum6201T81, 19, inch(0.1709)),
)

KCMIL_1080_6_24_13 = _entries["KCMIL_1080_6_24_13"] = B524(
    code_words=(),
    designation=Kcmil(1080.6),
    outer=Round(Aluminum1350H19, 24, inch(0.1709)),
    core=Round(Aluminum6201T81, 13, inch(0.1709)),
)

KCMIL_1100_18_19 = _entries["KCMIL_1100_18_19"] = B524(
    code_words=(),
    designation=Kcmil(1100),
    outer=Round(Aluminum1350H19, 18, inch(0.1724)),
    core=Round(Aluminum6201T81, 19, inch(0.1724)),
)

KCMIL_1100_24_13 = _entries["KCMIL_1100_24_13"] = B524(
    code_words=(),
    designation=Kcmil(1100),
    outer=Round(Aluminum1350H19, 24, inch(0.1724)),
    core=Round(Aluminum6201T81, 13, inch(0.1724)),
)

KCMIL_1100_30_7 = _entries["KCMIL_1100_30_7"] = B524(
    code_words=(),
    designation=Kcmil(1100),
    outer=Round(Aluminum1350H19, 30, inch(0.1724)),
    core=Round(Aluminum6201T81, 7, inch(0.1724)),
)

KCMIL_1100_33_4 = _entries["KCMIL_1100_33_4"] = B524(
    code_words=(),
    designation=Kcmil(1100),
    outer=Round(Aluminum1350H19, 33, inch(0.1724)),
    core=Round(Aluminum6201T81, 4, inch(0.1724)),
)

KCMIL_1100_33_28 = _entries["KCMIL_1100_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1100),
    outer=Round(Aluminum1350H19, 33, inch(0.1343)),
    core=Round(Aluminum6201T81, 28, inch(0.1343)),
)

KCMIL_1100_42_19 = _entries["KCMIL_1100_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1100),
    outer=Round(Aluminum1350H19, 42, inch(0.1343)),
    core=Round(Aluminum6201T81, 19, inch(0.1343)),
)

KCMIL_1100_48_13 = _entries["KCMIL_1100_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1100),
    outer=Round(Aluminum1350H19, 48, inch(0.1343)),
    core=Round(Aluminum6201T81, 13, inch(0.1343)),
)

KCMIL_1100_54_7 = _entries["KCMIL_1100_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1100),
    outer=Round(Aluminum1350H19, 54, inch(0.1343)),
    core=Round(Aluminum6201T81, 7, inch(0.1343)),
)

MM2_560_30_7 = _entries["MM2_560_30_7"] = B524(
    code_words=(),
    designation=Mm2(560),
    outer=Round(Aluminum1350H19, 30, mm(4.39)),
    core=Round(Aluminum6201T81, 7, mm(4.39)),
)

MM2_560_33_4 = _entries["MM2_560_33_4"] = B524(
    code_words=(),
    designation=Mm2(560),
    outer=Round(Aluminum1350H19, 33, mm(4.39)),
    core=Round(Aluminum6201T81, 4, mm(4.39)),
)

MM2_560_18_19 = _entries["MM2_560_18_19"] = B524(
    code_words=(),
    designation=Mm2(560),
    outer=Round(Aluminum1350H19, 18, mm(4.39)),
    core=Round(Aluminum6201T81, 19, mm(4.39)),
)

MM2_560_24_13 = _entries["MM2_560_24_13"] = B524(
    code_words=(),
    designation=Mm2(560),
    outer=Round(Aluminum1350H19, 24, mm(4.39)),
    core=Round(Aluminum6201T81, 13, mm(4.39)),
)

MM2_560_33_28 = _entries["MM2_560_33_28"] = B524(
    code_words=(),
    designation=Mm2(560),
    outer=Round(Aluminum1350H19, 33, mm(3.42)),
    core=Round(Aluminum6201T81, 28, mm(3.42)),
)

MM2_560_42_19 = _entries["MM2_560_42_19"] = B524(
    code_words=(),
    designation=Mm2(560),
    outer=Round(Aluminum1350H19, 42, mm(3.42)),
    core=Round(Aluminum6201T81, 19, mm(3.42)),
)

MM2_560_48_13 = _entries["MM2_560_48_13"] = B524(
    code_words=(),
    designation=Mm2(560),
    outer=Round(Aluminum1350H19, 48, mm(3.42)),
    core=Round(Aluminum6201T81, 13, mm(3.42)),
)

MM2_560_54_7 = _entries["MM2_560_54_7"] = B524(
    code_words=(),
    designation=Mm2(560),
    outer=Round(Aluminum1350H19, 54, mm(3.42)),
    core=Round(Aluminum6201T81, 7, mm(3.42)),
)

KCMIL_1109_30_7 = _entries["KCMIL_1109_30_7"] = B524(
    code_words=(),
    designation=Kcmil(1109),
    outer=Round(Aluminum1350H19, 30, inch(0.1731)),
    core=Round(Aluminum6201T81, 7, inch(0.1731)),
)

KCMIL_1109_24_13 = _entries["KCMIL_1109_24_13"] = B524(
    code_words=(),
    designation=Kcmil(1109),
    outer=Round(Aluminum1350H19, 24, inch(0.1731)),
    core=Round(Aluminum6201T81, 13, inch(0.1731)),
)

KCMIL_1172_18_19 = _entries["KCMIL_1172_18_19"] = B524(
    code_words=(),
    designation=Kcmil(1172),
    outer=Round(Aluminum1350H19, 18, inch(0.178)),
    core=Round(Aluminum6201T81, 19, inch(0.178)),
)

KCMIL_1172_30_7 = _entries["KCMIL_1172_30_7"] = B524(
    code_words=(),
    designation=Kcmil(1172),
    outer=Round(Aluminum1350H19, 30, inch(0.178)),
    core=Round(Aluminum6201T81, 7, inch(0.178)),
)

KCMIL_1198_30_7 = _entries["KCMIL_1198_30_7"] = B524(
    code_words=(),
    designation=Kcmil(1198),
    outer=Round(Aluminum1350H19, 30, inch(0.1799)),
    core=Round(Aluminum6201T81, 7, inch(0.1799)),
)

KCMIL_1198_24_13 = _entries["KCMIL_1198_24_13"] = B524(
    code_words=(),
    designation=Kcmil(1198),
    outer=Round(Aluminum1350H19, 24, inch(0.1799)),
    core=Round(Aluminum6201T81, 13, inch(0.1799)),
)

KCMIL_1200_18_19 = _entries["KCMIL_1200_18_19"] = B524(
    code_words=(),
    designation=Kcmil(1200),
    outer=Round(Aluminum1350H19, 18, inch(0.1801)),
    core=Round(Aluminum6201T81, 19, inch(0.1801)),
)

KCMIL_1200_30_7 = _entries["KCMIL_1200_30_7"] = B524(
    code_words=(),
    designation=Kcmil(1200),
    outer=Round(Aluminum1350H19, 30, inch(0.1801)),
    core=Round(Aluminum6201T81, 7, inch(0.1801)),
)

KCMIL_1200_24_13 = _entries["KCMIL_1200_24_13"] = B524(
    code_words=(),
    designation=Kcmil(1200),
    outer=Round(Aluminum1350H19, 24, inch(0.1801)),
    core=Round(Aluminum6201T81, 13, inch(0.1801)),
)

KCMIL_1200_33_4 = _entries["KCMIL_1200_33_4"] = B524(
    code_words=(),
    designation=Kcmil(1200),
    outer=Round(Aluminum1350H19, 33, inch(0.1801)),
    core=Round(Aluminum6201T81, 4, inch(0.1801)),
)

KCMIL_1200_33_28 = _entries["KCMIL_1200_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1200),
    outer=Round(Aluminum1350H19, 33, inch(0.1403)),
    core=Round(Aluminum6201T81, 28, inch(0.1403)),
)

KCMIL_1200_42_19 = _entries["KCMIL_1200_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1200),
    outer=Round(Aluminum1350H19, 42, inch(0.1403)),
    core=Round(Aluminum6201T81, 19, inch(0.1403)),
)

KCMIL_1200_48_13 = _entries["KCMIL_1200_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1200),
    outer=Round(Aluminum1350H19, 48, inch(0.1403)),
    core=Round(Aluminum6201T81, 13, inch(0.1403)),
)

KCMIL_1200_54_7 = _entries["KCMIL_1200_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1200),
    outer=Round(Aluminum1350H19, 54, inch(0.1403)),
    core=Round(Aluminum6201T81, 7, inch(0.1403)),
)

MM2_630_30_7 = _entries["MM2_630_30_7"] = B524(
    code_words=(),
    designation=Mm2(630),
    outer=Round(Aluminum1350H19, 30, mm(4.66)),
    core=Round(Aluminum6201T81, 7, mm(4.66)),
)

MM2_630_18_19 = _entries["MM2_630_18_19"] = B524(
    code_words=(),
    designation=Mm2(630),
    outer=Round(Aluminum1350H19, 18, mm(4.66)),
    core=Round(Aluminum6201T81, 19, mm(4.66)),
)

MM2_630_24_13 = _entries["MM2_630_24_13"] = B524(
    code_words=(),
    designation=Mm2(630),
    outer=Round(Aluminum1350H19, 24, mm(4.66)),
    core=Round(Aluminum6201T81, 13, mm(4.66)),
)

MM2_630_33_4 = _entries["MM2_630_33_4"] = B524(
    code_words=(),
    designation=Mm2(630),
    outer=Round(Aluminum1350H19, 33, mm(4.66)),
    core=Round(Aluminum6201T81, 4, mm(4.66)),
)

MM2_630_33_28 = _entries["MM2_630_33_28"] = B524(
    code_words=(),
    designation=Mm2(630),
    outer=Round(Aluminum1350H19, 33, mm(3.63)),
    core=Round(Aluminum6201T81, 28, mm(3.63)),
)

MM2_630_42_19 = _entries["MM2_630_42_19"] = B524(
    code_words=(),
    designation=Mm2(630),
    outer=Round(Aluminum1350H19, 42, mm(3.63)),
    core=Round(Aluminum6201T81, 19, mm(3.63)),
)

MM2_630_54_7 = _entries["MM2_630_54_7"] = B524(
    code_words=(),
    designation=Mm2(630),
    outer=Round(Aluminum1350H19, 54, mm(3.63)),
    core=Round(Aluminum6201T81, 7, mm(3.63)),
)

MM2_630_48_13 = _entries["MM2_630_48_13"] = B524(
    code_words=(),
    designation=Mm2(630),
    outer=Round(Aluminum1350H19, 48, mm(3.63)),
    core=Round(Aluminum6201T81, 13, mm(3.63)),
)

KCMIL_1250_54_7 = _entries["KCMIL_1250_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1250),
    outer=Round(Aluminum1350H19, 54, inch(0.1431)),
    core=Round(Aluminum6201T81, 7, inch(0.1431)),
)

KCMIL_1250_33_28 = _entries["KCMIL_1250_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1250),
    outer=Round(Aluminum1350H19, 33, inch(0.1431)),
    core=Round(Aluminum6201T81, 28, inch(0.1431)),
)

KCMIL_1250_42_19 = _entries["KCMIL_1250_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1250),
    outer=Round(Aluminum1350H19, 42, inch(0.1431)),
    core=Round(Aluminum6201T81, 19, inch(0.1431)),
)

KCMIL_1250_48_13 = _entries["KCMIL_1250_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1250),
    outer=Round(Aluminum1350H19, 48, inch(0.1431)),
    core=Round(Aluminum6201T81, 13, inch(0.1431)),
)

KCMIL_1250_18_19 = _entries["KCMIL_1250_18_19"] = B524(
    code_words=(),
    designation=Kcmil(1250),
    outer=Round(Aluminum1350H19, 18, inch(0.1838)),
    core=Round(Aluminum6201T81, 19, inch(0.1838)),
)

KCMIL_1250_30_7 = _entries["KCMIL_1250_30_7"] = B524(
    code_words=(),
    designation=Kcmil(1250),
    outer=Round(Aluminum1350H19, 30, inch(0.1838)),
    core=Round(Aluminum6201T81, 7, inch(0.1838)),
)

KCMIL_1250_24_13 = _entries["KCMIL_1250_24_13"] = B524(
    code_words=(),
    designation=Kcmil(1250),
    outer=Round(Aluminum1350H19, 24, inch(0.1838)),
    core=Round(Aluminum6201T81, 13, inch(0.1838)),
)

KCMIL_1250_33_4 = _entries["KCMIL_1250_33_4"] = B524(
    code_words=(),
    designation=Kcmil(1250),
    outer=Round(Aluminum1350H19, 33, inch(0.1838)),
    core=Round(Aluminum6201T81, 4, inch(0.1838)),
)

KCMIL_1277_54_7 = _entries["KCMIL_1277_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1277),
    outer=Round(Aluminum1350H19, 54, inch(0.1447)),
    core=Round(Aluminum6201T81, 7, inch(0.1447)),
)

KCMIL_1277_42_19 = _entries["KCMIL_1277_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1277),
    outer=Round(Aluminum1350H19, 42, inch(0.1447)),
    core=Round(Aluminum6201T81, 19, inch(0.1447)),
)

KCMIL_1300_18_19 = _entries["KCMIL_1300_18_19"] = B524(
    code_words=(),
    designation=Kcmil(1300),
    outer=Round(Aluminum1350H19, 18, inch(0.1874)),
    core=Round(Aluminum6201T81, 19, inch(0.1874)),
)

KCMIL_1300_24_13 = _entries["KCMIL_1300_24_13"] = B524(
    code_words=(),
    designation=Kcmil(1300),
    outer=Round(Aluminum1350H19, 24, inch(0.1874)),
    core=Round(Aluminum6201T81, 13, inch(0.1874)),
)

KCMIL_1300_30_7 = _entries["KCMIL_1300_30_7"] = B524(
    code_words=(),
    designation=Kcmil(1300),
    outer=Round(Aluminum1350H19, 30, inch(0.1874)),
    core=Round(Aluminum6201T81, 7, inch(0.1874)),
)

KCMIL_1300_33_4 = _entries["KCMIL_1300_33_4"] = B524(
    code_words=(),
    designation=Kcmil(1300),
    outer=Round(Aluminum1350H19, 33, inch(0.1874)),
    core=Round(Aluminum6201T81, 4, inch(0.1874)),
)

KCMIL_1300_33_28 = _entries["KCMIL_1300_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1300),
    outer=Round(Aluminum1350H19, 33, inch(0.146)),
    core=Round(Aluminum6201T81, 28, inch(0.146)),
)

KCMIL_1300_42_19 = _entries["KCMIL_1300_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1300),
    outer=Round(Aluminum1350H19, 42, inch(0.146)),
    core=Round(Aluminum6201T81, 19, inch(0.146)),
)

KCMIL_1300_54_7 = _entries["KCMIL_1300_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1300),
    outer=Round(Aluminum1350H19, 54, inch(0.146)),
    core=Round(Aluminum6201T81, 7, inch(0.146)),
)

KCMIL_1300_48_13 = _entries["KCMIL_1300_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1300),
    outer=Round(Aluminum1350H19, 48, inch(0.146)),
    core=Round(Aluminum6201T81, 13, inch(0.146)),
)

KCMIL_1361_5_54_7 = _entries["KCMIL_1361_5_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1361.5),
    outer=Round(Aluminum1350H19, 54, inch(0.1494)),
    core=Round(Aluminum6201T81, 7, inch(0.1494)),
)

KCMIL_1400_48_13 = _entries["KCMIL_1400_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1400),
    outer=Round(Aluminum1350H19, 48, inch(0.1515)),
    core=Round(Aluminum6201T81, 13, inch(0.1515)),
)

KCMIL_1400_54_7 = _entries["KCMIL_1400_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1400),
    outer=Round(Aluminum1350H19, 54, inch(0.1515)),
    core=Round(Aluminum6201T81, 7, inch(0.1515)),
)

KCMIL_1400_33_28 = _entries["KCMIL_1400_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1400),
    outer=Round(Aluminum1350H19, 33, inch(0.1515)),
    core=Round(Aluminum6201T81, 28, inch(0.1515)),
)

KCMIL_1400_42_19 = _entries["KCMIL_1400_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1400),
    outer=Round(Aluminum1350H19, 42, inch(0.1515)),
    core=Round(Aluminum6201T81, 19, inch(0.1515)),
)

MM2_710_48_13 = _entries["MM2_710_48_13"] = B524(
    code_words=(),
    designation=Mm2(710),
    outer=Round(Aluminum1350H19, 48, mm(3.85)),
    core=Round(Aluminum6201T81, 13, mm(3.85)),
)

MM2_710_54_7 = _entries["MM2_710_54_7"] = B524(
    code_words=(),
    designation=Mm2(710),
    outer=Round(Aluminum1350H19, 54, mm(3.85)),
    core=Round(Aluminum6201T81, 7, mm(3.85)),
)

MM2_710_33_28 = _entries["MM2_710_33_28"] = B524(
    code_words=(),
    designation=Mm2(710),
    outer=Round(Aluminum1350H19, 33, mm(3.85)),
    core=Round(Aluminum6201T81, 28, mm(3.85)),
)

MM2_710_42_19 = _entries["MM2_710_42_19"] = B524(
    code_words=(),
    designation=Mm2(710),
    outer=Round(Aluminum1350H19, 42, mm(3.85)),
    core=Round(Aluminum6201T81, 19, mm(3.85)),
)

KCMIL_1500_33_28 = _entries["KCMIL_1500_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1500),
    outer=Round(Aluminum1350H19, 33, inch(0.1568)),
    core=Round(Aluminum6201T81, 28, inch(0.1568)),
)

KCMIL_1500_42_19 = _entries["KCMIL_1500_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1500),
    outer=Round(Aluminum1350H19, 42, inch(0.1568)),
    core=Round(Aluminum6201T81, 19, inch(0.1568)),
)

KCMIL_1500_54_7 = _entries["KCMIL_1500_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1500),
    outer=Round(Aluminum1350H19, 54, inch(0.1568)),
    core=Round(Aluminum6201T81, 7, inch(0.1568)),
)

KCMIL_1500_48_13 = _entries["KCMIL_1500_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1500),
    outer=Round(Aluminum1350H19, 48, inch(0.1568)),
    core=Round(Aluminum6201T81, 13, inch(0.1568)),
)

KCMIL_1534_4_42_19 = _entries["KCMIL_1534_4_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1534.4),
    outer=Round(Aluminum1350H19, 42, inch(0.1586)),
    core=Round(Aluminum6201T81, 19, inch(0.1586)),
)

MM2_800_54_7 = _entries["MM2_800_54_7"] = B524(
    code_words=(),
    designation=Mm2(800),
    outer=Round(Aluminum1350H19, 54, mm(4.09)),
    core=Round(Aluminum6201T81, 7, mm(4.09)),
)

MM2_800_33_28 = _entries["MM2_800_33_28"] = B524(
    code_words=(),
    designation=Mm2(800),
    outer=Round(Aluminum1350H19, 33, mm(4.09)),
    core=Round(Aluminum6201T81, 28, mm(4.09)),
)

MM2_800_42_19 = _entries["MM2_800_42_19"] = B524(
    code_words=(),
    designation=Mm2(800),
    outer=Round(Aluminum1350H19, 42, mm(4.09)),
    core=Round(Aluminum6201T81, 19, mm(4.09)),
)

MM2_800_48_13 = _entries["MM2_800_48_13"] = B524(
    code_words=(),
    designation=Mm2(800),
    outer=Round(Aluminum1350H19, 48, mm(4.09)),
    core=Round(Aluminum6201T81, 13, mm(4.09)),
)

KCMIL_1600_54_7 = _entries["KCMIL_1600_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1600),
    outer=Round(Aluminum1350H19, 54, inch(0.162)),
    core=Round(Aluminum6201T81, 7, inch(0.162)),
)

KCMIL_1600_33_28 = _entries["KCMIL_1600_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1600),
    outer=Round(Aluminum1350H19, 33, inch(0.162)),
    core=Round(Aluminum6201T81, 28, inch(0.162)),
)

KCMIL_1600_48_13 = _entries["KCMIL_1600_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1600),
    outer=Round(Aluminum1350H19, 48, inch(0.162)),
    core=Round(Aluminum6201T81, 13, inch(0.162)),
)

KCMIL_1600_42_19 = _entries["KCMIL_1600_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1600),
    outer=Round(Aluminum1350H19, 42, inch(0.162)),
    core=Round(Aluminum6201T81, 19, inch(0.162)),
)

KCMIL_1700_54_7 = _entries["KCMIL_1700_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1700),
    outer=Round(Aluminum1350H19, 54, inch(0.1669)),
    core=Round(Aluminum6201T81, 7, inch(0.1669)),
)

KCMIL_1700_33_28 = _entries["KCMIL_1700_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1700),
    outer=Round(Aluminum1350H19, 33, inch(0.1669)),
    core=Round(Aluminum6201T81, 28, inch(0.1669)),
)

KCMIL_1700_42_19 = _entries["KCMIL_1700_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1700),
    outer=Round(Aluminum1350H19, 42, inch(0.1669)),
    core=Round(Aluminum6201T81, 19, inch(0.1669)),
)

KCMIL_1700_48_13 = _entries["KCMIL_1700_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1700),
    outer=Round(Aluminum1350H19, 48, inch(0.1669)),
    core=Round(Aluminum6201T81, 13, inch(0.1669)),
)

KCMIL_1703_48_13 = _entries["KCMIL_1703_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1703),
    outer=Round(Aluminum1350H19, 48, inch(0.1671)),
    core=Round(Aluminum6201T81, 13, inch(0.1671)),
)

KCMIL_1750_33_28 = _entries["KCMIL_1750_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1750),
    outer=Round(Aluminum1350H19, 33, inch(0.1694)),
    core=Round(Aluminum6201T81, 28, inch(0.1694)),
)

KCMIL_1750_48_13 = _entries["KCMIL_1750_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1750),
    outer=Round(Aluminum1350H19, 48, inch(0.1694)),
    core=Round(Aluminum6201T81, 13, inch(0.1694)),
)

KCMIL_1750_54_7 = _entries["KCMIL_1750_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1750),
    outer=Round(Aluminum1350H19, 54, inch(0.1694)),
    core=Round(Aluminum6201T81, 7, inch(0.1694)),
)

KCMIL_1750_42_19 = _entries["KCMIL_1750_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1750),
    outer=Round(Aluminum1350H19, 42, inch(0.1694)),
    core=Round(Aluminum6201T81, 19, inch(0.1694)),
)

MM2_900_54_7 = _entries["MM2_900_54_7"] = B524(
    code_words=(),
    designation=Mm2(900),
    outer=Round(Aluminum1350H19, 54, mm(4.33)),
    core=Round(Aluminum6201T81, 7, mm(4.33)),
)

MM2_900_33_28 = _entries["MM2_900_33_28"] = B524(
    code_words=(),
    designation=Mm2(900),
    outer=Round(Aluminum1350H19, 33, mm(4.33)),
    core=Round(Aluminum6201T81, 28, mm(4.33)),
)

MM2_900_42_19 = _entries["MM2_900_42_19"] = B524(
    code_words=(),
    designation=Mm2(900),
    outer=Round(Aluminum1350H19, 42, mm(4.33)),
    core=Round(Aluminum6201T81, 19, mm(4.33)),
)

MM2_900_48_13 = _entries["MM2_900_48_13"] = B524(
    code_words=(),
    designation=Mm2(900),
    outer=Round(Aluminum1350H19, 48, mm(4.33)),
    core=Round(Aluminum6201T81, 13, mm(4.33)),
)

KCMIL_1798_42_19 = _entries["KCMIL_1798_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1798),
    outer=Round(Aluminum1350H19, 42, inch(0.1717)),
    core=Round(Aluminum6201T81, 19, inch(0.1717)),
)

KCMIL_1800_33_28 = _entries["KCMIL_1800_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1800),
    outer=Round(Aluminum1350H19, 33, inch(0.1718)),
    core=Round(Aluminum6201T81, 28, inch(0.1718)),
)

KCMIL_1800_54_7 = _entries["KCMIL_1800_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1800),
    outer=Round(Aluminum1350H19, 54, inch(0.1718)),
    core=Round(Aluminum6201T81, 7, inch(0.1718)),
)

KCMIL_1800_42_19 = _entries["KCMIL_1800_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1800),
    outer=Round(Aluminum1350H19, 42, inch(0.1718)),
    core=Round(Aluminum6201T81, 19, inch(0.1718)),
)

KCMIL_1800_48_13 = _entries["KCMIL_1800_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1800),
    outer=Round(Aluminum1350H19, 48, inch(0.1718)),
    core=Round(Aluminum6201T81, 13, inch(0.1718)),
)

KCMIL_1900_54_7 = _entries["KCMIL_1900_54_7"] = B524(
    code_words=(),
    designation=Kcmil(1900),
    outer=Round(Aluminum1350H19, 54, inch(0.1765)),
    core=Round(Aluminum6201T81, 7, inch(0.1765)),
)

KCMIL_1900_42_19 = _entries["KCMIL_1900_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1900),
    outer=Round(Aluminum1350H19, 42, inch(0.1765)),
    core=Round(Aluminum6201T81, 19, inch(0.1765)),
)

KCMIL_1900_48_13 = _entries["KCMIL_1900_48_13"] = B524(
    code_words=(),
    designation=Kcmil(1900),
    outer=Round(Aluminum1350H19, 48, inch(0.1765)),
    core=Round(Aluminum6201T81, 13, inch(0.1765)),
)

KCMIL_1900_33_28 = _entries["KCMIL_1900_33_28"] = B524(
    code_words=(),
    designation=Kcmil(1900),
    outer=Round(Aluminum1350H19, 33, inch(0.1765)),
    core=Round(Aluminum6201T81, 28, inch(0.1765)),
)

KCMIL_1933_42_19 = _entries["KCMIL_1933_42_19"] = B524(
    code_words=(),
    designation=Kcmil(1933),
    outer=Round(Aluminum1350H19, 42, inch(0.178)),
    core=Round(Aluminum6201T81, 19, inch(0.178)),
)

MM2_1000_54_37 = _entries["MM2_1000_54_37"] = B524(
    code_words=(),
    designation=Mm2(1000),
    outer=Round(Aluminum1350H19, 54, mm(3.74)),
    core=Round(Aluminum6201T81, 37, mm(3.74)),
)

MM2_1000_63_28 = _entries["MM2_1000_63_28"] = B524(
    code_words=(),
    designation=Mm2(1000),
    outer=Round(Aluminum1350H19, 63, mm(3.74)),
    core=Round(Aluminum6201T81, 28, mm(3.74)),
)

MM2_1000_72_19 = _entries["MM2_1000_72_19"] = B524(
    code_words=(),
    designation=Mm2(1000),
    outer=Round(Aluminum1350H19, 72, mm(3.74)),
    core=Round(Aluminum6201T81, 19, mm(3.74)),
)

MM2_1000_42_19 = _entries["MM2_1000_42_19"] = B524(
    code_words=(),
    designation=Mm2(1000),
    outer=Round(Aluminum1350H19, 42, mm(4.57)),
    core=Round(Aluminum6201T81, 19, mm(4.57)),
)

MM2_1000_48_13 = _entries["MM2_1000_48_13"] = B524(
    code_words=(),
    designation=Mm2(1000),
    outer=Round(Aluminum1350H19, 48, mm(4.57)),
    core=Round(Aluminum6201T81, 13, mm(4.57)),
)

MM2_1000_54_7 = _entries["MM2_1000_54_7"] = B524(
    code_words=(),
    designation=Mm2(1000),
    outer=Round(Aluminum1350H19, 54, mm(4.57)),
    core=Round(Aluminum6201T81, 7, mm(4.57)),
)

MM2_1000_33_28 = _entries["MM2_1000_33_28"] = B524(
    code_words=(),
    designation=Mm2(1000),
    outer=Round(Aluminum1350H19, 33, mm(4.57)),
    core=Round(Aluminum6201T81, 28, mm(4.57)),
)

KCMIL_2000_54_37 = _entries["KCMIL_2000_54_37"] = B524(
    code_words=(),
    designation=Kcmil(2000),
    outer=Round(Aluminum1350H19, 54, inch(0.1482)),
    core=Round(Aluminum6201T81, 37, inch(0.1482)),
)

KCMIL_2000_63_28 = _entries["KCMIL_2000_63_28"] = B524(
    code_words=(),
    designation=Kcmil(2000),
    outer=Round(Aluminum1350H19, 63, inch(0.1482)),
    core=Round(Aluminum6201T81, 28, inch(0.1482)),
)

KCMIL_2000_72_19 = _entries["KCMIL_2000_72_19"] = B524(
    code_words=(),
    designation=Kcmil(2000),
    outer=Round(Aluminum1350H19, 72, inch(0.1482)),
    core=Round(Aluminum6201T81, 19, inch(0.1482)),
)

KCMIL_2000_33_28 = _entries["KCMIL_2000_33_28"] = B524(
    code_words=(),
    designation=Kcmil(2000),
    outer=Round(Aluminum1350H19, 33, inch(0.1811)),
    core=Round(Aluminum6201T81, 28, inch(0.1811)),
)

KCMIL_2000_42_19 = _entries["KCMIL_2000_42_19"] = B524(
    code_words=(),
    designation=Kcmil(2000),
    outer=Round(Aluminum1350H19, 42, inch(0.1811)),
    core=Round(Aluminum6201T81, 19, inch(0.1811)),
)

KCMIL_2000_48_13 = _entries["KCMIL_2000_48_13"] = B524(
    code_words=(),
    designation=Kcmil(2000),
    outer=Round(Aluminum1350H19, 48, inch(0.1811)),
    core=Round(Aluminum6201T81, 13, inch(0.1811)),
)

KCMIL_2000_54_7 = _entries["KCMIL_2000_54_7"] = B524(
    code_words=(),
    designation=Kcmil(2000),
    outer=Round(Aluminum1350H19, 54, inch(0.1811)),
    core=Round(Aluminum6201T81, 7, inch(0.1811)),
)

MM2_1120_54_37 = _entries["MM2_1120_54_37"] = B524(
    code_words=(),
    designation=Mm2(1120),
    outer=Round(Aluminum1350H19, 54, mm(3.96)),
    core=Round(Aluminum6201T81, 37, mm(3.96)),
)

MM2_1120_63_28 = _entries["MM2_1120_63_28"] = B524(
    code_words=(),
    designation=Mm2(1120),
    outer=Round(Aluminum1350H19, 63, mm(3.96)),
    core=Round(Aluminum6201T81, 28, mm(3.96)),
)

MM2_1120_72_19 = _entries["MM2_1120_72_19"] = B524(
    code_words=(),
    designation=Mm2(1120),
    outer=Round(Aluminum1350H19, 72, mm(3.96)),
    core=Round(Aluminum6201T81, 19, mm(3.96)),
)

KCMIL_2250_54_37 = _entries["KCMIL_2250_54_37"] = B524(
    code_words=(),
    designation=Kcmil(2250),
    outer=Round(Aluminum1350H19, 54, inch(0.1572)),
    core=Round(Aluminum6201T81, 37, inch(0.1572)),
)

KCMIL_2250_63_28 = _entries["KCMIL_2250_63_28"] = B524(
    code_words=(),
    designation=Kcmil(2250),
    outer=Round(Aluminum1350H19, 63, inch(0.1572)),
    core=Round(Aluminum6201T81, 28, inch(0.1572)),
)

KCMIL_2250_72_19 = _entries["KCMIL_2250_72_19"] = B524(
    code_words=(),
    designation=Kcmil(2250),
    outer=Round(Aluminum1350H19, 72, inch(0.1572)),
    core=Round(Aluminum6201T81, 19, inch(0.1572)),
)

KCMIL_2338_42_19 = _entries["KCMIL_2338_42_19"] = B524(
    code_words=(),
    designation=Kcmil(2338),
    outer=Round(Aluminum1350H19, 42, inch(0.1958)),
    core=Round(Aluminum6201T81, 19, inch(0.1958)),
)

KCMIL_2338_48_13 = _entries["KCMIL_2338_48_13"] = B524(
    code_words=(),
    designation=Kcmil(2338),
    outer=Round(Aluminum1350H19, 48, inch(0.1958)),
    core=Round(Aluminum6201T81, 13, inch(0.1958)),
)

MM2_1250_54_37 = _entries["MM2_1250_54_37"] = B524(
    code_words=(),
    designation=Mm2(1250),
    outer=Round(Aluminum1350H19, 54, mm(4.18)),
    core=Round(Aluminum6201T81, 37, mm(4.18)),
)

MM2_1250_63_28 = _entries["MM2_1250_63_28"] = B524(
    code_words=(),
    designation=Mm2(1250),
    outer=Round(Aluminum1350H19, 63, mm(4.18)),
    core=Round(Aluminum6201T81, 28, mm(4.18)),
)

MM2_1250_72_19 = _entries["MM2_1250_72_19"] = B524(
    code_words=(),
    designation=Mm2(1250),
    outer=Round(Aluminum1350H19, 72, mm(4.18)),
    core=Round(Aluminum6201T81, 19, mm(4.18)),
)

KCMIL_2493_54_37 = _entries["KCMIL_2493_54_37"] = B524(
    code_words=(),
    designation=Kcmil(2493),
    outer=Round(Aluminum1350H19, 54, inch(0.1655)),
    core=Round(Aluminum6201T81, 37, inch(0.1655)),
)

KCMIL_2493_72_19 = _entries["KCMIL_2493_72_19"] = B524(
    code_words=(),
    designation=Kcmil(2493),
    outer=Round(Aluminum1350H19, 72, inch(0.1655)),
    core=Round(Aluminum6201T81, 19, inch(0.1655)),
)

KCMIL_2500_54_37 = _entries["KCMIL_2500_54_37"] = B524(
    code_words=(),
    designation=Kcmil(2500),
    outer=Round(Aluminum1350H19, 54, inch(0.1657)),
    core=Round(Aluminum6201T81, 37, inch(0.1657)),
)

KCMIL_2500_63_28 = _entries["KCMIL_2500_63_28"] = B524(
    code_words=(),
    designation=Kcmil(2500),
    outer=Round(Aluminum1350H19, 63, inch(0.1657)),
    core=Round(Aluminum6201T81, 28, inch(0.1657)),
)

KCMIL_2500_72_19 = _entries["KCMIL_2500_72_19"] = B524(
    code_words=(),
    designation=Kcmil(2500),
    outer=Round(Aluminum1350H19, 72, inch(0.1657)),
    core=Round(Aluminum6201T81, 19, inch(0.1657)),
)

KCMIL_2750_54_37 = _entries["KCMIL_2750_54_37"] = B524(
    code_words=(),
    designation=Kcmil(2750),
    outer=Round(Aluminum1350H19, 54, inch(0.1738)),
    core=Round(Aluminum6201T81, 37, inch(0.1738)),
)

KCMIL_2750_63_28 = _entries["KCMIL_2750_63_28"] = B524(
    code_words=(),
    designation=Kcmil(2750),
    outer=Round(Aluminum1350H19, 63, inch(0.1738)),
    core=Round(Aluminum6201T81, 28, inch(0.1738)),
)

KCMIL_2750_72_19 = _entries["KCMIL_2750_72_19"] = B524(
    code_words=(),
    designation=Kcmil(2750),
    outer=Round(Aluminum1350H19, 72, inch(0.1738)),
    core=Round(Aluminum6201T81, 19, inch(0.1738)),
)

MM2_1400_54_37 = _entries["MM2_1400_54_37"] = B524(
    code_words=(),
    designation=Mm2(1400),
    outer=Round(Aluminum1350H19, 54, mm(4.43)),
    core=Round(Aluminum6201T81, 37, mm(4.43)),
)

MM2_1400_63_28 = _entries["MM2_1400_63_28"] = B524(
    code_words=(),
    designation=Mm2(1400),
    outer=Round(Aluminum1350H19, 63, mm(4.43)),
    core=Round(Aluminum6201T81, 28, mm(4.43)),
)

MM2_1400_72_19 = _entries["MM2_1400_72_19"] = B524(
    code_words=(),
    designation=Mm2(1400),
    outer=Round(Aluminum1350H19, 72, mm(4.43)),
    core=Round(Aluminum6201T81, 19, mm(4.43)),
)

KCMIL_3000_54_37 = _entries["KCMIL_3000_54_37"] = B524(
    code_words=(),
    designation=Kcmil(3000),
    outer=Round(Aluminum1350H19, 54, inch(0.1816)),
    core=Round(Aluminum6201T81, 37, inch(0.1816)),
)

KCMIL_3000_63_28 = _entries["KCMIL_3000_63_28"] = B524(
    code_words=(),
    designation=Kcmil(3000),
    outer=Round(Aluminum1350H19, 63, inch(0.1816)),
    core=Round(Aluminum6201T81, 28, inch(0.1816)),
)

KCMIL_3000_72_19 = _entries["KCMIL_3000_72_19"] = B524(
    code_words=(),
    designation=Kcmil(3000),
    outer=Round(Aluminum1350H19, 72, inch(0.1816)),
    core=Round(Aluminum6201T81, 19, inch(0.1816)),
)

MM2_1600_54_37 = _entries["MM2_1600_54_37"] = B524(
    code_words=(),
    designation=Mm2(1600),
    outer=Round(Aluminum1350H19, 54, mm(4.73)),
    core=Round(Aluminum6201T81, 37, mm(4.73)),
)

MM2_1600_63_28 = _entries["MM2_1600_63_28"] = B524(
    code_words=(),
    designation=Mm2(1600),
    outer=Round(Aluminum1350H19, 63, mm(4.73)),
    core=Round(Aluminum6201T81, 28, mm(4.73)),
)

MM2_1600_72_19 = _entries["MM2_1600_72_19"] = B524(
    code_words=(),
    designation=Mm2(1600),
    outer=Round(Aluminum1350H19, 72, mm(4.73)),
    core=Round(Aluminum6201T81, 19, mm(4.73)),
)


group = Group("conductors.astm.b524", B524, __file__, _entries)
