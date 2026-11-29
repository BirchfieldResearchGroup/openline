"""CAN/CSA C61089, A1: A1 aluminum alone, designated by code number."""

from openline.catalog._group import Group
from openline.conductors.csa import C61089_A1
from openline.conductors.designations import Code
from openline.conductors.strands import Round
from openline.materials import HardDrawnAluminum
from openline.units import mm

_entries: dict[str, C61089_A1] = {}

PEACHBELL = _entries["PEACHBELL"] = C61089_A1(
    code_words=("Peachbell",), designation=Code(13), wires=Round(HardDrawnAluminum, 7, mm(1.56))
)

ROSE = _entries["ROSE"] = C61089_A1(
    code_words=("Rose",), designation=Code(21), wires=Round(HardDrawnAluminum, 7, mm(1.96))
)

IRIS = _entries["IRIS"] = C61089_A1(
    code_words=("Iris",), designation=Code(34), wires=Round(HardDrawnAluminum, 7, mm(2.47))
)

PANSY = _entries["PANSY"] = C61089_A1(
    code_words=("Pansy",), designation=Code(42), wires=Round(HardDrawnAluminum, 7, mm(2.78))
)

POPPY = _entries["POPPY"] = C61089_A1(
    code_words=("Poppy",), designation=Code(54), wires=Round(HardDrawnAluminum, 7, mm(3.12))
)

ASTER = _entries["ASTER"] = C61089_A1(
    code_words=("Aster",), designation=Code(67), wires=Round(HardDrawnAluminum, 7, mm(3.5))
)

PHLOX = _entries["PHLOX"] = C61089_A1(
    code_words=("Phlox",), designation=Code(85), wires=Round(HardDrawnAluminum, 7, mm(3.93))
)

OXLIP = _entries["OXLIP"] = C61089_A1(
    code_words=("Oxlip",), designation=Code(107), wires=Round(HardDrawnAluminum, 7, mm(4.42))
)

LAUREL = _entries["LAUREL"] = C61089_A1(
    code_words=("Laurel",), designation=Code(135), wires=Round(HardDrawnAluminum, 19, mm(3.01))
)

DAISY = _entries["DAISY"] = C61089_A1(
    code_words=("Daisy",), designation=Code(135), wires=Round(HardDrawnAluminum, 7, mm(4.96))
)

PEONY = _entries["PEONY"] = C61089_A1(
    code_words=("Peony",), designation=Code(152), wires=Round(HardDrawnAluminum, 19, mm(3.19))
)

TULIP = _entries["TULIP"] = C61089_A1(
    code_words=("Tulip",), designation=Code(170), wires=Round(HardDrawnAluminum, 19, mm(3.38))
)

DAFFODIL = _entries["DAFFODIL"] = C61089_A1(
    code_words=("Daffodil",), designation=Code(177), wires=Round(HardDrawnAluminum, 19, mm(3.45))
)

CANNA = _entries["CANNA"] = C61089_A1(
    code_words=("Canna",), designation=Code(201), wires=Round(HardDrawnAluminum, 19, mm(3.67))
)

SYRINGA = _entries["SYRINGA"] = C61089_A1(
    code_words=("Syringa",), designation=Code(242), wires=Round(HardDrawnAluminum, 37, mm(2.88))
)

COSMOS = _entries["COSMOS"] = C61089_A1(
    code_words=("Cosmos",), designation=Code(242), wires=Round(HardDrawnAluminum, 19, mm(4.02))
)

HYACINTH = _entries["HYACINTH"] = C61089_A1(
    code_words=("Hyacinth",), designation=Code(253), wires=Round(HardDrawnAluminum, 37, mm(2.95))
)

ZINNIA = _entries["ZINNIA"] = C61089_A1(
    code_words=("Zinnia",), designation=Code(500), wires=Round(HardDrawnAluminum, 19, mm(4.12))
)

DAHLIA = _entries["DAHLIA"] = C61089_A1(
    code_words=("Dahlia",), designation=Code(282), wires=Round(HardDrawnAluminum, 19, mm(4.35))
)

MISTLETOE = _entries["MISTLETOE"] = C61089_A1(
    code_words=("Mistletoe",), designation=Code(282), wires=Round(HardDrawnAluminum, 37, mm(3.12))
)

MEADOWSWEET = _entries["MEADOWSWEET"] = C61089_A1(
    code_words=("Meadowsweet",), designation=Code(304), wires=Round(HardDrawnAluminum, 37, mm(3.23))
)

ORCHID = _entries["ORCHID"] = C61089_A1(
    code_words=("Orchid",), designation=Code(322), wires=Round(HardDrawnAluminum, 37, mm(3.33))
)

VIOLET = _entries["VIOLET"] = C61089_A1(
    code_words=("Violet",), designation=Code(363), wires=Round(HardDrawnAluminum, 37, mm(3.53))
)

NASTURTIUM = _entries["NASTURTIUM"] = C61089_A1(
    code_words=("Nasturtium",), designation=Code(363), wires=Round(HardDrawnAluminum, 61, mm(2.75))
)

PETUNIA = _entries["PETUNIA"] = C61089_A1(
    code_words=("Petunia",), designation=Code(380), wires=Round(HardDrawnAluminum, 37, mm(3.62))
)

ARBUTUS = _entries["ARBUTUS"] = C61089_A1(
    code_words=("Arbutus",), designation=Code(403), wires=Round(HardDrawnAluminum, 37, mm(3.72))
)

LILAC = _entries["LILAC"] = C61089_A1(
    code_words=("Lilac",), designation=Code(403), wires=Round(HardDrawnAluminum, 61, mm(2.9))
)

FUCHSIA = _entries["FUCHSIA"] = C61089_A1(
    code_words=("Fuchsia",), designation=Code(405), wires=Round(HardDrawnAluminum, 37, mm(3.73))
)

HELIOTROPE = _entries["HELIOTROPE"] = C61089_A1(
    code_words=("Heliotrope",), designation=Code(405), wires=Round(HardDrawnAluminum, 61, mm(2.91))
)

ANEMONE = _entries["ANEMONE"] = C61089_A1(
    code_words=("Anemone",), designation=Code(443), wires=Round(HardDrawnAluminum, 37, mm(3.9))
)

CROCUS = _entries["CROCUS"] = C61089_A1(
    code_words=("Crocus",), designation=Code(443), wires=Round(HardDrawnAluminum, 61, mm(3.04))
)

MAGNOLIA = _entries["MAGNOLIA"] = C61089_A1(
    code_words=("Magnolia",), designation=Code(483), wires=Round(HardDrawnAluminum, 37, mm(4.08))
)

GOLDENROD = _entries["GOLDENROD"] = C61089_A1(
    code_words=("Goldenrod",), designation=Code(483), wires=Round(HardDrawnAluminum, 61, mm(3.18))
)

CAMELLIA = _entries["CAMELLIA"] = C61089_A1(
    code_words=("Camellia",), designation=Code(507), wires=Round(HardDrawnAluminum, 61, mm(3.25))
)

BLUEBELL = _entries["BLUEBELL"] = C61089_A1(
    code_words=("Bluebell",), designation=Code(524), wires=Round(HardDrawnAluminum, 37, mm(4.25))
)

LARKSPUR = _entries["LARKSPUR"] = C61089_A1(
    code_words=("Larkspur",), designation=Code(524), wires=Round(HardDrawnAluminum, 61, mm(3.31))
)

MARIGOLD = _entries["MARIGOLD"] = C61089_A1(
    code_words=("Marigold",), designation=Code(564), wires=Round(HardDrawnAluminum, 61, mm(3.43))
)

HAWTHORN = _entries["HAWTHORN"] = C61089_A1(
    code_words=("Hawthorn",), designation=Code(604), wires=Round(HardDrawnAluminum, 61, mm(3.55))
)

NARCISSUS = _entries["NARCISSUS"] = C61089_A1(
    code_words=("Narcissus",), designation=Code(645), wires=Round(HardDrawnAluminum, 61, mm(3.67))
)

COLUMBINE = _entries["COLUMBINE"] = C61089_A1(
    code_words=("Columbine",), designation=Code(685), wires=Round(HardDrawnAluminum, 61, mm(3.78))
)

CARNATION = _entries["CARNATION"] = C61089_A1(
    code_words=("Carnation",), designation=Code(725), wires=Round(HardDrawnAluminum, 61, mm(3.89))
)

GLADIOLUS = _entries["GLADIOLUS"] = C61089_A1(
    code_words=("Gladiolus",), designation=Code(765), wires=Round(HardDrawnAluminum, 61, mm(4))
)

COREOPSIS = _entries["COREOPSIS"] = C61089_A1(
    code_words=("Coreopsis",), designation=Code(806), wires=Round(HardDrawnAluminum, 61, mm(4.1))
)

JESSAMINE = _entries["JESSAMINE"] = C61089_A1(
    code_words=("Jessamine",), designation=Code(887), wires=Round(HardDrawnAluminum, 61, mm(4.3))
)

COWSLIP = _entries["COWSLIP"] = C61089_A1(
    code_words=("Cowslip",), designation=Code(1013), wires=Round(HardDrawnAluminum, 91, mm(3.77))
)

SAGEBRUSH = _entries["SAGEBRUSH"] = C61089_A1(
    code_words=("Sagebrush",), designation=Code(1140), wires=Round(HardDrawnAluminum, 91, mm(3.99))
)

PIGWEED = _entries["PIGWEED"] = C61089_A1(
    code_words=("Pigweed",), designation=Code(1165), wires=Round(HardDrawnAluminum, 61, mm(4.93))
)

LUPINE = _entries["LUPINE"] = C61089_A1(
    code_words=("Lupine",), designation=Code(1267), wires=Round(HardDrawnAluminum, 91, mm(4.21))
)

BITTERROOT = _entries["BITTERROOT"] = C61089_A1(
    code_words=("Bitterroot",), designation=Code(1393), wires=Round(HardDrawnAluminum, 91, mm(4.42))
)

TRILLIUM = _entries["TRILLIUM"] = C61089_A1(
    code_words=("Trillium",), designation=Code(1520), wires=Round(HardDrawnAluminum, 127, mm(3.9))
)

BLUEBONNET = _entries["BLUEBONNET"] = C61089_A1(
    code_words=("Bluebonnet",),
    designation=Code(1773),
    wires=Round(HardDrawnAluminum, 127, mm(4.22)),
)


group = Group("conductors.csa.c61089_a1", C61089_A1, __file__, _entries)
