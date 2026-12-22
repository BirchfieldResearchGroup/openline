"""Build a 765 kV line on Patagotitan

Inspect the connections, take off the modeled steel and draw a 426.72 m span.
The drawing specifies wire weights, diameters and horizontal tensions. Use
those values directly. The study uses a stringing temperature of 15 °C,
soil resistivity of 100 Ω m and relative permittivity of 10.
The drawing supplies no internal impedance measurements for this study.
"""

# %% Setup
from openline import drawing, electrical, geometry, mechanical
from openline import units as u
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V
from openline.catalog.structures.tower import PATAGOTITAN
from openline.conductors import WireSpec
from openline.environment import Earth
from openline.lines import Circuit, Line, Shield, Strung
from openline.materials import Steel

# %% Calculation
tower = PATAGOTITAN
angles = len(tower.pieces)
angle_mass = sum((s.mass for s in tower.schedules), u.kg(0))
bill = mechanical.takeoff(tower)
steel_mass = bill.select(material=Steel).mass
unresolved = len(bill.unresolved)

# Results: angles, angle_mass, steel_mass, unresolved

connections = len(tower.connections)
bolts = len({mark for joint in tower.connections for mark in joint.bolts})
splice = next(j for j in tower.connections if j.name == "leg splice")
plates_at_first_splice = len(splice.parts)

# Results: connections, bolts, plates_at_first_splice

span = u.m(426.72)
phase_wire = WireSpec(name="Tern", diameter=u.mm(27), weight=u.n_per_m(13.07))
shield_wire = WireSpec(name="Shield", diameter=u.mm(11.5), weight=u.n_per_m(3.90))
temperature = u.celsius(15)
circuit = Circuit.uniform(
    phase_wire,
    tower.phases,
    Strung(u.kn(17.7), temperature),
    insulator=SUSPENSION_765_35,
    yoke=SIX_381_V,
    voltage=u.kv(765),
    spacers=tuple(
        u.m(x)
        for x in (36.576, 85.344, 158.496, 207.264, 280.416, 329.184, 402.336)
    ),
)
shields = Shield.each(
    shield_wire,
    tower.shields,
    Strung(u.kn(9.5), temperature),
    dampers=(u.m(0.95), u.m(1.75), span - u.m(1.75), span - u.m(0.95)),
)
line = Line(
    structure=tower,
    height=u.m(0),
    span=span,
    circuits=(circuit,),
    shields=shields,
    earth=Earth(u.ohm_m(100), 10),
)
assembly = geometry.assemble(line, temperature=temperature)
wire_count = len(assembly.wires)
phase_sag = assembly.wires[0].sag
shield_sag = assembly.wires[-1].sag
clearance = min(w.at(span / 2).height - w.radius for w in assembly.wires if w.phase)
admittance = electrical.admittance(line, temperature, u.hz(60))
phase_a = admittance["main.A", "main.A"]

# Results: wire_count, phase_sag, shield_sag, clearance, phase_a

# %% Plot
structure_view = drawing.isometric(tower)
span_view = drawing.profile(assembly)
tower_scene = drawing.scene(tower)
span_scene = drawing.scene(assembly)
# Save a viewer file, working lines or the solid assembly at the far splice.
# tower_scene.save("tower.glb")
# span_scene.save("span.dxf")
# span_scene.isolate(connection=splice.mark, station=span).save("splice.step")
