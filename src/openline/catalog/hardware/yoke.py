"""Yokes that hold a bundle's conductors."""

from openline.catalog._group import Group
from openline.hardware import Bundle, Yoke
from openline.structures.supports import Hold
from openline.units import inch, lbf, mm

_entries: dict[str, Yoke] = {}

_CLAMP = inch(3)

Y2TT050S1800 = _entries["Y2TT050S1800"] = Yoke(
    name="Y2TT050S1800",
    bundle=Bundle(2, inch(18)),
    hold=Hold.SUSPENSION,
    drop=inch(2.75 + 3.63),
    strength=lbf(50_000),
)
Y2VS050S1845 = _entries["Y2VS050S1845"] = Yoke(
    name="Y2VS050S1845",
    bundle=Bundle(2, inch(18)),
    hold=Hold.SUSPENSION,
    strings=2,
    drop=inch(5.38) + _CLAMP,
    strength=lbf(50_000),
)
Y3VS050S1845 = _entries["Y3VS050S1845"] = Yoke(
    name="Y3VS050S1845",
    bundle=Bundle(3, inch(18)),
    hold=Hold.SUSPENSION,
    strings=2,
    drop=inch(10.38) + _CLAMP,
    strength=lbf(50_000),
)
Y2DT060S1800 = _entries["Y2DT060S1800"] = Yoke(
    name="Y2DT060S1800", bundle=Bundle(2, inch(18)), hold=Hold.STRAIN, strength=lbf(60_000)
)
Y3DE100S1800 = _entries["Y3DE100S1800"] = Yoke(
    name="Y3DE100S1800",
    bundle=Bundle(3, inch(18)),
    hold=Hold.STRAIN,
    strings=2,
    strength=lbf(100_000),
)

TWIN_400 = _entries["TWIN_400"] = Yoke(
    bundle=Bundle(2, mm(400)), hold=Hold.SUSPENSION, drop=Y2TT050S1800.drop
)
TWIN_400_STRAIN = _entries["TWIN_400_STRAIN"] = Yoke(
    bundle=Bundle(2, mm(400)), hold=Hold.STRAIN, strings=2
)
TWIN_450 = _entries["TWIN_450"] = Yoke(
    bundle=Bundle(2, mm(450)), hold=Hold.SUSPENSION, drop=Y2TT050S1800.drop
)
TWIN_450_V = _entries["TWIN_450_V"] = Yoke(
    bundle=Bundle(2, mm(450)), hold=Hold.SUSPENSION, strings=2, drop=Y2VS050S1845.drop
)

TRIPLE_500 = _entries["TRIPLE_500"] = Yoke(
    bundle=Bundle(3, mm(500)), hold=Hold.SUSPENSION, drop=inch(2.75 + 10.38)
)
TRIPLE_500_STRAIN = _entries["TRIPLE_500_STRAIN"] = Yoke(
    bundle=Bundle(3, mm(500)), hold=Hold.STRAIN
)

QUAD_400_V = _entries["QUAD_400_V"] = Yoke(
    bundle=Bundle(4, mm(400)), hold=Hold.SUSPENSION, strings=2, drop=Y2VS050S1845.drop
)
QUAD_400_STRAIN = _entries["QUAD_400_STRAIN"] = Yoke(
    bundle=Bundle(4, mm(400)), hold=Hold.STRAIN, strings=2
)

SIX_406_V = _entries["SIX_406_V"] = Yoke(
    bundle=Bundle(6, inch(16)), hold=Hold.SUSPENSION, strings=2, drop=inch(8.8)
)

_SIX = Bundle(6, mm(381))
SIX_381_V = _entries["SIX_381_V"] = Yoke(
    hold=Hold.SUSPENSION,
    strings=2,
    bundle=_SIX,
    pin_spacing=mm(600),
    drop=mm(900) - max(z for _, z in _SIX.offsets()),
)

group = Group("hardware.yoke", Yoke, __file__, _entries)
