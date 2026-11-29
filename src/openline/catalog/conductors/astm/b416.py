"""ASTM B416: Aluminum-clad steel strand."""

from openline.catalog._group import Group
from openline.conductors.astm import B416
from openline.conductors.designations import WireGauge
from openline.conductors.strands import Round
from openline.materials import AluminumCladSteel
from openline.units import inch

_entries: dict[str, B416] = {}

NO_10_3 = _entries["NO_10_3"] = B416(
    code_words=(), designation=WireGauge(10), wires=Round(AluminumCladSteel, 3, inch(0.1019))
)

NO_9_3 = _entries["NO_9_3"] = B416(
    code_words=(), designation=WireGauge(9), wires=Round(AluminumCladSteel, 3, inch(0.1144))
)

NO_12_7 = _entries["NO_12_7"] = B416(
    code_words=(), designation=WireGauge(12), wires=Round(AluminumCladSteel, 7, inch(0.0808))
)

NO_8_3 = _entries["NO_8_3"] = B416(
    code_words=(), designation=WireGauge(8), wires=Round(AluminumCladSteel, 3, inch(0.1285))
)

NO_11_7 = _entries["NO_11_7"] = B416(
    code_words=(), designation=WireGauge(11), wires=Round(AluminumCladSteel, 7, inch(0.0907))
)

NO_7_3 = _entries["NO_7_3"] = B416(
    code_words=(), designation=WireGauge(7), wires=Round(AluminumCladSteel, 3, inch(0.1443))
)

NO_10_7 = _entries["NO_10_7"] = B416(
    code_words=(), designation=WireGauge(10), wires=Round(AluminumCladSteel, 7, inch(0.1019))
)

NO_6_3 = _entries["NO_6_3"] = B416(
    code_words=(), designation=WireGauge(6), wires=Round(AluminumCladSteel, 3, inch(0.162))
)

NO_9_7 = _entries["NO_9_7"] = B416(
    code_words=(), designation=WireGauge(9), wires=Round(AluminumCladSteel, 7, inch(0.1144))
)

NO_5_3 = _entries["NO_5_3"] = B416(
    code_words=(), designation=WireGauge(5), wires=Round(AluminumCladSteel, 3, inch(0.1819))
)

NO_8_7 = _entries["NO_8_7"] = B416(
    code_words=(), designation=WireGauge(8), wires=Round(AluminumCladSteel, 7, inch(0.1285))
)

NO_7_7 = _entries["NO_7_7"] = B416(
    code_words=(), designation=WireGauge(7), wires=Round(AluminumCladSteel, 7, inch(0.1443))
)

NO_6_7 = _entries["NO_6_7"] = B416(
    code_words=(), designation=WireGauge(6), wires=Round(AluminumCladSteel, 7, inch(0.162))
)

NO_10_19 = _entries["NO_10_19"] = B416(
    code_words=(), designation=WireGauge(10), wires=Round(AluminumCladSteel, 19, inch(0.1019))
)

NO_5_7 = _entries["NO_5_7"] = B416(
    code_words=(), designation=WireGauge(5), wires=Round(AluminumCladSteel, 7, inch(0.1819))
)

NO_9_19 = _entries["NO_9_19"] = B416(
    code_words=(), designation=WireGauge(9), wires=Round(AluminumCladSteel, 19, inch(0.1144))
)

NO_8_19 = _entries["NO_8_19"] = B416(
    code_words=(), designation=WireGauge(8), wires=Round(AluminumCladSteel, 19, inch(0.1285))
)

NO_10_37 = _entries["NO_10_37"] = B416(
    code_words=(), designation=WireGauge(10), wires=Round(AluminumCladSteel, 37, inch(0.1019))
)

NO_7_19 = _entries["NO_7_19"] = B416(
    code_words=(), designation=WireGauge(7), wires=Round(AluminumCladSteel, 19, inch(0.1443))
)

NO_9_37 = _entries["NO_9_37"] = B416(
    code_words=(), designation=WireGauge(9), wires=Round(AluminumCladSteel, 37, inch(0.1144))
)

NO_6_19 = _entries["NO_6_19"] = B416(
    code_words=(), designation=WireGauge(6), wires=Round(AluminumCladSteel, 19, inch(0.162))
)

NO_8_37 = _entries["NO_8_37"] = B416(
    code_words=(), designation=WireGauge(8), wires=Round(AluminumCladSteel, 37, inch(0.1285))
)

NO_5_19 = _entries["NO_5_19"] = B416(
    code_words=(), designation=WireGauge(5), wires=Round(AluminumCladSteel, 19, inch(0.1819))
)

NO_7_37 = _entries["NO_7_37"] = B416(
    code_words=(), designation=WireGauge(7), wires=Round(AluminumCladSteel, 37, inch(0.1443))
)

NO_6_37 = _entries["NO_6_37"] = B416(
    code_words=(), designation=WireGauge(6), wires=Round(AluminumCladSteel, 37, inch(0.162))
)

NO_5_37 = _entries["NO_5_37"] = B416(
    code_words=(), designation=WireGauge(5), wires=Round(AluminumCladSteel, 37, inch(0.1819))
)


group = Group("conductors.astm.b416", B416, __file__, _entries)
