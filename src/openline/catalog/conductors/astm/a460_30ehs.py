"""ASTM A460, 30EHS: Wires of 30% conductivity, extra high strength."""

from openline.catalog._group import Group
from openline.conductors.astm import A460_30EHS
from openline.conductors.designations import WireGauge
from openline.conductors.strands import Round
from openline.materials import CopperCladSteel30EHS
from openline.units import awg

_entries: dict[str, A460_30EHS] = {}

NO_12_3 = _entries["NO_12_3"] = A460_30EHS(
    code_words=(), designation=WireGauge(12), wires=Round(CopperCladSteel30EHS, 3, awg("12"))
)

NO_10_3 = _entries["NO_10_3"] = A460_30EHS(
    code_words=(), designation=WireGauge(10), wires=Round(CopperCladSteel30EHS, 3, awg("10"))
)

NO_9_3 = _entries["NO_9_3"] = A460_30EHS(
    code_words=(), designation=WireGauge(9), wires=Round(CopperCladSteel30EHS, 3, awg("9"))
)

NO_12_7 = _entries["NO_12_7"] = A460_30EHS(
    code_words=(), designation=WireGauge(12), wires=Round(CopperCladSteel30EHS, 7, awg("12"))
)

NO_8_3 = _entries["NO_8_3"] = A460_30EHS(
    code_words=(), designation=WireGauge(8), wires=Round(CopperCladSteel30EHS, 3, awg("8"))
)

NO_7_3 = _entries["NO_7_3"] = A460_30EHS(
    code_words=(), designation=WireGauge(7), wires=Round(CopperCladSteel30EHS, 3, awg("7"))
)

NO_10_7 = _entries["NO_10_7"] = A460_30EHS(
    code_words=(), designation=WireGauge(10), wires=Round(CopperCladSteel30EHS, 7, awg("10"))
)

NO_6_3 = _entries["NO_6_3"] = A460_30EHS(
    code_words=(), designation=WireGauge(6), wires=Round(CopperCladSteel30EHS, 3, awg("6"))
)

NO_9_7 = _entries["NO_9_7"] = A460_30EHS(
    code_words=(), designation=WireGauge(9), wires=Round(CopperCladSteel30EHS, 7, awg("9"))
)

NO_5_3 = _entries["NO_5_3"] = A460_30EHS(
    code_words=(), designation=WireGauge(5), wires=Round(CopperCladSteel30EHS, 3, awg("5"))
)

NO_8_7 = _entries["NO_8_7"] = A460_30EHS(
    code_words=(), designation=WireGauge(8), wires=Round(CopperCladSteel30EHS, 7, awg("8"))
)

NO_7_7 = _entries["NO_7_7"] = A460_30EHS(
    code_words=(), designation=WireGauge(7), wires=Round(CopperCladSteel30EHS, 7, awg("7"))
)

NO_6_7 = _entries["NO_6_7"] = A460_30EHS(
    code_words=(), designation=WireGauge(6), wires=Round(CopperCladSteel30EHS, 7, awg("6"))
)

NO_10_19 = _entries["NO_10_19"] = A460_30EHS(
    code_words=(), designation=WireGauge(10), wires=Round(CopperCladSteel30EHS, 19, awg("10"))
)

NO_5_7 = _entries["NO_5_7"] = A460_30EHS(
    code_words=(), designation=WireGauge(5), wires=Round(CopperCladSteel30EHS, 7, awg("5"))
)

NO_9_19 = _entries["NO_9_19"] = A460_30EHS(
    code_words=(), designation=WireGauge(9), wires=Round(CopperCladSteel30EHS, 19, awg("9"))
)

NO_4_7 = _entries["NO_4_7"] = A460_30EHS(
    code_words=(), designation=WireGauge(4), wires=Round(CopperCladSteel30EHS, 7, awg("4"))
)

NO_8_19 = _entries["NO_8_19"] = A460_30EHS(
    code_words=(), designation=WireGauge(8), wires=Round(CopperCladSteel30EHS, 19, awg("8"))
)

NO_7_19 = _entries["NO_7_19"] = A460_30EHS(
    code_words=(), designation=WireGauge(7), wires=Round(CopperCladSteel30EHS, 19, awg("7"))
)

NO_6_19 = _entries["NO_6_19"] = A460_30EHS(
    code_words=(), designation=WireGauge(6), wires=Round(CopperCladSteel30EHS, 19, awg("6"))
)

NO_5_19 = _entries["NO_5_19"] = A460_30EHS(
    code_words=(), designation=WireGauge(5), wires=Round(CopperCladSteel30EHS, 19, awg("5"))
)

NO_4_19 = _entries["NO_4_19"] = A460_30EHS(
    code_words=(), designation=WireGauge(4), wires=Round(CopperCladSteel30EHS, 19, awg("4"))
)


group = Group("conductors.astm.a460_30ehs", A460_30EHS, __file__, _entries)
