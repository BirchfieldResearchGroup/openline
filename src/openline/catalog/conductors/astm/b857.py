"""ASTM B857: ACSS/TW, trapezoidal annealed aluminum 1350 around a coated-steel core."""

from openline.catalog._group import Group
from openline.conductors.astm import B857
from openline.conductors.designations import Kcmil
from openline.conductors.strands import Round, Trapezoidal
from openline.materials import Aluminum1350O, CoatedSteel
from openline.units import equivalent, in2, inch, kcmil

_entries: dict[str, B857] = {}

# Educated guess: as all 67 ACSR/TW and ACSS/TW designs of 20 wires that print their layers.
_LAYERS_OF_20 = 2

# Educated guess: as all 29 ACSR/TW and ACSS/TW designs of 30 wires that print their layers.
_LAYERS_OF_30 = 3

# Educated guess: as all 22 ACSR/TW and ACSS/TW designs of 33 wires that print their layers.
_LAYERS_OF_33 = 3

# Educated guess: as all 34 ACSR/TW and ACSS/TW designs of 39 wires that print their layers.
_LAYERS_OF_39 = 3

# Educated guess: no ACSR/TW and ACSS/TW design of 60 wires prints its layers; those of 64, the
# nearest count, print 4.
_LAYERS_OF_60 = 4


PARTRIDGE = _entries["PARTRIDGE"] = B857(
    code_words=("Partridge",),
    designation=Kcmil(266.8),
    outer=Trapezoidal(
        Aluminum1350O, 14, equivalent(in2(0.2094), 14), layers=2, outside_diameter=inch(0.595)
    ),
    core=Round(CoatedSteel, 7, inch(0.0788)),
)

LINNET = _entries["LINNET"] = B857(
    code_words=("Linnet",),
    designation=Kcmil(336.4),
    outer=Trapezoidal(
        Aluminum1350O, 16, equivalent(in2(0.2641), 16), layers=2, outside_diameter=inch(0.667)
    ),
    core=Round(CoatedSteel, 7, inch(0.0885)),
)

ORIOLE = _entries["ORIOLE"] = B857(
    code_words=("Oriole",),
    designation=Kcmil(336.4),
    outer=Trapezoidal(Aluminum1350O, 18, inch(0.1367), layers=2, outside_diameter=inch(0.692)),
    core=Round(CoatedSteel, 7, inch(0.1059)),
)

FLICKER = _entries["FLICKER"] = B857(
    code_words=("Flicker",),
    designation=Kcmil(477),
    outer=Trapezoidal(
        Aluminum1350O, 18, equivalent(kcmil(477), 18), layers=2, outside_diameter=inch(0.78)
    ),
    core=Round(CoatedSteel, 7, inch(0.094)),
)

HAWK = _entries["HAWK"] = B857(
    code_words=("Hawk",),
    designation=Kcmil(477),
    outer=Trapezoidal(
        Aluminum1350O, 18, equivalent(kcmil(477), 18), layers=2, outside_diameter=inch(0.79)
    ),
    core=Round(CoatedSteel, 7, inch(0.1053)),
)

HEN = _entries["HEN"] = B857(
    code_words=("Hen",),
    designation=Kcmil(477),
    outer=Trapezoidal(Aluminum1350O, 22, inch(0.1472), layers=2, outside_diameter=inch(0.821)),
    core=Round(CoatedSteel, 7, inch(0.1261)),
)

PARAKEET = _entries["PARAKEET"] = B857(
    code_words=("Parakeet",),
    designation=Kcmil(556.5),
    outer=Trapezoidal(
        Aluminum1350O, 18, equivalent(kcmil(556.5), 18), layers=2, outside_diameter=inch(0.84)
    ),
    core=Round(CoatedSteel, 7, inch(0.1015)),
)

MOHAWK = _entries["MOHAWK"] = B857(
    code_words=("Mohawk",),
    designation=Kcmil(571.7),
    outer=Trapezoidal(
        Aluminum1350O, 18, equivalent(kcmil(571.7), 18), layers=2, outside_diameter=inch(0.85)
    ),
    core=Round(CoatedSteel, 7, inch(0.103)),
)

DOVE = _entries["DOVE"] = B857(
    code_words=("Dove",),
    designation=Kcmil(556.5),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(556.5), 20), layers=2, outside_diameter=inch(0.85)
    ),
    core=Round(CoatedSteel, 7, inch(0.1138)),
)

CALUMET = _entries["CALUMET"] = B857(
    code_words=("Calumet",),
    designation=Kcmil(565.3),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(565.3), 20), layers=2, outside_diameter=inch(0.86)
    ),
    core=Round(CoatedSteel, 7, inch(0.1146)),
)

ROOK = _entries["ROOK"] = B857(
    code_words=("Rook",),
    designation=Kcmil(636),
    outer=Trapezoidal(
        Aluminum1350O, 18, equivalent(kcmil(636), 18), layers=2, outside_diameter=inch(0.89)
    ),
    core=Round(CoatedSteel, 7, inch(0.1085)),
)

GROSBEAK = _entries["GROSBEAK"] = B857(
    code_words=("Grosbeak",),
    designation=Kcmil(636),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(636), 20), layers=2, outside_diameter=inch(0.91)
    ),
    core=Round(CoatedSteel, 7, inch(0.1216)),
)

MYSTIC = _entries["MYSTIC"] = B857(
    code_words=("Mystic",),
    designation=Kcmil(666.6),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(666.6), 20), layers=2, outside_diameter=inch(0.91)
    ),
    core=Round(CoatedSteel, 7, inch(0.1111)),
)

OSWEGO = _entries["OSWEGO"] = B857(
    code_words=("Oswego",),
    designation=Kcmil(664.8),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(664.8), 20), layers=2, outside_diameter=inch(0.93)
    ),
    core=Round(CoatedSteel, 7, inch(0.1244)),
)

SCOTER = _entries["SCOTER"] = B857(
    code_words=("Scoter",),
    designation=Kcmil(636),
    outer=Trapezoidal(
        Aluminum1350O, 22, equivalent(in2(0.4995), 22), layers=2, outside_diameter=inch(0.942)
    ),
    core=Round(CoatedSteel, 7, inch(0.1456)),
)

TERN = _entries["TERN"] = B857(
    code_words=("Tern",),
    designation=Kcmil(795),
    outer=Trapezoidal(
        Aluminum1350O, 17, equivalent(kcmil(795), 17), layers=2, outside_diameter=inch(0.96)
    ),
    core=Round(CoatedSteel, 7, inch(0.0886)),
)

MAUMEE = _entries["MAUMEE"] = B857(
    code_words=("Maumee",),
    designation=Kcmil(768.2),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(768.2), 20), layers=2, outside_diameter=inch(0.98)
    ),
    core=Round(CoatedSteel, 7, inch(0.1195)),
)

PUFFIN = _entries["PUFFIN"] = B857(
    code_words=("Puffin",),
    designation=Kcmil(795),
    outer=Trapezoidal(
        Aluminum1350O, 18, equivalent(kcmil(795), 18), layers=2, outside_diameter=inch(0.98)
    ),
    core=Round(CoatedSteel, 7, inch(0.1108)),
)

WABASH = _entries["WABASH"] = B857(
    code_words=("Wabash",),
    designation=Kcmil(762.8),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(762.8), 20), layers=2, outside_diameter=inch(0.99)
    ),
    core=Round(CoatedSteel, 7, inch(0.1331)),
)

CONDOR = _entries["CONDOR"] = B857(
    code_words=("Condor",),
    designation=Kcmil(795),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(795), 20), layers=2, outside_diameter=inch(0.99)
    ),
    core=Round(CoatedSteel, 7, inch(0.1213)),
)

DRAKE = _entries["DRAKE"] = B857(
    code_words=("Drake",),
    designation=Kcmil(795),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(795), 20), layers=2, outside_diameter=inch(1.01)
    ),
    core=Round(CoatedSteel, 7, inch(0.136)),
)

MALLARD = _entries["MALLARD"] = B857(
    code_words=("Mallard",),
    designation=Kcmil(795),
    outer=Trapezoidal(
        Aluminum1350O, 22, equivalent(kcmil(795), 22), layers=2, outside_diameter=inch(1.05)
    ),
    core=Round(CoatedSteel, 19, inch(0.0977)),
)

PHOENIX = _entries["PHOENIX"] = B857(
    code_words=("Phoenix",),
    designation=Kcmil(954),
    outer=Trapezoidal(
        Aluminum1350O, 30, equivalent(kcmil(954), 30), layers=3, outside_diameter=inch(1.05)
    ),
    core=Round(CoatedSteel, 7, inch(0.0837)),
)

CANARY = _entries["CANARY"] = B857(
    code_words=("Canary",),
    designation=Kcmil(900),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(in2(0.7069), 20), layers=2, outside_diameter=inch(1.055)
    ),
    core=Round(CoatedSteel, 7, inch(0.1291)),
)

RAIL = _entries["RAIL"] = B857(
    code_words=("Rail",),
    designation=Kcmil(954),
    outer=Trapezoidal(
        Aluminum1350O, 32, equivalent(kcmil(954), 32), layers=3, outside_diameter=inch(1.06)
    ),
    core=Round(CoatedSteel, 7, inch(0.0971)),
)

KETTLE = _entries["KETTLE"] = B857(
    code_words=("Kettle",),
    designation=Kcmil(957.2),
    outer=Trapezoidal(
        Aluminum1350O, 32, equivalent(kcmil(957.2), 32), layers=3, outside_diameter=inch(1.06)
    ),
    core=Round(CoatedSteel, 7, inch(0.0973)),
)

FRASER = _entries["FRASER"] = B857(
    code_words=("Fraser",),
    designation=Kcmil(946.7),
    outer=Trapezoidal(
        Aluminum1350O, 35, equivalent(kcmil(946.7), 35), layers=3, outside_diameter=inch(1.08)
    ),
    core=Round(CoatedSteel, 7, inch(0.1154)),
)

CARDINAL = _entries["CARDINAL"] = B857(
    code_words=("Cardinal",),
    designation=Kcmil(954),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(954), 20), layers=2, outside_diameter=inch(1.08)
    ),
    core=Round(CoatedSteel, 7, inch(0.1329)),
)

SNOWBIRD = _entries["SNOWBIRD"] = B857(
    code_words=("Snowbird",),
    designation=Kcmil(1033.5),
    outer=Trapezoidal(
        Aluminum1350O, 30, equivalent(kcmil(1033.5), 30), layers=3, outside_diameter=inch(1.09)
    ),
    core=Round(CoatedSteel, 7, inch(0.0871)),
)

COLUMBIA = _entries["COLUMBIA"] = B857(
    code_words=("Columbia",),
    designation=Kcmil(966.2),
    outer=Trapezoidal(
        Aluminum1350O, 21, equivalent(kcmil(966.2), 21), layers=2, outside_diameter=inch(1.09)
    ),
    core=Round(CoatedSteel, 7, inch(0.1338)),
)

ORTOLAN = _entries["ORTOLAN"] = B857(
    code_words=("Ortolan",),
    designation=Kcmil(1033.5),
    outer=Trapezoidal(
        Aluminum1350O, 32, equivalent(kcmil(1033.5), 32), layers=3, outside_diameter=inch(1.1)
    ),
    core=Round(CoatedSteel, 7, inch(0.101)),
)

SUWANNEE = _entries["SUWANNEE"] = B857(
    code_words=("Suwannee",),
    designation=Kcmil(959.6),
    outer=Trapezoidal(
        Aluminum1350O, 22, equivalent(kcmil(959.6), 22), layers=2, outside_diameter=inch(1.11)
    ),
    core=Round(CoatedSteel, 7, inch(0.1493)),
)

KCMIL_1080_20_7 = _entries["KCMIL_1080_20_7"] = B857(
    code_words=(),
    designation=Kcmil(1080),
    outer=Trapezoidal(
        Aluminum1350O, 20, equivalent(kcmil(1080), 20), layers=2, outside_diameter=inch(1.13)
    ),
    core=Round(CoatedSteel, 7, inch(0.1033)),
)

CURLEW = _entries["CURLEW"] = B857(
    code_words=("Curlew",),
    designation=Kcmil(1033.5),
    outer=Trapezoidal(
        Aluminum1350O, 21, equivalent(kcmil(1033.5), 21), layers=2, outside_diameter=inch(1.13)
    ),
    core=Round(CoatedSteel, 7, inch(0.1383)),
)

AVOCET = _entries["AVOCET"] = B857(
    code_words=("Avocet",),
    designation=Kcmil(1113),
    outer=Trapezoidal(
        Aluminum1350O, 30, equivalent(kcmil(1113), 30), layers=3, outside_diameter=inch(1.13)
    ),
    core=Round(CoatedSteel, 7, inch(0.0904)),
)

BLUEJAY = _entries["BLUEJAY"] = B857(
    code_words=("Bluejay",),
    designation=Kcmil(1113),
    outer=Trapezoidal(
        Aluminum1350O, 33, equivalent(kcmil(1113), 33), layers=3, outside_diameter=inch(1.14)
    ),
    core=Round(CoatedSteel, 7, inch(0.1049)),
)

CHEYENNE = _entries["CHEYENNE"] = B857(
    code_words=("Cheyenne",),
    designation=Kcmil(1168.1),
    outer=Trapezoidal(
        Aluminum1350O, 30, equivalent(kcmil(1168.1), 30), layers=3, outside_diameter=inch(1.16)
    ),
    core=Round(CoatedSteel, 7, inch(0.0926)),
)

GENESEE = _entries["GENESEE"] = B857(
    code_words=("Genesee",),
    designation=Kcmil(1158),
    outer=Trapezoidal(
        Aluminum1350O, 33, equivalent(kcmil(1158), 33), layers=3, outside_diameter=inch(1.17)
    ),
    core=Round(CoatedSteel, 7, inch(0.1078)),
)

OXBIRD = _entries["OXBIRD"] = B857(
    code_words=("Oxbird",),
    designation=Kcmil(1192.5),
    outer=Trapezoidal(
        Aluminum1350O, 30, equivalent(kcmil(1192.5), 30), layers=3, outside_diameter=inch(1.17)
    ),
    core=Round(CoatedSteel, 7, inch(0.0936)),
)

FINCH = _entries["FINCH"] = B857(
    code_words=("Finch",),
    designation=Kcmil(1113),
    outer=Trapezoidal(
        Aluminum1350O, 38, equivalent(kcmil(1113), 38), layers=3, outside_diameter=inch(1.19)
    ),
    core=Round(CoatedSteel, 19, inch(0.0862)),
)

BUNTING = _entries["BUNTING"] = B857(
    code_words=("Bunting",),
    designation=Kcmil(1192.5),
    outer=Trapezoidal(
        Aluminum1350O, 34, equivalent(in2(0.9366), 34), layers=3, outside_diameter=inch(1.181)
    ),
    core=Round(CoatedSteel, 7, inch(0.1085)),
)

HUDSON = _entries["HUDSON"] = B857(
    code_words=("Hudson",),
    designation=Kcmil(1158.4),
    outer=Trapezoidal(
        Aluminum1350O, 26, equivalent(in2(0.9096), 26), layers=2, outside_diameter=inch(1.196)
    ),
    core=Round(CoatedSteel, 7, inch(0.1467)),
)

CATAWBA = _entries["CATAWBA"] = B857(
    code_words=("Catawba", "Scissortail"),
    designation=Kcmil(1272),
    outer=Trapezoidal(
        Aluminum1350O, 30, equivalent(kcmil(1272), 30), layers=3, outside_diameter=inch(1.2)
    ),
    core=Round(CoatedSteel, 7, inch(0.0967)),
)

GRACKLE = _entries["GRACKLE"] = B857(
    code_words=("Grackle",),
    designation=Kcmil(1192.5),
    outer=Trapezoidal(
        Aluminum1350O, 38, equivalent(kcmil(1192.5), 38), layers=3, outside_diameter=inch(1.22)
    ),
    core=Round(CoatedSteel, 19, inch(0.0892)),
)

NELSON = _entries["NELSON"] = B857(
    code_words=("Nelson",),
    designation=Kcmil(1257.1),
    outer=Trapezoidal(
        Aluminum1350O, 35, equivalent(kcmil(1257.1), 35), layers=3, outside_diameter=inch(1.21)
    ),
    core=Round(CoatedSteel, 7, inch(0.1115)),
)

BITTERN = _entries["BITTERN"] = B857(
    code_words=("Bittern",),
    designation=Kcmil(1272),
    outer=Trapezoidal(
        Aluminum1350O, 35, equivalent(kcmil(1272), 35), layers=3, outside_diameter=inch(1.22)
    ),
    core=Round(CoatedSteel, 7, inch(0.1121)),
)

YUKON = _entries["YUKON"] = B857(
    code_words=("Yukon",),
    designation=Kcmil(1233.6),
    outer=Trapezoidal(
        Aluminum1350O, 38, equivalent(kcmil(1233.6), 38), layers=3, outside_diameter=inch(1.25)
    ),
    core=Round(CoatedSteel, 19, inch(0.091)),
)

PHEASANT = _entries["PHEASANT"] = B857(
    code_words=("Pheasant",),
    designation=Kcmil(1272),
    outer=Trapezoidal(
        Aluminum1350O, 39, equivalent(kcmil(1272), 39), layers=3, outside_diameter=inch(1.26)
    ),
    core=Round(CoatedSteel, 19, inch(0.0921)),
)

TRUCKEE = _entries["TRUCKEE"] = B857(
    code_words=("Truckee",),
    designation=Kcmil(1372.5),
    outer=Trapezoidal(
        Aluminum1350O, 30, equivalent(kcmil(1372.5), 30), layers=3, outside_diameter=inch(1.25)
    ),
    core=Round(CoatedSteel, 7, inch(0.1004)),
)

DIPPER = _entries["DIPPER"] = B857(
    code_words=("Dipper",),
    designation=Kcmil(1351.5),
    outer=Trapezoidal(
        Aluminum1350O, 35, equivalent(kcmil(1351.5), 35), layers=3, outside_diameter=inch(1.26)
    ),
    core=Round(CoatedSteel, 7, inch(0.1155)),
)

MACKENZIE = _entries["MACKENZIE"] = B857(
    code_words=("Mackenzie",),
    designation=Kcmil(1359.7),
    outer=Trapezoidal(
        Aluminum1350O, 36, equivalent(kcmil(1359.7), 36), layers=3, outside_diameter=inch(1.26)
    ),
    core=Round(CoatedSteel, 7, inch(0.1159)),
)

THAMES = _entries["THAMES"] = B857(
    code_words=("Thames",),
    designation=Kcmil(1334.6),
    outer=Trapezoidal(
        Aluminum1350O, 39, equivalent(kcmil(1334.6), 39), layers=3, outside_diameter=inch(1.29)
    ),
    core=Round(CoatedSteel, 19, inch(0.0944)),
)

MARTIN = _entries["MARTIN"] = B857(
    code_words=("Martin",),
    designation=Kcmil(1351.5),
    outer=Trapezoidal(
        Aluminum1350O, 39, equivalent(kcmil(1351.5), 39), layers=3, outside_diameter=inch(1.3)
    ),
    core=Round(CoatedSteel, 19, inch(0.0949)),
)

BOBOLINK = _entries["BOBOLINK"] = B857(
    code_words=("Bobolink",),
    designation=Kcmil(1431),
    outer=Trapezoidal(
        Aluminum1350O, 36, equivalent(kcmil(1431), 36), layers=3, outside_diameter=inch(1.29)
    ),
    core=Round(CoatedSteel, 7, inch(0.1189)),
)

ST_CROIX = _entries["ST_CROIX"] = B857(
    code_words=("St. Croix", "St.Croix"),
    designation=Kcmil(1467.8),
    outer=Trapezoidal(
        Aluminum1350O, 33, equivalent(kcmil(1467.8), 33), layers=3, outside_diameter=inch(1.29)
    ),
    core=Round(CoatedSteel, 7, inch(0.1041)),
)

MIRAMICHI = _entries["MIRAMICHI"] = B857(
    code_words=("Miramichi",),
    designation=Kcmil(1455.3),
    outer=Trapezoidal(
        Aluminum1350O, 36, equivalent(kcmil(1455.3), 36), layers=3, outside_diameter=inch(1.3)
    ),
    core=Round(CoatedSteel, 7, inch(0.12)),
)

PLOVER = _entries["PLOVER"] = B857(
    code_words=("Plover",),
    designation=Kcmil(1431),
    outer=Trapezoidal(
        Aluminum1350O, 37, equivalent(in2(1.1239), 37), layers=3, outside_diameter=inch(1.337)
    ),
    core=Round(CoatedSteel, 19, inch(0.0977)),
)

MERRIMACK = _entries["MERRIMACK"] = B857(
    code_words=("Merrimack",),
    designation=Kcmil(1433.6),
    outer=Trapezoidal(
        Aluminum1350O, 39, equivalent(kcmil(1433.6), 39), layers=3, outside_diameter=inch(1.34)
    ),
    core=Round(CoatedSteel, 19, inch(0.0978)),
)

PLATTE = _entries["PLATTE"] = B857(
    code_words=("Platte",),
    designation=Kcmil(1569),
    outer=Trapezoidal(
        Aluminum1350O, 33, equivalent(kcmil(1569), 33), layers=3, outside_diameter=inch(1.33)
    ),
    core=Round(CoatedSteel, 7, inch(0.1074)),
)

POTOMAC = _entries["POTOMAC"] = B857(
    code_words=("Potomac",),
    designation=Kcmil(1557.4),
    outer=Trapezoidal(
        Aluminum1350O, 36, equivalent(kcmil(1557.4), 36), layers=3, outside_diameter=inch(1.35)
    ),
    core=Round(CoatedSteel, 7, inch(0.1241)),
)

LAPWING = _entries["LAPWING"] = B857(
    code_words=("Lapwing",),
    designation=Kcmil(1590),
    outer=Trapezoidal(
        Aluminum1350O, 36, equivalent(kcmil(1590), 36), layers=3, outside_diameter=inch(1.36)
    ),
    core=Round(CoatedSteel, 7, inch(0.1253)),
)

RIO_GRANDE = _entries["RIO_GRANDE"] = B857(
    code_words=("Rio Grande",),
    designation=Kcmil(1533.3),
    outer=Trapezoidal(
        Aluminum1350O, 39, equivalent(kcmil(1533.3), 39), layers=3, outside_diameter=inch(1.38)
    ),
    core=Round(CoatedSteel, 19, inch(0.1012)),
)

SCHUYLKILL = _entries["SCHUYLKILL"] = B857(
    code_words=("Schuylkill",),
    designation=Kcmil(1657.4),
    outer=Trapezoidal(
        Aluminum1350O, 36, equivalent(kcmil(1657.4), 36), layers=3, outside_diameter=inch(1.39)
    ),
    core=Round(CoatedSteel, 7, inch(0.128)),
)

FALCON = _entries["FALCON"] = B857(
    code_words=("Falcon",),
    designation=Kcmil(1590),
    outer=Trapezoidal(
        Aluminum1350O, 42, equivalent(kcmil(1590), 42), layers=3, outside_diameter=inch(1.41)
    ),
    core=Round(CoatedSteel, 19, inch(0.103)),
)

PECOS = _entries["PECOS"] = B857(
    code_words=("Pecos",),
    designation=Kcmil(1622),
    outer=Trapezoidal(
        Aluminum1350O, 39, equivalent(kcmil(1622), 39), layers=3, outside_diameter=inch(1.42)
    ),
    core=Round(CoatedSteel, 19, inch(0.1064)),
)

PEE_DEE = _entries["PEE_DEE"] = B857(
    code_words=("Pee Dee",),
    designation=Kcmil(1758.6),
    outer=Trapezoidal(
        Aluminum1350O, 37, equivalent(kcmil(1758.6), 37), layers=3, outside_diameter=inch(1.43)
    ),
    core=Round(CoatedSteel, 7, inch(0.1319)),
)

CHUKAR = _entries["CHUKAR"] = B857(
    code_words=("Chukar",),
    designation=Kcmil(1780),
    outer=Trapezoidal(
        Aluminum1350O, 37, equivalent(kcmil(1780), 37), layers=3, outside_diameter=inch(1.45)
    ),
    core=Round(CoatedSteel, 19, inch(0.0874)),
)

JAMES = _entries["JAMES"] = B857(
    code_words=("James",),
    designation=Kcmil(1730.6),
    outer=Trapezoidal(
        Aluminum1350O, 39, equivalent(kcmil(1730.6), 39), layers=3, outside_diameter=inch(1.47)
    ),
    core=Round(CoatedSteel, 19, inch(0.1075)),
)

ATHABASKA = _entries["ATHABASKA"] = B857(
    code_words=("Athabaska",),
    designation=Kcmil(1949.6),
    outer=Trapezoidal(
        Aluminum1350O, 44, equivalent(in2(1.5312), 44), layers=3, outside_diameter=inch(1.504)
    ),
    core=Round(CoatedSteel, 7, inch(0.1392)),
)

CUMBERLAND = _entries["CUMBERLAND"] = B857(
    code_words=("Cumberland",),
    designation=Kcmil(1926.9),
    outer=Trapezoidal(
        Aluminum1350O, 42, equivalent(kcmil(1926.9), 42), layers=3, outside_diameter=inch(1.55)
    ),
    core=Round(CoatedSteel, 19, inch(0.1133)),
)

POWDER = _entries["POWDER"] = B857(
    code_words=("Powder",),
    designation=Kcmil(2153.8),
    outer=Trapezoidal(
        Aluminum1350O, 64, equivalent(kcmil(2153.8), 64), layers=4, outside_diameter=inch(1.6)
    ),
    core=Round(CoatedSteel, 19, inch(0.0961)),
)

BLUEBIRD = _entries["BLUEBIRD"] = B857(
    code_words=("Bluebird",),
    designation=Kcmil(2156),
    outer=Trapezoidal(
        Aluminum1350O, 64, equivalent(kcmil(2156), 64), layers=4, outside_diameter=inch(1.61)
    ),
    core=Round(CoatedSteel, 19, inch(0.0961)),
)

SANTEE = _entries["SANTEE"] = B857(
    code_words=("Santee",),
    designation=Kcmil(2627.3),
    outer=Trapezoidal(
        Aluminum1350O, 64, equivalent(kcmil(2627.3), 64), layers=4, outside_diameter=inch(1.76)
    ),
    core=Round(CoatedSteel, 19, inch(0.1062)),
)

SCISSORTAIL = CATAWBA


group = Group("conductors.astm.b857", B857, __file__, _entries, aliases={"SCISSORTAIL": "CATAWBA"})
