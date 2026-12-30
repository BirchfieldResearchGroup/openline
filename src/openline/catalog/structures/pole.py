"""One pole, upright on the centerline, its crossarms holding the wires."""

from typing import Any

from openline.catalog._group import Group
from openline.materials import Concrete, Wood
from openline.structures import LowestPhase, Pole, PoleTop
from openline.structures.geometry import Face, Point, TransversePoint
from openline.structures.members import Bar, Beam, Davit, PoleProfile, Role
from openline.structures.sections import Rectangle
from openline.structures.supports import Hold, Support, Wire
from openline.units import Length, Voltage, ft, ft_in, inch, kv, m

from . import _poles

_entries: dict[str, Pole[Any, Any]] = {}

# The pole a davit pole is drawn on where its drawing leaves the pole to the line. USBR
# Transmission Line Design Manual, table B-3, pp. 357–358.
_REFERENCE_POLE = PoleProfile(
    name="60 ft class 1, Douglas fir or southern yellow pine",
    top_circumference=inch(27),
    lower_circumference=inch(48),
    depth=ft(54),
)

# A shield clamp whose bolt crosses the pole 5 in below its top.
_TOP_SHIELD = Support(Wire.SHIELD, TransversePoint(ft(0), -inch(5)), Hold.CLAMP)


def _single_circuit(name: str, drop: Length, apart: Length) -> Pole[Wood, PoleTop]:
    """The paired TS framing in RUS 1728F-810, p. 64, sheets TS-2 and TS-2X."""
    upper, lower = -drop, -drop - apart
    return Pole(
        inventory=_poles.build,
        name=name,
        datum=PoleTop(()),
        voltages=(kv(34.5), kv(46), kv(69)),
        line_angles=(),
        supports=(
            _TOP_SHIELD,
            Support(Wire.PHASE, Point(ft_in(3, 6), ft(0), upper), Hold.SUSPENSION),
            Support(Wire.PHASE, Point(-ft_in(4, 6), ft(0), lower), Hold.SUSPENSION),
            Support(Wire.PHASE, Point(ft_in(4, 6), ft(0), lower), Hold.SUSPENSION),
        ),
        material=Wood,
        crossarms=tuple(
            Beam(
                Point(-half, ft(0), level),
                Point(half, ft(0), level),
                material=Wood,
                section=Rectangle(inch(4.625), inch(5.625)),
                count=2,
            )
            for half, level in ((ft(4), upper), (ft(5), lower))
        ),
        braces=tuple(
            Bar(
                Point(x, ft(0), level),
                Point(ft(0), ft(0), level - fall),
                role=Role.DIAGONAL_BRACE,
            )
            for x, level, fall in (
                (-ft_in(3, 6), upper, ft_in(2, 4)),
                (-ft_in(2, 6), lower, ft_in(1, 6)),
                (ft_in(2, 6), lower, ft_in(1, 6)),
            )
        ),
    )


MINMI = _entries["MINMI"] = _single_circuit("Minmi", ft_in(3, 6), ft(6))
JAKAPIL = _entries["JAKAPIL"] = _single_circuit("Jakapil", ft_in(4, 6), ft(7))


def _double_circuit(name: str, apart: Length, arms: int) -> Pole[Wood, PoleTop]:
    """Six suspension supports on three arms, ``apart`` one below the next, ``arms`` beams
    each; a circuit each side."""
    face = Face.TRANSVERSE if arms == 1 else None
    levels = (-inch(9), -inch(9) - apart, -inch(9) - 2 * apart)
    reaches, lengths = (ft_in(3, 6), ft_in(4, 6), ft_in(3, 6)), (ft(8), ft(10), ft(8))
    return Pole(
        inventory=_poles.build,
        name=name,
        datum=PoleTop(()),
        voltages=(kv(34.5), kv(46), kv(69)),
        line_angles=(),
        supports=tuple(
            Support(
                Wire.PHASE,
                TransversePoint(side * reach, level) if face else Point(side * reach, ft(0), level),
                Hold.SUSPENSION,
                circuit=circuit,
            )
            for level, reach in zip(levels, reaches, strict=True)
            for side, circuit in ((-1, 1), (1, 2))
        ),
        material=Wood,
        crossarms=tuple(
            Beam(
                Point(-length / 2, ft(0), level),
                Point(length / 2, ft(0), level),
                material=Wood,
                section=Rectangle(inch(4.625), inch(5.625)),
                count=arms,
                face=face,
            )
            for level, length in zip(levels, lengths, strict=True)
        ),
        braces=tuple(
            Bar(
                Point(side * ft_in(2, 6), ft(0), level),
                Point(ft(0), ft(0), level - ft_in(1, 6)),
                role=Role.DIAGONAL_BRACE,
                face=face,
            )
            for level in levels
            for side in (-1, 1)
        ),
    )


GARGOYLEOSAURUS = _entries["GARGOYLEOSAURUS"] = _double_circuit("Gargoyleosaurus", ft(6), 1)
PINACOSAURUS = _entries["PINACOSAURUS"] = _double_circuit("Pinacosaurus", ft(6), 2)
EUOPLOCEPHALUS = _entries["EUOPLOCEPHALUS"] = _double_circuit("Euoplocephalus", ft(7), 1)
ANKYLOSAURUS = _entries["ANKYLOSAURUS"] = _double_circuit("Ankylosaurus", ft(7), 2)


# RUS 1728F-811, p. 64, TU-1, minimum dimensions at 69 kV.
AGILISAURUS = _entries["AGILISAURUS"] = Pole(
    inventory=_poles.build,
    name="Agilisaurus",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69),),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(4), height=-ft_in(4, 6), minimum_rise=inch(14)),
        Davit(reach=-ft(5), height=-ft(8), minimum_rise=inch(19)),
        Davit(reach=ft(5), height=-ft_in(11, 6), minimum_rise=inch(19)),
    ),
)

# RUS 1728F-811, p. 64, TU-1, minimum dimensions at 115 kV.
DRYOSAURUS = _entries["DRYOSAURUS"] = Pole(
    inventory=_poles.build,
    name="Dryosaurus",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69), kv(115)),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(6), height=-ft_in(6, 6), minimum_rise=inch(23)),
        Davit(reach=-ft(7), height=-ft(11), minimum_rise=inch(28)),
        Davit(reach=ft(7), height=-ft_in(15, 6), minimum_rise=inch(28)),
    ),
)

# RUS 1728F-811, p. 64, TU-1, minimum dimensions at 138 kV.
ORODROMEUS = _entries["ORODROMEUS"] = Pole(
    inventory=_poles.build,
    name="Orodromeus",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69), kv(115), kv(138)),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(7), height=-ft_in(7, 6), minimum_rise=inch(28)),
        Davit(reach=-ft(8), height=-ft_in(12, 6), minimum_rise=inch(33)),
        Davit(reach=ft(8), height=-ft_in(17, 6), minimum_rise=inch(33)),
    ),
)

# RUS 1728F-811, p. 64, TU-1, minimum dimensions at 161 kV.
ZEPHYROSAURUS = _entries["ZEPHYROSAURUS"] = Pole(
    inventory=_poles.build,
    name="Zephyrosaurus",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69), kv(115), kv(138), kv(161)),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(8), height=-ft(9), minimum_rise=inch(33)),
        Davit(reach=-ft(9), height=-ft(15), minimum_rise=inch(38)),
        Davit(reach=ft(9), height=-ft(21), minimum_rise=inch(38)),
    ),
)

# RUS 1728F-811, p. 64, TU-1A, minimum dimensions at 69 kV.
HYPSILOPHODON = _entries["HYPSILOPHODON"] = Pole(
    inventory=_poles.build,
    name="Hypsilophodon",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69),),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(4), height=-ft_in(4, 6), minimum_rise=inch(14)),
        Davit(reach=-ft(5), height=-ft_in(11, 6), minimum_rise=inch(19)),
        Davit(reach=ft(5), height=-ft_in(11, 6), minimum_rise=inch(19)),
    ),
)

# RUS 1728F-811, p. 64, TU-1A, minimum dimensions at 115 kV.
PARKSOSAURUS = _entries["PARKSOSAURUS"] = Pole(
    inventory=_poles.build,
    name="Parksosaurus",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69), kv(115)),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(6), height=-ft_in(6, 6), minimum_rise=inch(23)),
        Davit(reach=-ft(7), height=-ft_in(15, 6), minimum_rise=inch(28)),
        Davit(reach=ft(7), height=-ft_in(15, 6), minimum_rise=inch(28)),
    ),
)

# RUS 1728F-811, p. 64, TU-1A, minimum dimensions at 138 kV.
THESCELOSAURUS = _entries["THESCELOSAURUS"] = Pole(
    inventory=_poles.build,
    name="Thescelosaurus",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69), kv(115), kv(138)),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(7), height=-ft_in(7, 6), minimum_rise=inch(28)),
        Davit(reach=-ft(8), height=-ft_in(17, 6), minimum_rise=inch(33)),
        Davit(reach=ft(8), height=-ft_in(17, 6), minimum_rise=inch(33)),
    ),
)

# RUS 1728F-811, p. 64, TU-1A, minimum dimensions at 161 kV.
GASPARINISAURA = _entries["GASPARINISAURA"] = Pole(
    inventory=_poles.build,
    name="Gasparinisaura",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69), kv(115), kv(138), kv(161)),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(8), height=-ft(9), minimum_rise=inch(33)),
        Davit(reach=-ft(9), height=-ft(21), minimum_rise=inch(38)),
        Davit(reach=ft(9), height=-ft(21), minimum_rise=inch(38)),
    ),
)

# RUS 1728F-811, p. 64, TU-1AA, minimum dimensions at 69 kV.
LESOTHOSAURUS = _entries["LESOTHOSAURUS"] = Pole(
    inventory=_poles.build,
    name="Lesothosaurus",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69),),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(4), height=-ft_in(4, 6), minimum_rise=inch(14)),
        Davit(reach=ft(5), height=-ft_in(11, 6), minimum_rise=inch(19)),
        Davit(reach=ft(4), height=-ft_in(18, 6), minimum_rise=inch(14)),
    ),
)

# RUS 1728F-811, p. 64, TU-1AA, minimum dimensions at 115 kV.
SCUTELLOSAURUS = _entries["SCUTELLOSAURUS"] = Pole(
    inventory=_poles.build,
    name="Scutellosaurus",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69), kv(115)),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(6), height=-ft_in(6, 6), minimum_rise=inch(23)),
        Davit(reach=ft(7), height=-ft_in(15, 6), minimum_rise=inch(28)),
        Davit(reach=ft(6), height=-ft_in(24, 6), minimum_rise=inch(23)),
    ),
)

# RUS 1728F-811, p. 64, TU-1AA, minimum dimensions at 138 kV.
HETERODONTOSAURUS = _entries["HETERODONTOSAURUS"] = Pole(
    inventory=_poles.build,
    name="Heterodontosaurus",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69), kv(115), kv(138)),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(7), height=-ft_in(7, 6), minimum_rise=inch(28)),
        Davit(reach=ft(8), height=-ft_in(17, 6), minimum_rise=inch(33)),
        Davit(reach=ft(7), height=-ft_in(27, 6), minimum_rise=inch(28)),
    ),
)

# RUS 1728F-811, p. 64, TU-1AA, minimum dimensions at 161 kV.
FRUITADENS = _entries["FRUITADENS"] = Pole(
    inventory=_poles.build,
    name="Fruitadens",
    reference_pole=_REFERENCE_POLE,
    supports=(_TOP_SHIELD,),
    datum=PoleTop(()),
    voltages=(kv(69), kv(115), kv(138), kv(161)),
    line_angles=(),
    material=Wood,
    crossarms=(
        Davit(reach=ft(8), height=-ft(9), minimum_rise=inch(33)),
        Davit(reach=ft(9), height=-ft(21), minimum_rise=inch(38)),
        Davit(reach=ft(8), height=-ft(33), minimum_rise=inch(33)),
    ),
)


# RUS 1728F-811, p. 52, TS-115.
CAMPTOSAURUS = _entries["CAMPTOSAURUS"] = Pole(
    inventory=_poles.build,
    name="Camptosaurus",
    datum=PoleTop(()),
    voltages=(kv(115),),
    line_angles=(),
    supports=(
        _TOP_SHIELD,
        Support(Wire.PHASE, TransversePoint(ft(6), -ft(6)), Hold.SUSPENSION),
        Support(Wire.PHASE, TransversePoint(-ft(7), -ft(17)), Hold.SUSPENSION),
        Support(Wire.PHASE, TransversePoint(ft(7), -ft(17)), Hold.SUSPENSION),
    ),
    material=Wood,
    crossarms=(
        Beam(
            Point(-ft(4), ft(0), -ft(6)),
            Point(ft_in(6, 6), ft(0), -ft(6)),
            material=Wood,
            section=Rectangle(inch(5.625), inch(7.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(-ft_in(7, 6), ft(0), -ft(17)),
            Point(ft_in(7, 6), ft(0), -ft(17)),
            material=Wood,
            section=Rectangle(inch(5.625), inch(7.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
    ),
    braces=(
        Bar(
            Point(-ft_in(3, 6), ft(0), -ft(6)),
            Point(ft(0), ft(0), -ft_in(8, 7)),
            role=Role.DIAGONAL_BRACE,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(ft(0), ft(0), -ft_in(1, 9)),
            Point(ft(6), ft(0), -ft(6)),
            material=Wood,
            section=Rectangle(inch(3.375), inch(4.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(-ft(7), ft(0), -ft(17)),
            Point(ft(0), ft(0), -ft(12)),
            material=Wood,
            section=Rectangle(inch(3.375), inch(4.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(ft(0), ft(0), -ft(12)),
            Point(ft(7), ft(0), -ft(17)),
            material=Wood,
            section=Rectangle(inch(3.375), inch(4.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
    ),
)


# RUS 1728F-811, p. 53, TS-115A.
IGUANODON = _entries["IGUANODON"] = Pole(
    inventory=_poles.build,
    name="Iguanodon",
    datum=PoleTop(()),
    voltages=(kv(115),),
    line_angles=(),
    supports=(
        _TOP_SHIELD,
        Support(Wire.PHASE, Point(ft(6), ft(0), -ft(6)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(-ft(7), ft(0), -ft(17)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft(7), ft(0), -ft(17)), Hold.SUSPENSION),
    ),
    material=Wood,
    crossarms=(
        Beam(
            Point(-ft(4), ft(0), -ft(6)),
            Point(ft_in(6, 6), ft(0), -ft(6)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(9.375)),
            count=2,
        ),
        Beam(
            Point(-ft_in(7, 6), ft(0), -ft(17)),
            Point(ft_in(7, 6), ft(0), -ft(17)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(9.375)),
            count=2,
        ),
    ),
    braces=CAMPTOSAURUS.braces,
)


# RUS 1728F-811, p. 55, TS-138.
TENONTOSAURUS = _entries["TENONTOSAURUS"] = Pole(
    inventory=_poles.build,
    name="Tenontosaurus",
    datum=PoleTop(()),
    voltages=(kv(115), kv(138)),
    line_angles=(),
    supports=(
        _TOP_SHIELD,
        Support(Wire.PHASE, TransversePoint(ft_in(6, 6), -ft(6)), Hold.SUSPENSION),
        Support(Wire.PHASE, TransversePoint(-ft_in(7, 6), -ft(17)), Hold.SUSPENSION),
        Support(Wire.PHASE, TransversePoint(ft_in(7, 6), -ft(17)), Hold.SUSPENSION),
    ),
    material=Wood,
    crossarms=(
        Beam(
            Point(-ft(4), ft(0), -ft(6)),
            Point(ft(7), ft(0), -ft(6)),
            material=Wood,
            section=Rectangle(inch(5.625), inch(7.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(-ft(8), ft(0), -ft(17)),
            Point(ft(8), ft(0), -ft(17)),
            material=Wood,
            section=Rectangle(inch(5.625), inch(7.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
    ),
    braces=(
        Bar(
            Point(-ft_in(3, 6), ft(0), -ft(6)),
            Point(ft(0), ft(0), -ft_in(8, 7)),
            role=Role.DIAGONAL_BRACE,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(ft(0), ft(0), -ft_in(1, 3)),
            Point(ft_in(6, 6), ft(0), -ft(6)),
            material=Wood,
            section=Rectangle(inch(3.375), inch(4.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(-ft_in(7, 6), ft(0), -ft(17)),
            Point(ft(0), ft(0), -ft_in(11, 6)),
            material=Wood,
            section=Rectangle(inch(3.375), inch(4.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(ft(0), ft(0), -ft_in(11, 6)),
            Point(ft_in(7, 6), ft(0), -ft(17)),
            material=Wood,
            section=Rectangle(inch(3.375), inch(4.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
    ),
)


# RUS 1728F-811, p. 56, TS-138A.
MANTELLISAURUS = _entries["MANTELLISAURUS"] = Pole(
    inventory=_poles.build,
    name="Mantellisaurus",
    datum=PoleTop(()),
    voltages=(kv(115), kv(138)),
    line_angles=(),
    supports=(
        _TOP_SHIELD,
        Support(Wire.PHASE, Point(ft_in(6, 6), ft(0), -ft(6)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(-ft_in(7, 6), ft(0), -ft(17)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(7, 6), ft(0), -ft(17)), Hold.SUSPENSION),
    ),
    material=Wood,
    crossarms=(
        Beam(
            Point(-ft(4), ft(0), -ft(6)),
            Point(ft(7), ft(0), -ft(6)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(9.375)),
            count=2,
        ),
        Beam(
            Point(-ft(8), ft(0), -ft(17)),
            Point(ft(8), ft(0), -ft(17)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(9.375)),
            count=2,
        ),
    ),
    braces=TENONTOSAURUS.braces,
)


# RUS 1728F-811, p. 58, TSZ-115.
DYSALOTOSAURUS = _entries["DYSALOTOSAURUS"] = Pole(
    inventory=_poles.build,
    name="Dysalotosaurus",
    datum=PoleTop(()),
    voltages=(kv(115),),
    line_angles=(),
    supports=(
        _TOP_SHIELD,
        Support(Wire.PHASE, TransversePoint(-ft(6), -ft_in(6, 9)), Hold.SUSPENSION),
        Support(Wire.PHASE, TransversePoint(ft(8), -ft_in(12, 1)), Hold.SUSPENSION),
        Support(Wire.PHASE, TransversePoint(-ft(8), -ft_in(18, 1)), Hold.SUSPENSION),
    ),
    material=Wood,
    crossarms=(
        Beam(
            Point(-ft_in(6, 8), ft(0), -ft_in(6, 6)),
            Point(inch(7), ft(0), -ft_in(3, 2)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(-ft_in(4, 1), ft(0), -ft_in(5, 5)),
            Point(ft_in(8, 10), ft(0), -ft_in(11, 9)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(-ft_in(8, 9), ft(0), -ft_in(17, 11)),
            Point(ft_in(5, 11), ft(0), -ft_in(10, 7)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
    ),
    braces=(
        Beam(
            Point(-ft_in(5, 9), ft(0), -ft_in(16, 8)),
            Point(ft(0), ft(0), -ft_in(19, 9)),
            material=Wood,
            section=Rectangle(inch(2.75), inch(3.5)),
            count=1,
            face=Face.TRANSVERSE,
        ),
    ),
)


# RUS 1728F-811, p. 59, TSZ-115A.
LEAELLYNASAURA = _entries["LEAELLYNASAURA"] = Pole(
    inventory=_poles.build,
    name="Leaellynasaura",
    datum=PoleTop(()),
    voltages=(kv(115),),
    line_angles=(),
    supports=(
        _TOP_SHIELD,
        Support(Wire.PHASE, Point(-ft(6), ft(0), -ft_in(6, 9)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft(8), ft(0), -ft_in(12, 1)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(-ft(8), ft(0), -ft_in(18, 1)), Hold.SUSPENSION),
    ),
    material=Wood,
    crossarms=(
        Beam(
            Point(-ft_in(6, 8), ft(0), -ft_in(6, 6)),
            Point(inch(7), ft(0), -ft_in(3, 2)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=2,
        ),
        Beam(
            Point(-ft_in(4, 1), ft(0), -ft_in(5, 5)),
            Point(ft_in(8, 10), ft(0), -ft_in(11, 9)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=2,
        ),
        Beam(
            Point(-ft_in(8, 9), ft(0), -ft_in(17, 11)),
            Point(ft_in(5, 11), ft(0), -ft_in(10, 7)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=2,
        ),
    ),
    braces=(
        Beam(
            Point(-ft_in(5, 9), ft(0), -ft_in(16, 8)),
            Point(ft(0), ft(0), -ft_in(19, 9)),
            material=Wood,
            section=Rectangle(inch(2.75), inch(3.5)),
            count=2,
        ),
    ),
)


# RUS 1728F-811, p. 61, TSZ-138.
RHABDODON = _entries["RHABDODON"] = Pole(
    inventory=_poles.build,
    name="Rhabdodon",
    datum=PoleTop(()),
    voltages=(kv(115), kv(138)),
    line_angles=(),
    supports=(
        _TOP_SHIELD,
        Support(Wire.PHASE, TransversePoint(-ft_in(7, 4), -ft_in(8, 11)), Hold.SUSPENSION),
        Support(Wire.PHASE, TransversePoint(ft_in(8, 10), -ft_in(14, 7)), Hold.SUSPENSION),
        Support(Wire.PHASE, TransversePoint(-ft_in(8, 10), -ft_in(21, 1)), Hold.SUSPENSION),
    ),
    material=Wood,
    crossarms=(
        Beam(
            Point(-ft_in(7, 9), ft(0), -ft_in(8, 9)),
            Point(inch(8), ft(0), -ft_in(4, 9)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(-ft_in(5, 5), ft(0), -ft_in(7, 3)),
            Point(ft_in(9, 6), ft(0), -ft_in(14, 2)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
        Beam(
            Point(-ft_in(9, 4), ft(0), -ft_in(20, 11)),
            Point(ft_in(6, 10), ft(0), -ft_in(12, 8)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=1,
            face=Face.TRANSVERSE,
        ),
    ),
    braces=(
        Beam(
            Point(-ft_in(6, 7), ft(0), -ft_in(19, 10)),
            Point(ft(0), ft(0), -ft_in(23, 11)),
            material=Wood,
            section=Rectangle(inch(2.75), inch(3.5)),
            count=1,
            face=Face.TRANSVERSE,
        ),
    ),
)


# RUS 1728F-811, p. 62, TSZ-138A.
ZALMOXES = _entries["ZALMOXES"] = Pole(
    inventory=_poles.build,
    name="Zalmoxes",
    datum=PoleTop(()),
    voltages=(kv(115), kv(138)),
    line_angles=(),
    supports=(
        _TOP_SHIELD,
        Support(Wire.PHASE, Point(-ft_in(7, 4), ft(0), -ft_in(8, 11)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(8, 10), ft(0), -ft_in(14, 7)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(-ft_in(8, 10), ft(0), -ft_in(21, 1)), Hold.SUSPENSION),
    ),
    material=Wood,
    crossarms=(
        Beam(
            Point(-ft_in(7, 9), ft(0), -ft_in(8, 9)),
            Point(inch(8), ft(0), -ft_in(4, 9)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=2,
        ),
        Beam(
            Point(-ft_in(5, 5), ft(0), -ft_in(7, 3)),
            Point(ft_in(9, 6), ft(0), -ft_in(14, 2)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=2,
        ),
        Beam(
            Point(-ft_in(9, 4), ft(0), -ft_in(20, 11)),
            Point(ft_in(6, 10), ft(0), -ft_in(12, 8)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(7.375)),
            count=2,
        ),
    ),
    braces=(
        Beam(
            Point(-ft_in(6, 7), ft(0), -ft_in(19, 10)),
            Point(ft(0), ft(0), -ft_in(23, 11)),
            material=Wood,
            section=Rectangle(inch(2.75), inch(3.5)),
            count=2,
        ),
    ),
)


def _line_post(
    name: str, voltages: tuple[Voltage, ...], apart: Length, reach: Length
) -> Pole[Wood, PoleTop]:
    """Three posts on alternate sides, ``apart`` one below the next, each holding its wire
    ``reach`` from the pole's axis."""
    top = -ft_in(9, 6)
    return Pole(
        inventory=_poles.build,
        name=name,
        datum=PoleTop(()),
        voltages=voltages,
        line_angles=(),
        supports=(
            _TOP_SHIELD,
            *(
                Support(Wire.PHASE, TransversePoint(side * reach, top - k * apart), Hold.POST)
                for k, side in enumerate((1, -1, 1))
            ),
        ),
        material=Wood,
        crossarms=(),
    )


EORAPTOR = _entries["EORAPTOR"] = _line_post("Eoraptor", (kv(115),), ft(8), ft(4))
PANPHAGIA = _entries["PANPHAGIA"] = _line_post("Panphagia", (kv(115), kv(138)), ft(9), ft_in(4, 6))


# Copel compact urban poles, Souza (2020), table 1 and figure 20.
SATURNALIA = _entries["SATURNALIA"] = Pole(
    inventory=_poles.build,
    name="Saturnalia",
    datum=LowestPhase(()),
    voltages=(kv(69),),
    line_angles=(),
    supports=(
        Support(Wire.SHIELD, TransversePoint(m(0.7), m(3.6)), Hold.CLAMP),
        Support(Wire.PHASE, TransversePoint(m(1.0), m(2.4)), Hold.POST),
        Support(Wire.PHASE, TransversePoint(m(1.0), m(1.2)), Hold.POST),
        Support(Wire.PHASE, TransversePoint(m(1.0), m(0)), Hold.POST),
        Support(Wire.SHIELD, TransversePoint(m(0.8), -m(1.1)), Hold.CLAMP),
    ),
    material=Concrete,
    crossarms=(),
)

BURIOLESTES = _entries["BURIOLESTES"] = Pole(
    inventory=_poles.build,
    name="Buriolestes",
    datum=LowestPhase(()),
    voltages=(kv(138),),
    line_angles=(),
    supports=(
        Support(Wire.SHIELD, TransversePoint(m(1.1), m(4.7)), Hold.CLAMP),
        Support(Wire.PHASE, TransversePoint(m(1.5), m(3.4)), Hold.POST),
        Support(Wire.PHASE, TransversePoint(m(1.5), m(1.7)), Hold.POST),
        Support(Wire.PHASE, TransversePoint(m(1.5), m(0)), Hold.POST),
        Support(Wire.SHIELD, TransversePoint(m(1.2), -m(1.2)), Hold.CLAMP),
    ),
    material=Concrete,
    crossarms=(),
)


group = Group("structures.pole", Pole, __file__, _entries)
