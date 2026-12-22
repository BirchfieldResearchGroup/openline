"""Build a 765 kV line on Patagotitan

Check a proposed suspension design with two level 426.72 m spans.
These trial loads and resistances are assumptions for comparing designs.
They require project drawings, site loads and engineering verification.
"""

# %% Setup
import math
from collections import defaultdict
from dataclasses import replace
from itertools import pairwise

from openline import drawing, electrical, geometry, mechanical, reporting
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.spacer import SIX_381
from openline.catalog.hardware.yoke import SIX_381_V
from openline.catalog.structures.tower import PATAGOTITAN
from openline.environment import Earth
from openline.limits import asce10, foundations, serviceability
from openline.lines import At, Circuit, Line, Shield, Strung
from openline.materials import Steel
from openline.structures.connections import Connection, Incidence
from openline.structures.schedule import Component, Owner, Piece, Revolution
from openline.structures.sections import EqualAngle, Pipe
from openline.structures.supports import Support

# %% Calculation
tower = PATAGOTITAN
angles = u.kg(sum(schedule.mass.si for schedule in tower.schedules))
steel = mechanical.takeoff(tower).select(material=Steel).mass
splice = next(j for j in tower.connections if j.name == "leg splice")
bolts = len(splice.bolts)
unconnected = mechanical.connectivity(tower).unconnected

# Results: angles, steel, bolts, unconnected

span = u.m(426.72)
circuit = Circuit.uniform(
    TERN,
    tower.phases,
    Strung(u.kn(17.7), u.celsius(15)),
    insulator=SUSPENSION_765_35,
    yoke=SIX_381_V,
    voltage=u.kv(765),
    spacers=tuple(
        At(u.m(x), SIX_381)
        for x in (36.576, 85.344, 158.496, 207.264, 280.416, 329.184, 402.336)
    ),
)
shields = Shield.each(
    a475_hs.IN_1_2,
    tower.shields,
    Strung(u.kn(9.5), u.celsius(15)),
    dampers=tuple(At(u.m(x)) for x in (0.95, 1.75, 424.97, 425.77)),
)
line = Line(
    structure=tower,
    height=u.m(0),
    span=span,
    circuits=(circuit,),
    shields=shields,
    earth=Earth(u.ohm_m(100), 10),
)
temperature = u.celsius(35)
ahead = mechanical.SpanLoad(line, "start", u.celsius(15))
back = mechanical.SpanLoad(line, "end", u.celsius(15))
bundle_end_load = -ahead.pulls[0].up


def spacers(end: mechanical.SpanLoad) -> tuple[mechanical.Equipment, ...]:
    """Tributary spacer loads at the end of a level span."""
    area = 0.10
    weight = 12 * u.GRAVITY
    if end.ice:
        weight += 2 * area * end.ice.thickness.si * end.ice.density.si * u.GRAVITY
        area *= 1.2
    pressure = end.wind.pressure.si * end.wind.drag if end.wind else 0.0
    angle = end.wind.direction.si if end.wind else 0.0
    result = []
    for phase in end.line.circuits[0].phases:
        support = end.termination(phase)
        if support in end.released:
            continue
        share = sum(x.station.si / end.line.span.si for x in phase.spacers)
        if end.end == "start":
            share = len(phase.spacers) - share
        result.append(
            mechanical.Equipment(
                support,
                up=u.n(-weight * share),
                across=u.n(share * pressure * area * math.sin(angle)),
                along=u.n(share * pressure * area * math.cos(angle)),
            )
        )
    return tuple(result)


def loading(
    name: str,
    left: mechanical.SpanLoad,
    right: mechanical.SpanLoad,
    *actions: mechanical.Wind | mechanical.Ice,
) -> mechanical.LoadCase:
    return mechanical.LoadCase(
        name=name,
        loads=(
            mechanical.SelfWeight(),
            left,
            right,
            *spacers(left),
            *spacers(right),
            *actions,
        ),
    )


installed = loading("Installed", back, ahead)
readiness = mechanical.readiness(tower, installed)
parameters = electrical.parameters(line, temperature, u.hz(60))
positive = parameters.positive.impedance
zero = parameters.zero.impedance

# Results: bundle_end_load, positive, zero

assembly = geometry.assemble(line, temperature=temperature)
phase_sag = assembly.wires[0].sag
shield_sag = assembly.wires[-1].sag
clearance = min(w.at(span / 2).height - w.radius for w in assembly.wires if w.phase)

# Results: phase_sag, shield_sag, clearance

# One exposure allowance per assembly, at a mark carried by that assembly.
# The frame coefficient includes small fittings, gussets and fasteners.
exposed = {
    "disc": 0.051,
    "insulated stay": 2.5,
    "bundle yoke": 1.25,
    "shield clamp": 0.20,
    "guard wire": 0.05,
    "damper clamp": 0.035,
}


def projected(part: Component) -> u.Area:
    if part.group == "Reinforcement":
        (shape,) = part.shapes
        assert isinstance(shape, Revolution)
        assert isinstance(shape.section, Pipe)
        return u.m2(shape.section.diameter.si * shape.start.distance(shape.end))
    return u.m2(exposed.get(part.name, 0.0))


areas = tuple(
    (k, projected(c))
    for k, c in tower.components.items()
    if c.owner is not Owner.CONDUCTOR
)


def weather(
    name: str, speed: float, angle: float, *, iced: bool = False
) -> mechanical.LoadCase:
    air = mechanical.Wind(
        speed=u.m_per_s(speed),
        direction=u.degrees(angle),
        density=u.kg_per_m3(1.225),
        drag=1.0,
    )
    ice = (
        mechanical.Ice(thickness=u.mm(10), density=u.kg_per_m3(900))
        if iced
        else None
    )
    drag = replace(
        air,
        drag=1.8,
        areas=tuple((mark, area * (1.2 if iced else 1.0)) for mark, area in areas),
    )
    coating = (
        ()
        if ice is None
        else (
            replace(
                ice,
                volumes=tuple(
                    (mark, u.m3(2 * area.si * ice.thickness.si))
                    for mark, area in areas
                ),
            ),
        )
    )

    def loaded(end: mechanical.SpanLoad) -> mechanical.SpanLoad:
        return replace(
            end, temperature=u.celsius(-5 if iced else 15), wind=air, ice=ice
        )

    return loading(name, loaded(back), loaded(ahead), drag, *coating)


def releases(support: Support, label: str) -> tuple[mechanical.LoadCase, ...]:
    return (
        loading(f"{label} off ahead", back, replace(ahead, released=(support,))),
        loading(f"{label} off back", replace(back, released=(support,)), ahead),
    )


cases = (
    installed,
    weather("Across", 25, 90),
    weather("Reverse", 25, -90),
    weather("Along", 25, 0),
    weather("Back", 25, 180),
    weather("Ice and wind", 12, 90, iced=True),
    weather("Ice reverse", 12, -90, iced=True),
    *(
        case
        for support, label in zip(
            tower.supports,
            ("Shield 1", "Shield 2", "Phase A", "Phase B", "Phase C"),
            strict=True,
        )
        for case in releases(support, label)
    ),
)
study = mechanical.study(tower, cases)

# Only through joints with another participating member provide intermediate
# bracing. Neither mesh subdivisions nor climbing equipment reduce KL.
stations: dict[str, set[float]] = defaultdict(set)
for joint in tower.connections:
    if len(joint.members) > 1:
        for incidence in joint.members:
            if incidence.station is not None:
                stations[incidence.member].add(round(incidence.station.si, 9))


def member(piece: Piece) -> asce10.Member:
    section = piece.section
    assert isinstance(section, EqualAngle)
    brace = tuple(u.m(x) for x in sorted(stations[piece.mark]))
    length = max(b - a for a, b in pairwise((u.m(0), *brace, piece.working_length)))
    thickness = section.thickness
    flat = section.leg - thickness
    # Project net section and shear/torque intercepts at a single angle.
    net = asce10.net_area(
        section.area, thickness=thickness, holes=(u.mm(24),) * 2, punched=False
    )
    stress = u.mpa(120)
    major, minor = section.moduli
    limit = u.mpa(250).si
    bending = asce10.Bending(
        lengths=(length, length),
        cm=(1.0, 1.0),
        moments=(u.n_m(major.si * limit), u.n_m(minor.si * limit)),
    )
    return asce10.Member(
        mark=piece.mark,
        flat_width=flat,
        net=net,
        one_leg=piece.role != "chord",
        role="leg" if piece.role == "chord" else "brace",
        bracing=brace,
        slenderness=length.si / section.radii[1].si,
        bending=bending,
        shear=u.n(stress.si * flat.si * thickness.si),
        torsion=u.n_m(stress.si * section.torsion.si / thickness.si),
    )


def attachment(joint: Connection, end: Incidence) -> asce10.TransferLimit:
    if end.reinforcement is not None:
        (shape,) = tower.components[end.reinforcement].shapes
        assert isinstance(shape, Revolution)
        assert isinstance(shape.section, Pipe)
        # Project envelope for a fully developed reinforced attachment.
        # Use half the area in shear and the elastic section modulus in bending.
        section = shape.section
        return asce10.TransferLimit(
            joint=joint.mark,
            member=end.member,
            force=u.n(u.mpa(120).si * section.area.si / 2),
            moment=u.n_m(u.mpa(200).si * section.moduli[0].si),
            points=(shape.start, shape.end),
        )
    primary = tower.pieces[end.member].role == "chord"
    return asce10.TransferLimit(
        joint=joint.mark,
        member=end.member,
        force=u.kn(800 if primary else 150),
        moment=u.kn_m(80 if primary else 8),
    )


basis = asce10.Basis(
    members=tuple(member(p) for p in tower.pieces.values()),
    connections=tuple(
        attachment(j, i) for j in tower.connections for i in j.members
    ),
)
steel_checks = asce10.check(study, basis=basis)
piers = tuple(
    foundations.Footing(
        joint=j.mark,
        compression=u.kn(750),
        uplift=u.kn(250),
        sliding=u.kn(150),
        overturning=u.kn_m(200),
        torsion=u.kn_m(40),
    )
    for j in tower.connections
    if j.restraint
)
ground = foundations.check(study, basis=piers)
service = serviceability.check(
    study,
    joints=tuple(
        serviceability.Joint(mark=mark, horizontal=u.mm(250), vertical=u.mm(150))
        for s in tower.supports
        for mark in s.joints
    ),
    hardware=(
        *(
            serviceability.Hardware(
                support=s,
                swing=u.degrees(25),
                tension=u.kn(100),
                reaction=u.kn(100),
                stay=u.kn(300),
                travel=u.mm(150),
            )
            for s in tower.phases
        ),
        *(
            serviceability.Hardware(support=s, reaction=u.kn(40))
            for s in tower.shields
        ),
    ),
)
steel_status = steel_checks.status
foundation_status = ground.status
service_status = service.status

# Results: steel_status, foundation_status, service_status

# %% Plot
structure_view = drawing.isometric(tower)
span_view = drawing.profile(assembly)
tower_scene = drawing.scene(tower)
span_scene = drawing.scene(assembly)
# tower_scene.save("tower.glb")
# span_scene.save("span.dxf")
# span_scene.select(connection=splice.mark, station=span).save("splice.step")

utilization = drawing.utilization(steel_checks)
# See every failed or missing check before using a governing result.
report = reporting.structural(
    study,
    steel_checks,
    ground,
    service,
    title="Patagotitan proposed design",
    revision="Trial 02",
    basis="Preliminary comparison under unfactored trial loads. No site rating.",
    assumptions=(
        "Two level 426.72 m spans. Tern at 17.7 kN per wire and A475 HS at "
        "9.5 kN at 15 C. Release a full bundle or shield on one side.",
        "Static releases retain tower hardware. Spacer loads use level "
        "span tributary lengths, 12 kg and 0.10 m2 each, with wire drag. "
        "Spacers do not change the catenary tension.",
        "Wind at 25 m/s or 12 m/s with 10 mm radial ice at -5 C. Air 1.225 "
        "kg/m3, ice 900 kg/m3. Drag 1.0 on wires and 1.8 on steel including "
        "small fittings.",
        "Effective areas in m2 per disc 0.051, yoke 1.25, shield clamp 0.20,"
        " guard wire 0.05 and damper clamp 0.035. Ice on two faces, 20 "
        "percent extra area. No separate ice on small fittings.",
        "Assume both axes braced at connected through joints. Longest panel "
        "with K and Cm of 1. Two 24 mm drilled holes at the net cut. Chords "
        "connected on both legs.",
        "Proposed principal bending stress 250 MPa. Shear on one flat leg "
        "and torque at 120 MPa. Check these project intercepts separately.",
        "Bare attachments use linear force and moment interaction at the "
        "datum. Chords use 800 kN and 80 kNm. Others use 150 kN and 8 kNm.",
        "Reinforced attachments use 120 MPa on half the annulus and 200 MPa "
        "on the elastic section modulus. Check interaction at both faces "
        "and the joint. Assume full development, with no credit for bolts.",
        "Use tube diameter times length for wind. Verify tubes, welds, "
        "bolts, gussets, diaphragms and fit against fabrication details.",
        "Four insulated push-pull stays per phase. Allow 2.5 m2 per stay, "
        "300 kN axial force and 150 mm travel in either direction. Verify "
        "stability, end fittings, insulation and the common yoke hub.",
        "Independent pier limits at grade, 750 kN compression, 250 kN uplift, "
        "150 kN sliding, 200 kNm overturning and 40 kNm torsion.",
        "Mount travel 250 mm horizontal and 150 mm vertical. Swing 25 deg, "
        "100 kN per string and phase pin, 40 kN per shield clamp.",
        "Verify soils, foundation design, clearances, hardware and governing "
        "load combinations for the site. No dynamic release allowance.",
    ),
    drawings=(utilization,),
    summary=True,
)
# report.save("patagotitan.pdf")
