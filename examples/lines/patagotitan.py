"""Build a 765 kV line on Patagotitan

Trace the tower connections, then calculate impedance, sag and midspan
clearance for a 426.72 m span with six conductors per phase.
"""

# %% Setup

from openline import drawing, electrical, geometry, structures
from openline import units as u
from openline.catalog.conductors.astm import a475_hs
from openline.catalog.conductors.astm.b232 import TERN
from openline.catalog.hardware.damper import STOCKBRIDGE_1_2
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.spacer import SIX_381
from openline.catalog.hardware.yoke import SIX_381_V
from openline.catalog.structures.tower import PATAGOTITAN
from openline.environment import Earth
from openline.lines import At, Circuit, Line, Shield, Strung

tower = PATAGOTITAN
SPLICE = "J0001"


def build_line() -> Line:
    """Install the conductors, suspension assemblies and span accessories."""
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
    return Line(
        structure=tower,
        height=u.m(0),
        span=span,
        circuits=(circuit,),
        shields=shields,
        earth=Earth(u.ohm_m(100), 10),
    )


# %% Calculation
if __name__ == "__main__":
    angles = u.kg(sum(schedule.mass.si for schedule in tower.schedules))
    splice = next(j for j in tower.connections if j.mark == SPLICE)
    bolts = len(splice.bolts)
    graph = structures.connectivity(tower)
    groups = len(graph.groups)
    open_ends = len(graph.open_ends)

    # Results: angles, bolts, groups, open_ends

    line = build_line()
    temperature = u.celsius(35)
    parameters = electrical.parameters(line, temperature, u.hz(60))
    positive = parameters.positive.impedance
    zero = parameters.zero.impedance

    # Results: positive, zero

    assembly = geometry.assemble(line, temperature=temperature)
    phase_sag = assembly.wires[0].sag
    shield_sag = assembly.wires[-1].sag
    clearance = min(
        w.at(line.span / 2).height - w.radius for w in assembly.wires if w.phase
    )

    # Results: phase_sag, shield_sag, clearance

    # %% Plot
    structure_view = drawing.isometric(tower)
    span_view = drawing.profile(assembly)
    tower_scene = drawing.scene(tower)
    span_scene = drawing.scene(assembly)
    # tower_scene.save("tower.glb")
    # span_scene.save("span.dxf")
    # view = span_scene.select(connection=splice.mark, station=line.span)
    # view.save("splice.step")
