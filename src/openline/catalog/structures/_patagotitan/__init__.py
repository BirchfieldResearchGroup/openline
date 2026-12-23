"""Patagotitan's layout and the proposed design applied to its drawing."""

from dataclasses import dataclass, replace

from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V
from openline.hardware import Mounting
from openline.structures import Envelope, Ground, Tower, drilling
from openline.structures.connections import Inventory
from openline.structures.geometry import Point
from openline.structures.members import Behavior
from openline.structures.panels import Base, Body, Crossarm, Head, Leg, Peak
from openline.structures.schedule import Piece, Schedule
from openline.structures.supports import Hold, Support, VSeat, Wire
from openline.units import kv, m, mm

from .. import _drawing
from . import equipment, framing, shop, steelwork

resources = (
    __file__,
    framing.__file__,
    shop.__file__,
    drilling.__file__,
    equipment.__file__,
    steelwork.__file__,
    str(steelwork.table),
    *_drawing.resources("patagotitan"),
)

_ASSUMPTIONS = (
    "Proposed design for static analysis. Resized angles retain their working lines and heel "
    "cuts. Check fit, drilling, insulation and site conditions before use.",
    "Sleeves and gusset tubes reinforce individual transfers. Carry each at its rigid joint. "
    "Assume full penetration at each tube wall. Verify development into the diaphragm.",
    "Four 465 kg insulated stays per phase. Effective stiffness 2 MN/m in tension and "
    "compression with compliant ends. Use the hub-to-joint line of thrust "
    "with 210 x 20 mm cores and zero preload. "
    "Allow 280 kg for the two steel terminals and 185 kg for the core, housing and fittings. "
    "Verify the pin seats, welds, effective stiffness and local stresses independently.",
    "Flexural angles with proposed yield 350 MPa, ultimate 450 MPa, E 210 GPa, Poisson ratio"
    " 0.30 and density 7850 kg/m3.",
    "Trial crossing springs 50 kNm/rad per local axis. Proposed lateral restraint "
    "2 MN/m and 25 kN at crossings, 20 MN/m and 150 kN at diaphragms on each axis. "
    "Fork heads use 20 mm plates with two 120 mm effective shear strips. "
    "Verify restraint from the assembled connection and adjacent steel.",
    "Rigid gussets and centroid offsets. Project plate datums onto continuous members. Add "
    "rigid waist ties, clips, elbows, bridge splices, hanger diaphragms and peak closures.",
    "Four fixed pier axes at grade. Gross concrete at 2400 kg/m3 included once at the supports.",
    "Proposed drilled steel and bolts use 350 MPa yield and 450 MPa ultimate. "
    "Copper lugs use 70 MPa yield and 200 MPa ultimate. Verify material certificates.",
    "Field bolt both legs of the cleats and double cover splices. Use 2 mm diametral "
    "clearance. Shop weld the remaining terminals to fitted diaphragms. Assume the cleat "
    "roots develop the section. Confirm diaphragm fit, weld access and local stresses.",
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
        inventory = Inventory(
            components=(
                *equipment.components(raw, self.supports),
                *tubes,
                *equipment.stays(joints, self.supports),
            ),
            connections=joints,
        )

        return drilling.drill(shop.detail(inventory, pieces), pieces, clearance=mm(2))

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
            *(Mounting(at=s, conductor=a475_hs.IN_1_2) for s in shields),
            *(
                Mounting(at=s, conductor=TERN, insulator=SUSPENSION_765_35, yoke=SIX_381_V)
                for s in phases
            ),
        ),
        assumptions=_ASSUMPTIONS,
        inventory=_Details(tuple(steel.values()), (*shields, *phases)),
    )
