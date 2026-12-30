"""Upright poles joined by crossarms: two make an H-frame."""

from typing import Any

from openline.catalog._group import Group
from openline.materials import Wood
from openline.structures import Frame, PoleTop
from openline.structures.geometry import Point
from openline.structures.members import Bar, Beam, Role
from openline.structures.sections import Rectangle
from openline.structures.supports import Hold, Support, Wire
from openline.units import Length, Voltage, ft, ft_in, inch, kv

from . import _poles

_entries: dict[str, Frame[Any, Any]] = {}


PROTOCERATOPS = _entries["PROTOCERATOPS"] = Frame(
    inventory=_poles.build,
    name="Protoceratops",
    datum=PoleTop(()),
    voltages=(kv(34.5), kv(46), kv(69)),
    line_angles=(),
    supports=(
        Support(Wire.PHASE, Point(-ft_in(10, 6), ft(0), -ft_in(1, 0)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(0, 0), ft(0), -ft_in(1, 0)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(10, 6), ft(0), -ft_in(1, 0)), Hold.SUSPENSION),
    ),
    material=Wood,
    poles=(
        Point(-ft_in(5, 3), ft(0), ft_in(0, 0)),
        Point(ft_in(5, 3), ft(0), ft_in(0, 0)),
    ),
    crossarms=(
        Beam(
            Point(-ft_in(11, 0), ft(0), -ft_in(1, 0)),
            Point(ft_in(11, 0), ft(0), -ft_in(1, 0)),
            material=Wood,
            section=Rectangle(inch(5.625), inch(7.375)),
            count=1,
        ),
    ),
)

CENTROSAURUS = _entries["CENTROSAURUS"] = Frame(
    inventory=_poles.build,
    name="Centrosaurus",
    datum=PoleTop(()),
    voltages=(kv(115), kv(138), kv(161)),
    line_angles=(),
    supports=(
        Support(Wire.SHIELD, Point(-ft_in(7, 9), ft(0), -ft_in(0, 9)), Hold.CLAMP),
        Support(Wire.SHIELD, Point(ft_in(7, 9), ft(0), -ft_in(0, 9)), Hold.CLAMP),
        Support(Wire.PHASE, Point(-ft_in(15, 6), ft(0), -ft_in(7, 9)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(0, 0), ft(0), -ft_in(7, 9)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(15, 6), ft(0), -ft_in(7, 9)), Hold.SUSPENSION),
    ),
    material=Wood,
    poles=(
        Point(-ft_in(7, 9), ft(0), ft(0)),
        Point(ft_in(7, 9), ft(0), ft(0)),
    ),
    crossarms=(
        Beam(
            Point(-ft(16), ft(0), -ft_in(7, 9)),
            Point(ft(16), ft(0), -ft_in(7, 9)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(9.375)),
            count=2,
        ),
    ),
)

CHASMOSAURUS = _entries["CHASMOSAURUS"] = Frame(
    inventory=_poles.build,
    name="Chasmosaurus",
    datum=PoleTop(()),
    voltages=(kv(115),),
    line_angles=(),
    supports=(
        Support(Wire.SHIELD, Point(-ft_in(6, 3), ft(0), -ft_in(0, 5)), Hold.CLAMP),
        Support(Wire.SHIELD, Point(ft_in(6, 3), ft(0), -ft_in(0, 5)), Hold.CLAMP),
        Support(Wire.PHASE, Point(-ft_in(12, 6), ft(0), -ft_in(6, 6)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(0, 0), ft(0), -ft_in(6, 6)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(12, 6), ft(0), -ft_in(6, 6)), Hold.SUSPENSION),
    ),
    material=Wood,
    poles=(
        Point(-ft_in(6, 3), ft(0), ft_in(0, 0)),
        Point(ft_in(6, 3), ft(0), ft_in(0, 0)),
    ),
    crossarms=(
        Beam(
            Point(-ft_in(13, 0), ft(0), -ft_in(6, 6)),
            Point(ft_in(13, 0), ft(0), -ft_in(6, 6)),
            material=Wood,
            section=Rectangle(inch(5.625), inch(7.375)),
            count=1,
        ),
    ),
)

TOROSAURUS = _entries["TOROSAURUS"] = Frame(
    inventory=_poles.build,
    name="Torosaurus",
    datum=PoleTop(()),
    voltages=(kv(34.5), kv(46), kv(69)),
    line_angles=(),
    supports=(
        Support(Wire.SHIELD, Point(-ft_in(5, 3), ft(0), -ft_in(0, 5)), Hold.CLAMP),
        Support(Wire.SHIELD, Point(ft_in(5, 3), ft(0), -ft_in(0, 5)), Hold.CLAMP),
        Support(Wire.PHASE, Point(-ft_in(10, 6), ft(0), -ft_in(6, 6)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(0, 0), ft(0), -ft_in(6, 6)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(10, 6), ft(0), -ft_in(6, 6)), Hold.SUSPENSION),
    ),
    material=Wood,
    poles=(
        Point(-ft_in(5, 3), ft(0), ft_in(0, 0)),
        Point(ft_in(5, 3), ft(0), ft_in(0, 0)),
    ),
    crossarms=(
        Beam(
            Point(-ft_in(11, 0), ft(0), -ft_in(6, 6)),
            Point(ft_in(11, 0), ft(0), -ft_in(6, 6)),
            material=Wood,
            section=Rectangle(inch(5.625), inch(7.375)),
            count=1,
        ),
    ),
)

TRICERATOPS = _entries["TRICERATOPS"] = Frame(
    inventory=_poles.build,
    name="Triceratops",
    # RUS 1728F-811, note 5: TH-230X is TH-230 "with one additional X-Brace"; X-braces are not
    # entered.
    datum=PoleTop(()),
    voltages=(kv(115), kv(138), kv(161), kv(230)),
    line_angles=(),
    supports=(
        Support(Wire.SHIELD, Point(-ft_in(9, 9), ft(0), -ft_in(0, 9)), Hold.CLAMP),
        Support(Wire.SHIELD, Point(ft_in(9, 9), ft(0), -ft_in(0, 9)), Hold.CLAMP),
        Support(Wire.PHASE, Point(-ft_in(19, 6), ft(0), -ft_in(9, 6)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(0, 0), ft(0), -ft_in(9, 6)), Hold.SUSPENSION),
        Support(Wire.PHASE, Point(ft_in(19, 6), ft(0), -ft_in(9, 6)), Hold.SUSPENSION),
    ),
    material=Wood,
    poles=(
        Point(-ft_in(9, 9), ft(0), ft_in(0, 0)),
        Point(ft_in(9, 9), ft(0), ft_in(0, 0)),
    ),
    crossarms=(
        Beam(
            Point(-ft_in(20, 0), ft(0), -ft_in(9, 6)),
            Point(ft_in(20, 0), ft(0), -ft_in(9, 6)),
            material=Wood,
            section=Rectangle(inch(3.625), inch(9.375)),
            count=2,
        ),
    ),
)


# The double crossarm's section, and its laminated section at 230 kV. USBR Transmission Line
# Design Manual, pp. 153 and 216.
_ARM = Rectangle(inch(2.625), inch(9.5))
_LAMINATED_ARM = Rectangle(inch(3.125), inch(10.5))


def _h_frame(
    name: str,
    voltages: tuple[Voltage, ...],
    below: Length,
    length: Length,
    apart: Length,
    x_brace: Length,
    *,
    shield: Length,
    knee: Length | None = None,
    section: Rectangle = _ARM,
) -> Frame[Wood, PoleTop]:
    """An H-frame: a double crossarm ``below`` the pole tops and ``length`` long, on poles
    ``apart``, holding a phase at its center and one ``apart`` each side of it; a shield wire
    ``shield`` above each pole top; an X-brace from ``x_brace`` below the crossarm, at 45°; and,
    with ``knee``, knee braces from ``knee`` above the crossarm on each pole to the crossarm at
    its center and at the outer phase."""
    half, arm = apart / 2, -below
    knees = (
        ()
        if knee is None
        else tuple(
            Bar(
                Point(side * half, ft(0), arm + knee),
                Point(x, ft(0), arm),
                role=Role.DIAGONAL_BRACE,
            )
            for side in (-1, 1)
            for x in (side * apart, ft(0))
        )
    )
    top = arm - x_brace
    return Frame(
        inventory=_poles.build,
        name=name,
        datum=PoleTop(()),
        voltages=voltages,
        line_angles=(),
        supports=(
            *(
                Support(Wire.SHIELD, Point(side * half, ft(0), shield), Hold.CLAMP)
                for side in (-1, 1)
            ),
            *(
                Support(Wire.PHASE, Point(x, ft(0), arm), Hold.SUSPENSION)
                for x in (-apart, ft(0), apart)
            ),
        ),
        material=Wood,
        poles=(Point(-half, ft(0), ft(0)), Point(half, ft(0), ft(0))),
        crossarms=(
            Beam(
                Point(-length / 2, ft(0), arm),
                Point(length / 2, ft(0), arm),
                material=Wood,
                section=section,
                count=2,
            ),
        ),
        braces=(
            *knees,
            *(
                Bar(
                    Point(side * half, ft(0), top),
                    Point(-side * half, ft(0), top - apart),
                    role=Role.DIAGONAL_BRACE,
                )
                for side in (-1, 1)
            ),
        ),
    )


STYRACOSAURUS = _entries["STYRACOSAURUS"] = _h_frame(
    "Styracosaurus", (kv(69),), ft_in(6, 6), ft(21), ft(10), ft(4), shield=ft(0)
)
PACHYRHINOSAURUS = _entries["PACHYRHINOSAURUS"] = _h_frame(
    "Pachyrhinosaurus", (kv(115),), ft_in(6, 6), ft(25), ft(12), ft(6), shield=ft(0)
)
PENTACERATOPS = _entries["PENTACERATOPS"] = _h_frame(
    "Pentaceratops", (kv(138),), ft(7), ft(29), ft(14), ft(9), shield=ft(0)
)
EINIOSAURUS = _entries["EINIOSAURUS"] = _h_frame(
    "Einiosaurus", (kv(161),), ft(8), ft(35), ft(17), ft(9), shield=ft(0)
)
KOSMOCERATOPS = _entries["KOSMOCERATOPS"] = _h_frame(
    "Kosmoceratops", (kv(69), kv(115)), ft_in(8, 2), ft(25), ft(12), ft(6), shield=ft(0), knee=ft(6)
)
NASUTOCERATOPS = _entries["NASUTOCERATOPS"] = _h_frame(
    "Nasutoceratops", (kv(138),), ft(7), ft(29), ft(14), ft(9), shield=ft(0), knee=ft(7)
)
# Educated guess: at 45° its knee braces would pass the pole tops, so they meet them there.
DIABLOCERATOPS = _entries["DIABLOCERATOPS"] = _h_frame(
    "Diabloceratops", (kv(161),), ft(8), ft(35), ft(17), ft(9), shield=ft(0), knee=ft(8)
)
# Educated guess for both: each crossarm ends 6 in past its outer phases, as at 69 to 161 kV.
UTAHCERATOPS = _entries["UTAHCERATOPS"] = _h_frame(
    "Utahceratops",
    (kv(230),),
    ft(10),
    ft(45),
    ft(22),
    ft(10),
    shield=ft_in(0, 6),
    section=_LAMINATED_ARM,
)
ACHELOUSAURUS = _entries["ACHELOUSAURUS"] = _h_frame(
    "Achelousaurus",
    (kv(230),),
    ft(10),
    ft(45),
    ft(22),
    ft(10),
    shield=ft_in(0, 6),
    knee=ft_in(8, 6),
    section=_LAMINATED_ARM,
)

group = Group("structures.frame", Frame, __file__, _entries)
