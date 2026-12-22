"""Patagotitan's layout and the proposed design applied to its drawing."""

from dataclasses import dataclass, replace

from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V
from openline.hardware import Mounting
from openline.structures import Envelope, Ground, Tower
from openline.structures.connections import Inventory
from openline.structures.geometry import Point
from openline.structures.members import Behavior
from openline.structures.panels import Base, Body, Crossarm, Head, Leg, Peak
from openline.structures.schedule import Piece, Schedule
from openline.structures.supports import Hold, Support, VSeat, Wire
from openline.units import kv, m

from .. import _drawing
from . import equipment, framing, steelwork

resources = (
    __file__,
    framing.__file__,
    equipment.__file__,
    steelwork.__file__,
    str(steelwork.table),
    *_drawing.resources("patagotitan"),
)

_ASSUMPTIONS = (
    "Proposed design for static analysis. Resized angles retain their working lines and heel "
    "cuts. Check fit, drilling, insulation and site conditions before use.",
    "Sleeves and gusset tubes reinforce individual transfers. Carry each at its rigid joint. "
    "Assume full development into the angle and diaphragm. Welds and fittings need detailing.",
    "Four 260 kg insulated stays per phase. Effective stiffness 2 MN/m in tension and "
    "compression, pinned at the bridge and common yoke hub. No preload.",
    "Flexural angles with proposed yield 350 MPa, ultimate 450 MPa, E 210 GPa, Poisson ratio"
    " 0.30 and density 7850 kg/m3.",
    "Rigid gussets and centroid offsets. Project plate datums onto continuous members. Add "
    "rigid waist ties, clips, elbows, bridge splices, hanger diaphragms and peak closures.",
    "Four fixed pier axes at grade. Gross concrete at 2400 kg/m3 included once at the supports.",
    "Gross solids before drilling and overlap deductions. Assume 8.5 kg per disc, 5 kg per "
    "phase clamp and 2 kg per damper weight. Steel guard wires span paired arms.",
    "String weight shared by pin distance. Lump yokes and armour at the bundle and shield "
    "hardware at the clamp. For tower modes, split suspended mass equally among upper "
    "mounts.",
    "Shown wire stubs use Tern and half-inch A475 HS strand. Spans supply wire loads.",
)


@dataclass(frozen=True, slots=True)
class _Details:
    schedules: tuple[Schedule, ...]
    supports: tuple[Support, ...]

    def __call__(self) -> Inventory:
        raw = _drawing.inventory("patagotitan")
        pieces = {p.mark: p for s in self.schedules for p in s.pieces}
        joints = framing.connections(raw, pieces, self.supports)
        joints, tubes = steelwork.reinforce(joints, pieces)
        return Inventory(
            components=(
                *equipment.components(raw, self.supports),
                *tubes,
                *equipment.stays(joints, self.supports),
            ),
            connections=joints,
        )

    def __str__(self) -> str:
        return "Component and connection drawing with proposed framing"


def build() -> Tower[Ground]:
    """Single-circuit 765 kV suspension tower with a six-conductor V-string assembly."""
    drawing, steel = _drawing.steel(
        "patagotitan", material=equipment.FrameSteel, behavior=Behavior.FLEXURAL
    )

    steel = steelwork.angles(steel)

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

    pins = drawing["pins"]
    seat = VSeat(m(2 * pins["ear"]), m(pins["drop"]))

    def phase(center: Point, first: int) -> Support:
        mounts = tuple(
            Point(center.across + m(dx), center.along, m(pins["z_hang"]))
            for dx in (-pins["hx"], pins["hx"])
        )
        return Support(
            Wire.PHASE,
            center,
            Hold.V_STRING,
            mounts=mounts,
            seat=seat,
            joints=(f"J{first:04}", f"J{first + 1:04}"),
        )

    half = m(drawing["width"] / 2)
    shields = tuple(
        Support(Wire.SHIELD, _drawing.point(p), Hold.CLAMP, joints=(f"S{i}",))
        for i, p in enumerate(drawing["shields"], 1)
    )
    phases = tuple(phase(_drawing.point(p), 123 + 2 * i) for i, p in enumerate(drawing["phases"]))
    return Tower(
        name="Patagotitan",
        datum=Ground((m(0),)),
        voltages=(kv(765),),
        line_angles=(),
        envelope=Envelope(-half, half, m(drawing["top"])),
        bases=(Base(m(0), m(drawing["base"])),),
        legs=tuple(Leg(construction=s) for s in split(steel["Legs"], quadrants=True)),
        body=(Body(construction=steel["BodyBracing"]),),
        head=(Head(construction=steel["Fork"]),),
        crossarms=(Crossarm(construction=steel["Bridge"]),),
        peaks=tuple(Peak(construction=s) for s in split(steel["Peaks"])),
        supports=(*shields, *phases),
        mountings=(
            *(Mounting(at=s) for s in shields),
            *(
                Mounting(at=s, conductor=TERN, insulator=SUSPENSION_765_35, yoke=SIX_381_V)
                for s in phases
            ),
        ),
        assumptions=_ASSUMPTIONS,
        inventory=_Details(tuple(steel.values()), (*shields, *phases)),
    )
