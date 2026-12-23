"""Build a 765 kV line on Patagotitan

Check a proposed suspension design with two level 426.72 m spans.
These trial loads and resistances are assumptions for comparing designs.
They require project drawings, site loads and engineering verification.
"""

# %% Setup

from openline import drawing, electrical, geometry, mechanical, reporting
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.damper import STOCKBRIDGE_1_2
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.spacer import SIX_381
from openline.catalog.hardware.yoke import SIX_381_V
from openline.catalog.structures.tower import PATAGOTITAN
from openline.environment import Earth
from openline.limits import asce10, foundations, serviceability
from openline.limits.results import Checks
from openline.lines import At, Circuit, Line, Shield, Strung
from openline.materials import Steel
from openline.mechanical.results import Study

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
    dampers=tuple(
        At(u.m(x), STOCKBRIDGE_1_2) for x in (0.95, 1.75, 424.97, 425.77)
    ),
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


loads = mechanical.LineLoads(back, ahead, drag=1.8)
installed = loads.case("Installed")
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
        mechanical.Ice(
            area_factor=1.2, thickness=u.mm(10), density=u.kg_per_m3(900)
        )
        if iced
        else None
    )
    return loads.case(
        name, wind=air, ice=ice, temperature=u.celsius(-5 if iced else 15)
    )


cases = (
    installed,
    weather("Across", 25, 90),
    weather("Reverse", 25, -90),
    weather("Along", 25, 0),
    weather("Back", 25, 180),
    weather("Ice and wind", 12, 90, iced=True),
    weather("Ice reverse", 12, -90, iced=True),
    *loads.releases(),
)
study = mechanical.study(tower, cases)

angles_basis = asce10.Angles(
    bending=u.mpa(250), shear=u.mpa(120), holes=(u.mm(24),) * 2, direct=True
)


connections = asce10.Joints(
    shear=u.mpa(120),
    fastener=asce10.Fastener(shear=u.mpa(120), proof=u.mpa(240), prying=1.25),
    weld=u.mpa(120),
    bending=u.mpa(200),
    diameter_ratio=50.0,
    fit=u.mm(0.5),
)
basis = asce10.Basis(members=angles_basis.members(tower), connections=connections)
piers = tuple(
    foundations.Footing(
        joint=j.mark,
        pier=foundations.Pier(
            diameter=u.m(1.36),
            embedment=u.m(2.2),
            tip=u.mpa(0.40),
            friction=u.mpa(0.04),
            lateral=u.mpa(0.25),
        ),
        compression=u.kn(750),
        uplift=u.kn(250),
        sliding=u.kn(150),
        overturning=u.kn_m(200),
        torsion=u.kn_m(40),
    )
    for j in tower.connections
    if j.restraint
)
movement = tuple(
    serviceability.Joint(mark=mark, horizontal=u.mm(250), vertical=u.mm(150))
    for s in tower.supports
    for mark in s.joints
)
hardware = (
    *(
        serviceability.Hardware(
            support=s,
            swing=u.degrees(25),
            tension=u.kn(100),
            reaction=u.kn(100),
            link=serviceability.Link(
                modulus=u.gpa(35),
                fitting=u.kn(300),
                hub=u.kn(400),
                dry_arc=u.m(5),
                ends=serviceability.EndLimits(
                    equivalent=u.mpa(250),
                    pin_shear=u.mpa(120),
                    bearing=u.mpa(350),
                    weld=u.mpa(200),
                    rotation=u.degrees(10),
                ),
            ),
            stay=u.kn(300),
            travel=u.mm(150),
        )
        for s in tower.phases
    ),
    *(serviceability.Hardware(support=s, reaction=u.kn(40)) for s in tower.shields),
)


def assess(result: Study) -> tuple[Checks, Checks, Checks]:
    """Apply the same design basis at either analysis order."""
    return (
        asce10.check(result, basis=basis),
        foundations.check(result, basis=piers),
        serviceability.check(result, joints=movement, hardware=hardware),
    )


steel_checks, ground, service = assess(study)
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
assumptions = (
    "Two level 426.72 m spans. Tern at 17.7 kN per wire and A475 HS at "
    "9.5 kN at 15 C. Release a full bundle or shield on one side.",
    "Static releases retain tower hardware. Spacer loads use level "
    "span tributary lengths, 12 kg and 0.10 m2 each, with wire drag. "
    "Half-inch dampers use 4.762 kg. Accessory loads do not change "
    "catenary tension.",
    "Wind at 25 m/s or 12 m/s with 10 mm radial ice at -5 C. Air 1.225 "
    "kg/m3, ice 900 kg/m3. Drag 1.0 on wires and 1.8 on steel including "
    "small fittings.",
    "Effective areas in m2 per disc 0.051, yoke 1.25, shield clamp 0.20,"
    " guard wire 0.05 and damper clamp 0.035. Ice on two faces, 20 "
    "percent extra area. No separate ice on small fittings.",
    "Take one restraint per 300 mm joint zone. Check each panel with K "
    "and Cm of 1. "
    "Allow at least two 24 mm drilled holes at the net cut. All terminals "
    "connected on both legs.",
    "Proposed principal bending stress 250 MPa. Shear on one flat leg "
    "and torque at 120 MPa. Check these project intercepts separately.",
    "Equal stiffness bolt groups, coarse threads, 120 MPa shear, 240 MPa "
    "tension, 1.25 prying factor. Sum shared demands. Allow 0.5 mm stack error. "
    "Assume 350/450 MPa steel at drilled connections and 70/200 MPa "
    "for the copper bonding plates.",
    "Check the scheduled weld lines at 120 MPa. Assume full penetration "
    "at tube ends and matching cleat roots. Confirm weld access, diaphragm "
    "fit and competing rupture paths against fabrication drawings.",
    "Reinforced attachments use 120 MPa on half the annulus and 200 MPa "
    "on the elastic section modulus. Check interaction at both faces "
    "and the joint, circumferential weld development and D/t up to 50.",
    "Use tube diameter times length for wind. Verify tubes, welds, "
    "bolts, gussets, diaphragms and fit against fabrication details.",
    "Four insulated push-pull stays per phase. Allow 2.5 m2 per stay, "
    "300 kN axial force and 150 mm travel in either direction. Verify "
    "35 GPa effective flexure on 210 x 20 mm cores, 300 kN ends and "
    "400 kN common hub. Allow 465 kg per link and require 5 m dry arc. "
    "End fittings occupy 2.09 m on the reference axis. Assume 280 kg "
    "for steel ends and 185 kg for core, housing and fittings.",
    "Check the cranked terminals at 250 MPa equivalent stress and "
    "the circular welds at 200 MPa equivalent stress. Assume 120 MPa "
    "double shear, 350 MPa bearing and 10 degrees articulation. Confirm "
    "local stress concentrations, joint flexibility and dielectric duty.",
    "Independent pier limits at grade, 750 kN compression, 250 kN uplift, "
    "150 kN sliding, 200 kNm overturning and 40 kNm torsion.",
    "Uniform trial soil tractions below grade. Use 400 kPa tip, 40 kPa "
    "shaft friction "
    "and 250 kPa lateral pressure on 1.36 m diameter by 2.2 m embedment.",
    "Mount travel 250 mm horizontal and 150 mm vertical. Swing 25 deg, "
    "100 kN per string and phase pin, 40 kN per shield clamp.",
    "Verify soils, foundation design, clearances, hardware and governing "
    "load combinations for the site. No dynamic release allowance.",
)
report = reporting.structural(
    study,
    steel_checks,
    ground,
    service,
    title="Patagotitan proposed design",
    revision="Trial 06",
    basis="Proposed design under unfactored trial loads. No site rating.",
    assumptions=assumptions,
    drawings=(utilization,),
    summary=True,
)
# report.save("patagotitan.pdf")
