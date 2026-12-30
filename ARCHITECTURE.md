# OpenLine architecture

OpenLine is a Python library for overhead transmission lines. The caller
chooses a design, supplies operating conditions and decides what to save.

## Data flow

```mermaid
flowchart LR
    design[Catalog or custom design] --> tower[Structure and hardware]
    tower --> graph[structures.connectivity]
    graph --> gaps[drawing.gaps]
    tower --> assembly[Reference assembly]
    assembly --> output[Drawings and CAD]
    tower --> line[Line]
    design --> line
    line --> electrical[Electrical parameters]
    line --> span[geometry.assemble]
    line --> sag[Conductor sag and tension]
    heat[Temperature input or thermal rating] --> sag
    sag --> span
    span --> output
```

Poles, frames and towers share a physical model. Schedules describe the cut
members, components describe the other solids, and connections join them
by mark. A line assigns each occupied support once. Connectivity describes
the links among members. It says nothing about load capacity.

## Catalog models

Catalog lookup loads the requested collection. Looking up conductors
leaves structure data unloaded. Electrical matching uses the support
layout and line equipment. Changes to meshes, drawings and shop details
leave the matching tables valid.

The catalog keeps the layout separate from the resolved installation.
A davit pole can accept a different shaft profile and a tower can stand
at several heights. The layout supplies dimensions for the schematic
elevation. A family builder uses those dimensions to place the solids
when a caller requests the inventory or a spatial view.

| Input | Reference geometry |
| --- | --- |
| Pole or frame | Tapered shafts, crossarms, davits, braces and mounting points |
| Lattice bars or panels | Opposed trusses, lacing, diaphragms, foundations and hanger pins |
| Patagotitan | Finished member and hardware schedules compiled from the source model |

The family builders in `catalog/structures` share `_shop.py` for marked
parts and joints and `_equipment.py` for wire attachments. The static
Patagotitan model includes its holes, reinforcement and welds. Regenerate
it from the repository root with
`python -m sources.openline.patagotitan.builder`. Add `--check` to compare
the packaged records with the source. The source builder stays outside
the Python package.

## Where code belongs

| Responsibility | Location |
| --- | --- |
| Quantities, records and material properties | `units`, `records`, `materials` |
| Named designs and dimensions keyed by drawing mark | `catalog` |
| Members, sections, solids, supports, connections and connectivity | `structures` |
| Wires, fittings, circuits and stringing conditions | `conductors`, `hardware`, `lines` |
| Conductor properties, sag and tension | `mechanical` |
| Impedance, admittance and propagation | `electrical` |
| Weather, thermal ratings and line limits | `environment`, `ratings`, `limits` |
| Fitting catalog lines to branch equivalents | `matching` |
| Installed equipment, catenary positions and static clearances | `geometry` |
| Diagrams, projections and file exports | `drawing` |

## From drawing to span

1. `geometry.assemble(structure)` places the reference hardware.
   `structures.connectivity(structure)` follows joint incidences and
   shared parts. On unscheduled spatial trusses it matches endpoints.
   A crossing alone never creates a joint.
2. `geometry.assemble(line, temperature=...)` places the selected equipment
   at each end. The line supplies its own conductors and accessories.
   `assembly.structure` holds the height-specific local drawing.
   The assembly retains compatible details from the reference drawing.
3. `mechanical` calculates sag and tension from the conductor, stringing
   condition, span and temperature. The span geometry uses these same
   calculations for conductor positions and accessory locations.
4. `drawing` consumes the resulting geometry. CAD dependencies load when
   a caller requests a format or operation that needs them.

## Extending the library

Keep reusable calculations in `src/openline` and catalog-specific data with
the design. Use `examples/` for worked calculations and `tools/` for batch
rendering. A script can expose a constructor such as
`examples.lines.patagotitan.build_line()` and run its example under the
main guard. Importing the constructor should leave the filesystem alone.

Import other domains through public modules. Keep drawing dependencies
out of calculations and repository scripts out of the library.
`tests/openline/test_architecture.py` checks these boundaries.
