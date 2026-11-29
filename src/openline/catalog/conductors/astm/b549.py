"""ASTM B549: ACSR/AW, aluminum 1350 around an aluminum-clad steel core."""

from openline.catalog._group import Group
from openline.conductors.astm import B549
from openline.conductors.designations import Gauge, Kcmil
from openline.conductors.strands import Round
from openline.materials import Aluminum1350H19, AluminumCladSteel
from openline.units import inch

_entries: dict[str, B549] = {}

MAGPIE = _entries["MAGPIE"] = B549(
    code_words=("Magpie",),
    designation=Kcmil(20.87),
    outer=Round(Aluminum1350H19, 3, inch(0.0834)),
    core=Round(AluminumCladSteel, 4, inch(0.0834)),
)

SWAN = _entries["SWAN"] = B549(
    code_words=("Swan",),
    designation=Gauge(4),
    outer=Round(Aluminum1350H19, 6, inch(0.0834)),
    core=Round(AluminumCladSteel, 1, inch(0.0834)),
)

SWANATE = _entries["SWANATE"] = B549(
    code_words=("Swanate",),
    designation=Gauge(4),
    outer=Round(Aluminum1350H19, 7, inch(0.0772)),
    core=Round(AluminumCladSteel, 1, inch(0.1029)),
)

SWALLOW = _entries["SWALLOW"] = B549(
    code_words=("Swallow",),
    designation=Gauge(3),
    outer=Round(Aluminum1350H19, 6, inch(0.0937)),
    core=Round(AluminumCladSteel, 1, inch(0.0937)),
)

ALBATROSS = _entries["ALBATROSS"] = B549(
    code_words=("Albatross",),
    designation=Kcmil(54.95),
    outer=Round(Aluminum1350H19, 7, inch(0.0886)),
    core=Round(AluminumCladSteel, 1, inch(0.1181)),
)

SHRIKE = _entries["SHRIKE"] = B549(
    code_words=("Shrike",),
    designation=Kcmil(33.185),
    outer=Round(Aluminum1350H19, 3, inch(0.1052)),
    core=Round(AluminumCladSteel, 4, inch(0.1052)),
)

SPARROW = _entries["SPARROW"] = B549(
    code_words=("Sparrow",),
    designation=Gauge(2),
    outer=Round(Aluminum1350H19, 6, inch(0.1052)),
    core=Round(AluminumCladSteel, 1, inch(0.1052)),
)

SPARATE = _entries["SPARATE"] = B549(
    code_words=("Sparate",),
    designation=Gauge(2),
    outer=Round(Aluminum1350H19, 7, inch(0.0974)),
    core=Round(AluminumCladSteel, 1, inch(0.1299)),
)

ROBIN = _entries["ROBIN"] = B549(
    code_words=("Robin",),
    designation=Gauge(1),
    outer=Round(Aluminum1350H19, 6, inch(0.1181)),
    core=Round(AluminumCladSteel, 1, inch(0.1181)),
)

GROUSE = _entries["GROUSE"] = B549(
    code_words=("Grouse",),
    designation=Kcmil(80),
    outer=Round(Aluminum1350H19, 8, inch(0.1)),
    core=Round(AluminumCladSteel, 1, inch(0.167)),
)

SNIPE = _entries["SNIPE"] = B549(
    code_words=("Snipe",),
    designation=Kcmil(52.77),
    outer=Round(Aluminum1350H19, 3, inch(0.1326)),
    core=Round(AluminumCladSteel, 4, inch(0.1326)),
)

RAVEN = _entries["RAVEN"] = B549(
    code_words=("Raven",),
    designation=Gauge(0),
    outer=Round(Aluminum1350H19, 6, inch(0.1327)),
    core=Round(AluminumCladSteel, 1, inch(0.1327)),
)

SHOEBILL = _entries["SHOEBILL"] = B549(
    code_words=("Shoebill",),
    designation=Kcmil(57.5),
    outer=Round(Aluminum1350H19, 3, inch(0.1384)),
    core=Round(AluminumCladSteel, 4, inch(0.1384)),
)

LOON = _entries["LOON"] = B549(
    code_words=("Loon",),
    designation=Kcmil(66.54),
    outer=Round(Aluminum1350H19, 3, inch(0.1489)),
    core=Round(AluminumCladSteel, 4, inch(0.1489)),
)

QUAIL = _entries["QUAIL"] = B549(
    code_words=("Quail",),
    designation=Gauge(-1),
    outer=Round(Aluminum1350H19, 6, inch(0.1489)),
    core=Round(AluminumCladSteel, 1, inch(0.1489)),
)

PETREL = _entries["PETREL"] = B549(
    code_words=("Petrel",),
    designation=Kcmil(101.8),
    outer=Round(Aluminum1350H19, 12, inch(0.0921)),
    core=Round(AluminumCladSteel, 7, inch(0.0921)),
)

MINORCA = _entries["MINORCA"] = B549(
    code_words=("Minorca",),
    designation=Kcmil(110.8),
    outer=Round(Aluminum1350H19, 12, inch(0.0961)),
    core=Round(AluminumCladSteel, 7, inch(0.0961)),
)

PIGEON = _entries["PIGEON"] = B549(
    code_words=("Pigeon",),
    designation=Gauge(-2),
    outer=Round(Aluminum1350H19, 6, inch(0.1672)),
    core=Round(AluminumCladSteel, 1, inch(0.1672)),
)

LEGHORN = _entries["LEGHORN"] = B549(
    code_words=("Leghorn",),
    designation=Kcmil(134.6),
    outer=Round(Aluminum1350H19, 12, inch(0.1059)),
    core=Round(AluminumCladSteel, 7, inch(0.1059)),
)

JAEGER = _entries["JAEGER"] = B549(
    code_words=("Jaeger",),
    designation=Kcmil(228.2),
    outer=Round(Aluminum1350H19, 18, inch(0.1126)),
    core=Round(AluminumCladSteel, 1, inch(0.1126)),
)

PENGUIN = _entries["PENGUIN"] = B549(
    code_words=("Penguin",),
    designation=Gauge(-3),
    outer=Round(Aluminum1350H19, 6, inch(0.1878)),
    core=Round(AluminumCladSteel, 1, inch(0.1878)),
)

GUINEA = _entries["GUINEA"] = B549(
    code_words=("Guinea",),
    designation=Kcmil(159),
    outer=Round(Aluminum1350H19, 12, inch(0.1151)),
    core=Round(AluminumCladSteel, 7, inch(0.1151)),
)

AUK = _entries["AUK"] = B549(
    code_words=("Auk",),
    designation=Kcmil(203),
    outer=Round(Aluminum1350H19, 8, inch(0.1593)),
    core=Round(AluminumCladSteel, 7, inch(0.0885)),
)

DOTTEREL = _entries["DOTTEREL"] = B549(
    code_words=("Dotterel",),
    designation=Kcmil(176.9),
    outer=Round(Aluminum1350H19, 12, inch(0.1214)),
    core=Round(AluminumCladSteel, 7, inch(0.1214)),
)

WAXWING = _entries["WAXWING"] = B549(
    code_words=("Waxwing",),
    designation=Kcmil(266.8),
    outer=Round(Aluminum1350H19, 18, inch(0.1217)),
    core=Round(AluminumCladSteel, 1, inch(0.1217)),
)

SPOONBILL = _entries["SPOONBILL"] = B549(
    code_words=("Spoonbill",),
    designation=Kcmil(266.8),
    outer=Round(Aluminum1350H19, 22, inch(0.1101)),
    core=Round(AluminumCladSteel, 7, inch(0.0612)),
)

SCAUP = _entries["SCAUP"] = B549(
    code_words=("Scaup",),
    designation=Kcmil(266.8),
    outer=Round(Aluminum1350H19, 24, inch(0.1054)),
    core=Round(AluminumCladSteel, 7, inch(0.0703)),
)

DORKING = _entries["DORKING"] = B549(
    code_words=("Dorking",),
    designation=Kcmil(190.8),
    outer=Round(Aluminum1350H19, 12, inch(0.1261)),
    core=Round(AluminumCladSteel, 7, inch(0.1261)),
)

PARTRIDGE = _entries["PARTRIDGE"] = B549(
    code_words=("Partridge",),
    designation=Kcmil(266.8),
    outer=Round(Aluminum1350H19, 26, inch(0.1013)),
    core=Round(AluminumCladSteel, 7, inch(0.0788)),
)

JUNCO = _entries["JUNCO"] = B549(
    code_words=("Junco",),
    designation=Kcmil(266.8),
    outer=Round(Aluminum1350H19, 30, inch(0.0943)),
    core=Round(AluminumCladSteel, 7, inch(0.0943)),
)

COCHIN = _entries["COCHIN"] = B549(
    code_words=("Cochin",),
    designation=Kcmil(211.3),
    outer=Round(Aluminum1350H19, 12, inch(0.1327)),
    core=Round(AluminumCladSteel, 7, inch(0.1327)),
)

OSTRICH = _entries["OSTRICH"] = B549(
    code_words=("Ostrich",),
    designation=Kcmil(300),
    outer=Round(Aluminum1350H19, 26, inch(0.1074)),
    core=Round(AluminumCladSteel, 7, inch(0.0835)),
)

MERLIN = _entries["MERLIN"] = B549(
    code_words=("Merlin",),
    designation=Kcmil(336.4),
    outer=Round(Aluminum1350H19, 18, inch(0.1367)),
    core=Round(AluminumCladSteel, 1, inch(0.1367)),
)

TROGON = _entries["TROGON"] = B549(
    code_words=("Trogon",),
    designation=Kcmil(336.4),
    outer=Round(Aluminum1350H19, 20, inch(0.1297)),
    core=Round(AluminumCladSteel, 7, inch(0.0576)),
)

WOODCOCK = _entries["WOODCOCK"] = B549(
    code_words=("Woodcock",),
    designation=Kcmil(336.4),
    outer=Round(Aluminum1350H19, 22, inch(0.1237)),
    core=Round(AluminumCladSteel, 7, inch(0.0687)),
)

WIDGEON = _entries["WIDGEON"] = B549(
    code_words=("Widgeon",),
    designation=Kcmil(336.4),
    outer=Round(Aluminum1350H19, 24, inch(0.1184)),
    core=Round(AluminumCladSteel, 7, inch(0.0789)),
)

BRAHMA = _entries["BRAHMA"] = B549(
    code_words=("Brahma",),
    designation=Kcmil(203.2),
    outer=Round(Aluminum1350H19, 16, inch(0.1127)),
    core=Round(AluminumCladSteel, 19, inch(0.0977)),
)

LINNET = _entries["LINNET"] = B549(
    code_words=("Linnet",),
    designation=Kcmil(336.4),
    outer=Round(Aluminum1350H19, 26, inch(0.1137)),
    core=Round(AluminumCladSteel, 7, inch(0.0884)),
)

ORIOLE = _entries["ORIOLE"] = B549(
    code_words=("Oriole",),
    designation=Kcmil(336.4),
    outer=Round(Aluminum1350H19, 30, inch(0.1059)),
    core=Round(AluminumCladSteel, 7, inch(0.1059)),
)

CHICKADEE = _entries["CHICKADEE"] = B549(
    code_words=("Chickadee",),
    designation=Kcmil(397.5),
    outer=Round(Aluminum1350H19, 18, inch(0.1486)),
    core=Round(AluminumCladSteel, 1, inch(0.1486)),
)

PTARMIGAN = _entries["PTARMIGAN"] = B549(
    code_words=("Ptarmigan",),
    designation=Kcmil(397.5),
    outer=Round(Aluminum1350H19, 20, inch(0.141)),
    core=Round(AluminumCladSteel, 7, inch(0.0627)),
)

STORK = _entries["STORK"] = B549(
    code_words=("Stork",),
    designation=Kcmil(397.5),
    outer=Round(Aluminum1350H19, 22, inch(0.1344)),
    core=Round(AluminumCladSteel, 7, inch(0.0747)),
)

BRANT = _entries["BRANT"] = B549(
    code_words=("Brant",),
    designation=Kcmil(397.5),
    outer=Round(Aluminum1350H19, 24, inch(0.1287)),
    core=Round(AluminumCladSteel, 7, inch(0.0858)),
)

IBIS = _entries["IBIS"] = B549(
    code_words=("Ibis",),
    designation=Kcmil(397.5),
    outer=Round(Aluminum1350H19, 26, inch(0.1236)),
    core=Round(AluminumCladSteel, 7, inch(0.0961)),
)

LARK = _entries["LARK"] = B549(
    code_words=("Lark",),
    designation=Kcmil(397.5),
    outer=Round(Aluminum1350H19, 30, inch(0.1151)),
    core=Round(AluminumCladSteel, 7, inch(0.1151)),
)

PELICAN = _entries["PELICAN"] = B549(
    code_words=("Pelican",),
    designation=Kcmil(477),
    outer=Round(Aluminum1350H19, 18, inch(0.1628)),
    core=Round(AluminumCladSteel, 1, inch(0.1628)),
)

TAILORBIRD = _entries["TAILORBIRD"] = B549(
    code_words=("Tailorbird",),
    designation=Kcmil(477),
    outer=Round(Aluminum1350H19, 20, inch(0.1544)),
    core=Round(AluminumCladSteel, 7, inch(0.0686)),
)

TOUCAN = _entries["TOUCAN"] = B549(
    code_words=("Toucan",),
    designation=Kcmil(477),
    outer=Round(Aluminum1350H19, 22, inch(0.1472)),
    core=Round(AluminumCladSteel, 7, inch(0.0818)),
)

FLICKER = _entries["FLICKER"] = B549(
    code_words=("Flicker",),
    designation=Kcmil(477),
    outer=Round(Aluminum1350H19, 24, inch(0.141)),
    core=Round(AluminumCladSteel, 7, inch(0.094)),
)

HAWK = _entries["HAWK"] = B549(
    code_words=("Hawk",),
    designation=Kcmil(477),
    outer=Round(Aluminum1350H19, 26, inch(0.1354)),
    core=Round(AluminumCladSteel, 7, inch(0.1053)),
)

OSPREY = _entries["OSPREY"] = B549(
    code_words=("Osprey",),
    designation=Kcmil(556.5),
    outer=Round(Aluminum1350H19, 18, inch(0.1758)),
    core=Round(AluminumCladSteel, 1, inch(0.1758)),
)

HEN = _entries["HEN"] = B549(
    code_words=("Hen",),
    designation=Kcmil(477),
    outer=Round(Aluminum1350H19, 30, inch(0.1261)),
    core=Round(AluminumCladSteel, 7, inch(0.1261)),
)

TODY = _entries["TODY"] = B549(
    code_words=("Tody",),
    designation=Kcmil(556.5),
    outer=Round(Aluminum1350H19, 20, inch(0.1668)),
    core=Round(AluminumCladSteel, 7, inch(0.0741)),
)

SAPSUCKER = _entries["SAPSUCKER"] = B549(
    code_words=("Sapsucker",),
    designation=Kcmil(556.5),
    outer=Round(Aluminum1350H19, 22, inch(0.159)),
    core=Round(AluminumCladSteel, 7, inch(0.0883)),
)

HERON = _entries["HERON"] = B549(
    code_words=("Heron",),
    designation=Kcmil(500),
    outer=Round(Aluminum1350H19, 30, inch(0.1291)),
    core=Round(AluminumCladSteel, 7, inch(0.1291)),
)

PARAKEET = _entries["PARAKEET"] = B549(
    code_words=("Parakeet",),
    designation=Kcmil(556.5),
    outer=Round(Aluminum1350H19, 24, inch(0.1523)),
    core=Round(AluminumCladSteel, 7, inch(0.1015)),
)

DOVE = _entries["DOVE"] = B549(
    code_words=("Dove",),
    designation=Kcmil(556.5),
    outer=Round(Aluminum1350H19, 26, inch(0.1463)),
    core=Round(AluminumCladSteel, 7, inch(0.1138)),
)

SWIFT = _entries["SWIFT"] = B549(
    code_words=("Swift",),
    designation=Kcmil(636),
    outer=Round(Aluminum1350H19, 36, inch(0.1329)),
    core=Round(AluminumCladSteel, 1, inch(0.1329)),
)

KINGBIRD = _entries["KINGBIRD"] = B549(
    code_words=("Kingbird",),
    designation=Kcmil(636),
    outer=Round(Aluminum1350H19, 18, inch(0.188)),
    core=Round(AluminumCladSteel, 1, inch(0.188)),
)

TURACOS = _entries["TURACOS"] = B549(
    code_words=("Turacos",),
    designation=Kcmil(636),
    outer=Round(Aluminum1350H19, 20, inch(0.1783)),
    core=Round(AluminumCladSteel, 7, inch(0.0792)),
)

DUCK = _entries["DUCK"] = B549(
    code_words=("Duck",),
    designation=Kcmil(605),
    outer=Round(Aluminum1350H19, 54, inch(0.1058)),
    core=Round(AluminumCladSteel, 7, inch(0.1058)),
)

PEACOCK = _entries["PEACOCK"] = B549(
    code_words=("Peacock",),
    designation=Kcmil(605),
    outer=Round(Aluminum1350H19, 24, inch(0.1588)),
    core=Round(AluminumCladSteel, 7, inch(0.1059)),
)

EAGLE = _entries["EAGLE"] = B549(
    code_words=("Eagle",),
    designation=Kcmil(556.5),
    outer=Round(Aluminum1350H19, 30, inch(0.1362)),
    core=Round(AluminumCladSteel, 7, inch(0.1362)),
)

GOLDFINCH = _entries["GOLDFINCH"] = B549(
    code_words=("Goldfinch",),
    designation=Kcmil(636),
    outer=Round(Aluminum1350H19, 22, inch(0.17)),
    core=Round(AluminumCladSteel, 7, inch(0.0944)),
)

SQUAB = _entries["SQUAB"] = B549(
    code_words=("Squab",),
    designation=Kcmil(605),
    outer=Round(Aluminum1350H19, 26, inch(0.1525)),
    core=Round(AluminumCladSteel, 7, inch(0.1186)),
)

GOOSE = _entries["GOOSE"] = B549(
    code_words=("Goose",),
    designation=Kcmil(636),
    outer=Round(Aluminum1350H19, 54, inch(0.1085)),
    core=Round(AluminumCladSteel, 7, inch(0.1085)),
)

ROOK = _entries["ROOK"] = B549(
    code_words=("Rook",),
    designation=Kcmil(636),
    outer=Round(Aluminum1350H19, 24, inch(0.1628)),
    core=Round(AluminumCladSteel, 7, inch(0.1085)),
)

GROSBEAK = _entries["GROSBEAK"] = B549(
    code_words=("Grosbeak",),
    designation=Kcmil(636),
    outer=Round(Aluminum1350H19, 26, inch(0.1564)),
    core=Round(AluminumCladSteel, 7, inch(0.1216)),
)

TEAL = _entries["TEAL"] = B549(
    code_words=("Teal",),
    designation=Kcmil(605),
    outer=Round(Aluminum1350H19, 30, inch(0.142)),
    core=Round(AluminumCladSteel, 19, inch(0.0852)),
)

WOOD_DUCK = _entries["WOOD_DUCK"] = B549(
    code_words=("Wood Duck",),
    designation=Kcmil(605),
    outer=Round(Aluminum1350H19, 30, inch(0.142)),
    core=Round(AluminumCladSteel, 7, inch(0.142)),
)

GULL = _entries["GULL"] = B549(
    code_words=("Gull",),
    designation=Kcmil(666.6),
    outer=Round(Aluminum1350H19, 54, inch(0.1111)),
    core=Round(AluminumCladSteel, 7, inch(0.1111)),
)

FLAMINGO = _entries["FLAMINGO"] = B549(
    code_words=("Flamingo",),
    designation=Kcmil(666.6),
    outer=Round(Aluminum1350H19, 24, inch(0.1667)),
    core=Round(AluminumCladSteel, 7, inch(0.1111)),
)

GANNET = _entries["GANNET"] = B549(
    code_words=("Gannet",),
    designation=Kcmil(666.6),
    outer=Round(Aluminum1350H19, 26, inch(0.1601)),
    core=Round(AluminumCladSteel, 7, inch(0.1245)),
)

EGRET = _entries["EGRET"] = B549(
    code_words=("Egret",),
    designation=Kcmil(636),
    outer=Round(Aluminum1350H19, 30, inch(0.1456)),
    core=Round(AluminumCladSteel, 19, inch(0.0874)),
)

SCOTER = _entries["SCOTER"] = B549(
    code_words=("Scoter",),
    designation=Kcmil(636),
    outer=Round(Aluminum1350H19, 30, inch(0.1456)),
    core=Round(AluminumCladSteel, 7, inch(0.1456)),
)

CROW = _entries["CROW"] = B549(
    code_words=("Crow",),
    designation=Kcmil(715.5),
    outer=Round(Aluminum1350H19, 54, inch(0.1151)),
    core=Round(AluminumCladSteel, 7, inch(0.1151)),
)

STILT = _entries["STILT"] = B549(
    code_words=("Stilt",),
    designation=Kcmil(715.5),
    outer=Round(Aluminum1350H19, 24, inch(0.1727)),
    core=Round(AluminumCladSteel, 7, inch(0.1151)),
)

COOT = _entries["COOT"] = B549(
    code_words=("Coot",),
    designation=Kcmil(795),
    outer=Round(Aluminum1350H19, 36, inch(0.1486)),
    core=Round(AluminumCladSteel, 1, inch(0.1486)),
)

STARLING = _entries["STARLING"] = B549(
    code_words=("Starling",),
    designation=Kcmil(715.5),
    outer=Round(Aluminum1350H19, 26, inch(0.1659)),
    core=Round(AluminumCladSteel, 7, inch(0.129)),
)

MACAW = _entries["MACAW"] = B549(
    code_words=("Macaw",),
    designation=Kcmil(795),
    outer=Round(Aluminum1350H19, 42, inch(0.1376)),
    core=Round(AluminumCladSteel, 7, inch(0.0764)),
)

TERN = _entries["TERN"] = B549(
    code_words=("Tern",),
    designation=Kcmil(795),
    outer=Round(Aluminum1350H19, 45, inch(0.1329)),
    core=Round(AluminumCladSteel, 7, inch(0.0886)),
)

TURBIT = _entries["TURBIT"] = B549(
    code_words=("Turbit",),
    designation=Kcmil(795),
    outer=Round(Aluminum1350H19, 20, inch(0.1994)),
    core=Round(AluminumCladSteel, 7, inch(0.0886)),
)

PUFFIN = _entries["PUFFIN"] = B549(
    code_words=("Puffin",),
    designation=Kcmil(795),
    outer=Round(Aluminum1350H19, 22, inch(0.1901)),
    core=Round(AluminumCladSteel, 7, inch(0.1056)),
)

REDWING = _entries["REDWING"] = B549(
    code_words=("Redwing",),
    designation=Kcmil(715.5),
    outer=Round(Aluminum1350H19, 30, inch(0.1544)),
    core=Round(AluminumCladSteel, 19, inch(0.0926)),
)

CONDOR = _entries["CONDOR"] = B549(
    code_words=("Condor",),
    designation=Kcmil(795),
    outer=Round(Aluminum1350H19, 54, inch(0.1213)),
    core=Round(AluminumCladSteel, 7, inch(0.1213)),
)

CUCKOO = _entries["CUCKOO"] = B549(
    code_words=("Cuckoo",),
    designation=Kcmil(795),
    outer=Round(Aluminum1350H19, 24, inch(0.182)),
    core=Round(AluminumCladSteel, 7, inch(0.1213)),
)

DRAKE = _entries["DRAKE"] = B549(
    code_words=("Drake",),
    designation=Kcmil(795),
    outer=Round(Aluminum1350H19, 26, inch(0.1749)),
    core=Round(AluminumCladSteel, 7, inch(0.136)),
)

RUDDY = _entries["RUDDY"] = B549(
    code_words=("Ruddy",),
    designation=Kcmil(900),
    outer=Round(Aluminum1350H19, 45, inch(0.1414)),
    core=Round(AluminumCladSteel, 7, inch(0.0943)),
)

MALLARD = _entries["MALLARD"] = B549(
    code_words=("Mallard",),
    designation=Kcmil(795),
    outer=Round(Aluminum1350H19, 30, inch(0.1628)),
    core=Round(AluminumCladSteel, 19, inch(0.0977)),
)

SKIMMER = _entries["SKIMMER"] = B549(
    code_words=("Skimmer",),
    designation=Kcmil(795),
    outer=Round(Aluminum1350H19, 30, inch(0.1628)),
    core=Round(AluminumCladSteel, 7, inch(0.1628)),
)

CATBIRD = _entries["CATBIRD"] = B549(
    code_words=("Catbird",),
    designation=Kcmil(954),
    outer=Round(Aluminum1350H19, 36, inch(0.1628)),
    core=Round(AluminumCladSteel, 1, inch(0.1628)),
)

PHOENIX = _entries["PHOENIX"] = B549(
    code_words=("Phoenix",),
    designation=Kcmil(954),
    outer=Round(Aluminum1350H19, 42, inch(0.1507)),
    core=Round(AluminumCladSteel, 7, inch(0.0837)),
)

CANARY = _entries["CANARY"] = B549(
    code_words=("Canary",),
    designation=Kcmil(900),
    outer=Round(Aluminum1350H19, 54, inch(0.1291)),
    core=Round(AluminumCladSteel, 7, inch(0.1291)),
)

CORNCRAKE = _entries["CORNCRAKE"] = B549(
    code_words=("Corncrake",),
    designation=Kcmil(954),
    outer=Round(Aluminum1350H19, 20, inch(0.2184)),
    core=Round(AluminumCladSteel, 7, inch(0.0971)),
)

RAIL = _entries["RAIL"] = B549(
    code_words=("Rail",),
    designation=Kcmil(954),
    outer=Round(Aluminum1350H19, 45, inch(0.1456)),
    core=Round(AluminumCladSteel, 7, inch(0.0971)),
)

TOWHEE = _entries["TOWHEE"] = B549(
    code_words=("Towhee",),
    designation=Kcmil(954),
    outer=Round(Aluminum1350H19, 48, inch(0.141)),
    core=Round(AluminumCladSteel, 7, inch(0.1097)),
)

TANAGER = _entries["TANAGER"] = B549(
    code_words=("Tanager",),
    designation=Kcmil(1033.5),
    outer=Round(Aluminum1350H19, 36, inch(0.1694)),
    core=Round(AluminumCladSteel, 1, inch(0.1694)),
)

CARDINAL = _entries["CARDINAL"] = B549(
    code_words=("Cardinal",),
    designation=Kcmil(954),
    outer=Round(Aluminum1350H19, 54, inch(0.1329)),
    core=Round(AluminumCladSteel, 7, inch(0.1329)),
)

REDBIRD = _entries["REDBIRD"] = B549(
    code_words=("Redbird",),
    designation=Kcmil(954),
    outer=Round(Aluminum1350H19, 24, inch(0.1994)),
    core=Round(AluminumCladSteel, 7, inch(0.1329)),
)

SNOWBIRD = _entries["SNOWBIRD"] = B549(
    code_words=("Snowbird",),
    designation=Kcmil(1033.5),
    outer=Round(Aluminum1350H19, 42, inch(0.1569)),
    core=Round(AluminumCladSteel, 7, inch(0.0872)),
)

ORTOLAN = _entries["ORTOLAN"] = B549(
    code_words=("Ortolan",),
    designation=Kcmil(1033.5),
    outer=Round(Aluminum1350H19, 45, inch(0.1515)),
    core=Round(AluminumCladSteel, 7, inch(0.101)),
)

WHOOPER = _entries["WHOOPER"] = B549(
    code_words=("Whooper",),
    designation=Kcmil(1033.5),
    outer=Round(Aluminum1350H19, 48, inch(0.1467)),
    core=Round(AluminumCladSteel, 7, inch(0.1141)),
)

CURLEW = _entries["CURLEW"] = B549(
    code_words=("Curlew",),
    designation=Kcmil(1033.5),
    outer=Round(Aluminum1350H19, 54, inch(0.1383)),
    core=Round(AluminumCladSteel, 7, inch(0.1383)),
)

AVOCET = _entries["AVOCET"] = B549(
    code_words=("Avocet",),
    designation=Kcmil(1113),
    outer=Round(Aluminum1350H19, 42, inch(0.1628)),
    core=Round(AluminumCladSteel, 7, inch(0.0904)),
)

CANVASBACK = _entries["CANVASBACK"] = B549(
    code_words=("Canvasback",),
    designation=Kcmil(954),
    outer=Round(Aluminum1350H19, 30, inch(0.1783)),
    core=Round(AluminumCladSteel, 19, inch(0.107)),
)

MERGANSER = _entries["MERGANSER"] = B549(
    code_words=("Merganser",),
    designation=Kcmil(954),
    outer=Round(Aluminum1350H19, 30, inch(0.1783)),
    core=Round(AluminumCladSteel, 7, inch(0.1783)),
)

BLUEJAY = _entries["BLUEJAY"] = B549(
    code_words=("Bluejay",),
    designation=Kcmil(1113),
    outer=Round(Aluminum1350H19, 45, inch(0.1573)),
    core=Round(AluminumCladSteel, 7, inch(0.1049)),
)

BULLFINCH = _entries["BULLFINCH"] = B549(
    code_words=("Bullfinch",),
    designation=Kcmil(1113),
    outer=Round(Aluminum1350H19, 48, inch(0.1523)),
    core=Round(AluminumCladSteel, 7, inch(0.1185)),
)

OXBIRD = _entries["OXBIRD"] = B549(
    code_words=("Oxbird",),
    designation=Kcmil(1192.5),
    outer=Round(Aluminum1350H19, 42, inch(0.1685)),
    core=Round(AluminumCladSteel, 7, inch(0.0936)),
)

FINCH = _entries["FINCH"] = B549(
    code_words=("Finch",),
    designation=Kcmil(1113),
    outer=Round(Aluminum1350H19, 54, inch(0.1436)),
    core=Round(AluminumCladSteel, 19, inch(0.0862)),
)

BUNTING = _entries["BUNTING"] = B549(
    code_words=("Bunting",),
    designation=Kcmil(1192.5),
    outer=Round(Aluminum1350H19, 45, inch(0.1628)),
    core=Round(AluminumCladSteel, 7, inch(0.1085)),
)

CORMORANT = _entries["CORMORANT"] = B549(
    code_words=("Cormorant",),
    designation=Kcmil(1192.5),
    outer=Round(Aluminum1350H19, 48, inch(0.1576)),
    core=Round(AluminumCladSteel, 7, inch(0.1226)),
)

SKYLARK = _entries["SKYLARK"] = B549(
    code_words=("Skylark",),
    designation=Kcmil(1272),
    outer=Round(Aluminum1350H19, 36, inch(0.188)),
    core=Round(AluminumCladSteel, 1, inch(0.188)),
)

SCISSORTAIL = _entries["SCISSORTAIL"] = B549(
    code_words=("Scissortail",),
    designation=Kcmil(1272),
    outer=Round(Aluminum1350H19, 42, inch(0.174)),
    core=Round(AluminumCladSteel, 7, inch(0.0967)),
)

GRACKLE = _entries["GRACKLE"] = B549(
    code_words=("Grackle",),
    designation=Kcmil(1192.5),
    outer=Round(Aluminum1350H19, 54, inch(0.1486)),
    core=Round(AluminumCladSteel, 19, inch(0.0892)),
)

BITTERN = _entries["BITTERN"] = B549(
    code_words=("Bittern",),
    designation=Kcmil(1272),
    outer=Round(Aluminum1350H19, 45, inch(0.1681)),
    core=Round(AluminumCladSteel, 7, inch(0.1121)),
)

DIVER = _entries["DIVER"] = B549(
    code_words=("Diver",),
    designation=Kcmil(1272),
    outer=Round(Aluminum1350H19, 48, inch(0.1628)),
    core=Round(AluminumCladSteel, 7, inch(0.1266)),
)

RINGDOVE = _entries["RINGDOVE"] = B549(
    code_words=("Ringdove",),
    designation=Kcmil(1351.5),
    outer=Round(Aluminum1350H19, 42, inch(0.1794)),
    core=Round(AluminumCladSteel, 7, inch(0.0997)),
)

PHEASANT = _entries["PHEASANT"] = B549(
    code_words=("Pheasant",),
    designation=Kcmil(1272),
    outer=Round(Aluminum1350H19, 54, inch(0.1535)),
    core=Round(AluminumCladSteel, 19, inch(0.0921)),
)

DIPPER = _entries["DIPPER"] = B549(
    code_words=("Dipper",),
    designation=Kcmil(1351.5),
    outer=Round(Aluminum1350H19, 45, inch(0.1733)),
    core=Round(AluminumCladSteel, 7, inch(0.1155)),
)

KCMIL_1351_5_48_7 = _entries["KCMIL_1351_5_48_7"] = B549(
    code_words=(),
    designation=Kcmil(1351.5),
    outer=Round(Aluminum1350H19, 48, inch(0.1678)),
    core=Round(AluminumCladSteel, 7, inch(0.1305)),
)

POPINJAY = _entries["POPINJAY"] = B549(
    code_words=("Popinjay",),
    designation=Kcmil(1431),
    outer=Round(Aluminum1350H19, 42, inch(0.1846)),
    core=Round(AluminumCladSteel, 7, inch(0.1026)),
)

MARTIN = _entries["MARTIN"] = B549(
    code_words=("Martin",),
    designation=Kcmil(1351.5),
    outer=Round(Aluminum1350H19, 54, inch(0.1582)),
    core=Round(AluminumCladSteel, 19, inch(0.0949)),
)

BOBOLINK = _entries["BOBOLINK"] = B549(
    code_words=("Bobolink",),
    designation=Kcmil(1431),
    outer=Round(Aluminum1350H19, 45, inch(0.1783)),
    core=Round(AluminumCladSteel, 7, inch(0.1189)),
)

WAGTAIL = _entries["WAGTAIL"] = B549(
    code_words=("Wagtail",),
    designation=Kcmil(1431),
    outer=Round(Aluminum1350H19, 48, inch(0.1727)),
    core=Round(AluminumCladSteel, 7, inch(0.1343)),
)

PLOVER = _entries["PLOVER"] = B549(
    code_words=("Plover",),
    designation=Kcmil(1431),
    outer=Round(Aluminum1350H19, 54, inch(0.1628)),
    core=Round(AluminumCladSteel, 19, inch(0.0977)),
)

NUTHATCH = _entries["NUTHATCH"] = B549(
    code_words=("Nuthatch",),
    designation=Kcmil(1510.5),
    outer=Round(Aluminum1350H19, 45, inch(0.1832)),
    core=Round(AluminumCladSteel, 7, inch(0.1221)),
)

RATITE = _entries["RATITE"] = B549(
    code_words=("Ratite",),
    designation=Kcmil(1590),
    outer=Round(Aluminum1350H19, 42, inch(0.1946)),
    core=Round(AluminumCladSteel, 7, inch(0.1081)),
)

LAPWING = _entries["LAPWING"] = B549(
    code_words=("Lapwing",),
    designation=Kcmil(1590),
    outer=Round(Aluminum1350H19, 45, inch(0.188)),
    core=Round(AluminumCladSteel, 7, inch(0.1253)),
)

PARROT = _entries["PARROT"] = B549(
    code_words=("Parrot",),
    designation=Kcmil(1510.5),
    outer=Round(Aluminum1350H19, 54, inch(0.1672)),
    core=Round(AluminumCladSteel, 19, inch(0.1003)),
)

HORNBILL = _entries["HORNBILL"] = B549(
    code_words=("Hornbill",),
    designation=Kcmil(1590),
    outer=Round(Aluminum1350H19, 48, inch(0.182)),
    core=Round(AluminumCladSteel, 7, inch(0.1416)),
)

FALCON = _entries["FALCON"] = B549(
    code_words=("Falcon",),
    designation=Kcmil(1590),
    outer=Round(Aluminum1350H19, 54, inch(0.1716)),
    core=Round(AluminumCladSteel, 19, inch(0.103)),
)

WOODPECKER = _entries["WOODPECKER"] = B549(
    code_words=("Woodpecker",),
    designation=Kcmil(1843),
    outer=Round(Aluminum1350H19, 72, inch(0.16)),
    core=Round(AluminumCladSteel, 7, inch(0.1067)),
)

CHUKAR = _entries["CHUKAR"] = B549(
    code_words=("Chukar",),
    designation=Kcmil(1780),
    outer=Round(Aluminum1350H19, 84, inch(0.1456)),
    core=Round(AluminumCladSteel, 19, inch(0.0874)),
)

SEAHAWK = _entries["SEAHAWK"] = B549(
    code_words=("Seahawk",),
    designation=Kcmil(1869),
    outer=Round(Aluminum1350H19, 68, inch(0.1658)),
    core=Round(AluminumCladSteel, 7, inch(0.0921)),
)

MOCKINGBIRD = _entries["MOCKINGBIRD"] = B549(
    code_words=("Mockingbird",),
    designation=Kcmil(2034.5),
    outer=Round(Aluminum1350H19, 72, inch(0.1681)),
    core=Round(AluminumCladSteel, 7, inch(0.1121)),
)

ROADRUNNER = _entries["ROADRUNNER"] = B549(
    code_words=("Roadrunner",),
    designation=Kcmil(2057.5),
    outer=Round(Aluminum1350H19, 76, inch(0.1645)),
    core=Round(AluminumCladSteel, 19, inch(0.0768)),
)

KIWI = _entries["KIWI"] = B549(
    code_words=("Kiwi",),
    designation=Kcmil(2167),
    outer=Round(Aluminum1350H19, 72, inch(0.1735)),
    core=Round(AluminumCladSteel, 7, inch(0.1157)),
)

BLUEBIRD = _entries["BLUEBIRD"] = B549(
    code_words=("Bluebird",),
    designation=Kcmil(2156),
    outer=Round(Aluminum1350H19, 84, inch(0.1602)),
    core=Round(AluminumCladSteel, 19, inch(0.0961)),
)

THRASHER = _entries["THRASHER"] = B549(
    code_words=("Thrasher",),
    designation=Kcmil(2312),
    outer=Round(Aluminum1350H19, 76, inch(0.1744)),
    core=Round(AluminumCladSteel, 19, inch(0.0814)),
)

JOREE = _entries["JOREE"] = B549(
    code_words=("Joree",),
    designation=Kcmil(2515),
    outer=Round(Aluminum1350H19, 76, inch(0.1819)),
    core=Round(AluminumCladSteel, 19, inch(0.0849)),
)


group = Group("conductors.astm.b549", B549, __file__, _entries)
