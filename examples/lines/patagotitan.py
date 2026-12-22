"""Build a 765 kV line on Patagotitan

Hang six Tern conductors per phase across a 426.72 m span. The drawing
leaves the shield construction open. Here we use half-inch A475 strand.
The steel takeoff includes marked steel fittings as well as the angles.
"""

# %% Setup
from openline import drawing, electrical, geometry, mechanical
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.spacer import SIX_381
from openline.catalog.hardware.yoke import SIX_381_V
from openline.catalog.structures.tower import PATAGOTITAN
from openline.environment import Earth
from openline.lines import At, Circuit, Line, Shield, Strung
from openline.materials import Steel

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
installed = mechanical.LoadCase(
    name="Installed", loads=(mechanical.SelfWeight(), back, ahead)
)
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

# %% Plot
structure_view = drawing.isometric(tower)
span_view = drawing.profile(assembly)
tower_scene = drawing.scene(tower)
span_scene = drawing.scene(assembly)
# tower_scene.save("tower.glb")
# span_scene.save("span.dxf")
# span_scene.select(connection=splice.mark, station=span).save("splice.step")
gaps = drawing.gaps(tower)
