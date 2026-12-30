"""Patagotitan's layout and resolved installation."""

from dataclasses import replace
from functools import cache
from importlib.resources import files

from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V
from openline.hardware import Mounting
from openline.structures import Envelope, Ground, Tower
from openline.structures.connections import Inventory
from openline.structures.geometry import Point
from openline.structures.panels import Base, Body, Crossarm, Head, Leg, Peak
from openline.structures.schedule import Piece, Schedule
from openline.structures.supports import Hold, Support, VSeat, Wire
from openline.units import Length, kv, m

from . import _drawing

_DATA = files("openline.catalog.structures") / "_data" / "patagotitan"
resources = (
    __file__,
    _drawing.__file__,
    str(_DATA / "framing.json.gz"),
    str(_DATA / "inventory.json.gz"),
)


@cache
def _inventory() -> Inventory:
    result: Inventory = _drawing.read("patagotitan", "inventory")
    return result


def _details(structure: Tower[Ground], height: Length | None) -> Inventory:
    return _inventory()


def build() -> Tower[Ground]:
    """Single-circuit 765 kV suspension tower with six-conductor V strings."""
    schedules: tuple[Schedule, ...] = _drawing.read("patagotitan", "framing")
    steel = {s.group: s for s in schedules}

    def split(schedule: Schedule, *, quadrants: bool = False) -> tuple[Schedule, ...]:
        # Each leg occupies one quadrant. Each peak stays on one side.
        def side(p: Point) -> tuple[bool, bool]:
            return p.across.si > 0, quadrants and p.along.si > 0

        buckets: dict[tuple[bool, bool], list[Piece]] = {}
        for piece in schedule.pieces:
            if side(piece.start) != side(piece.end):
                raise ValueError(f"{piece.mark} crosses between parts")
            buckets.setdefault(side(piece.start), []).append(piece)
        return tuple(replace(schedule, pieces=tuple(b)) for b in buckets.values())

    seat = VSeat(m(0.6), m(0.9))

    def phase(center: Point, first: int) -> Support:
        mounts = tuple(
            Point(center.across + m(dx), center.along, m(39.199999999999996))
            for dx in (-4.379229650909763, 4.379229650909763)
        )
        return Support(
            Wire.PHASE,
            center,
            Hold.V_STRING,
            mounts=mounts,
            seat=seat,
            joints=(f"J{first:04}", f"J{first + 1:04}"),
        )

    half = m(36.530459301819526 / 2)
    shields = tuple(
        Support(Wire.SHIELD, Point(m(x), m(0), m(47.18)), Hold.CLAMP, joints=(f"S{i}",))
        for i, x in enumerate((-11, 11), 1)
    )
    phases = tuple(
        phase(Point(m(x), m(0), m(32.68542205903786)), 123 + 2 * i)
        for i, x in enumerate((-13.716, 0, 13.716))
    )
    return Tower(
        name="Patagotitan",
        datum=Ground((m(0),)),
        voltages=(kv(765),),
        line_angles=(),
        envelope=Envelope(-half, half, m(47.414)),
        bases=(Base(m(0), m(11.2)),),
        legs=tuple(Leg(construction=s) for s in split(steel["Legs"], quadrants=True)),
        body=(Body(construction=steel["BodyBracing"]),),
        head=(Head(construction=steel["Fork"]),),
        crossarms=(Crossarm(construction=steel["Bridge"]),),
        peaks=tuple(Peak(construction=s) for s in split(steel["Peaks"])),
        supports=(*shields, *phases),
        mountings=(
            *(Mounting(at=s, conductor=a475_hs.IN_1_2) for s in shields),
            *(
                Mounting(at=s, conductor=TERN, insulator=SUSPENSION_765_35, yoke=SIX_381_V)
                for s in phases
            ),
        ),
        inventory=_details,
    )
