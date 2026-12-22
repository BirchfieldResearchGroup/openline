# Geometry and drawings

Use `geometry.assemble` to inspect a structure or an installed span. A drawing can
take the design directly. Assemble once when you want several views of the same span
or need points along a conductor for calculations.

## Structure views

```python
from openline import drawing, geometry
from openline.catalog.structures.tower import PATAGOTITAN

tower = geometry.assemble(PATAGOTITAN)
brace = next(i for i in tower.items if i.mark == "BO001")

drawing.elevation(PATAGOTITAN).save("elevations.svg")
drawing.plan(tower).save("plan.svg")
drawing.isometric(tower).save("tower.svg")
```

The elevation uses working lines, dimensions and schematic fittings. The plan and
isometric view project the available solids and spatial linework. A drawing of the
tower alone includes the hardware and short lengths of wire documented with it.
Rectangular beams use their specified sections. Multiple members on one beam
axis are drawn side by side with no gap. Projected solids use approximate depth
ordering and swept curves use segment widths for display.

Coordinates run **across**, **along** and **up** from the structure datum.
An item known in one elevation carries a `face`. Its missing coordinate has no
physical meaning. Spatial views omit these items and raise `Missing` if there
is insufficient geometry for the view.

SVG needs only OpenLine. Install the optional renderer for PNG.

```bash
pip install "openline[drawing]"
```

```python
drawing.isometric(tower).save("tower.png")
```

## Installed spans

This example uses the `line` from the {doc}`765 kV example </examples/lines/patagotitan>`.

```python
from openline import drawing, geometry
from openline import units as u

span = geometry.assemble(line, temperature=u.celsius(35))
wire = span.wires[0]
midspan = wire.at(line.span / 2)
surface_height = midspan.height - wire.radius

drawing.profile(span).save("profile.svg")
drawing.isometric(span).save("span.svg")
```

An installed line places two copies of the structure, one at each end of the
level span. Heights are now above ground. Use `item.station` to distinguish the
two copies of a marked part. For a component with several solids, all its shapes
share its mark. The SVG keeps part marks in the spatial views.

A line draws the selected equipment at each occupied support. Matching hardware
can reuse detailed shapes. Other selections use the specified pins, string
lengths, disc envelopes and bundle positions. Wire stubs and their local armour
stay with the original tower drawing. A span supplies its own continuous wires.
Spacer and damper symbols mark the specified stations on the installed wires.

The first wires are phase subconductors in circuit and bundle order, followed
by shield wires. Each wire uses its own stringing condition unless given a common
temperature. `wire.at(distance)` evaluates the catenary directly. The sampled
curves for drawing include both endpoints, midspan and all accessory stations.
A paired support uses the line model's midpoint. When only a transverse point
is documented, the wire starts in the span end plane.

## Export 3D geometry

Use `drawing.scene` to prepare a structure, line or assembly for export.
The extension passed to `save()` chooses the format. All three formats use
the same selections and installed positions.

| File | Contents | Installation |
| --- | --- | --- |
| `.glb` | Binary glTF scene for a 3D viewer | `openline` |
| `.step`, `.stp` | STEP AP242 assembly with named parts | `openline[step]` |
| `.dxf` | DXF R2018 working lines and points in 3D model space | `openline[dxf]` |

### View a model

The {doc}`765 kV example </examples/lines/patagotitan>` includes GLB downloads
for the tower and installed span. `glb()` returns the same bytes in memory.

```python
from openline import drawing
from openline import units as u
from openline.catalog.structures.tower import PATAGOTITAN

scene = drawing.scene(PATAGOTITAN)
scene.save("tower.glb")
scene.isolate(connection="J0001").save("splice.glb")
scene.isolate(mark="BO001").save("brace.glb")
scene.isolate(group="Foundations").save("foundations.glb")
```

Open the file in a glTF viewer such as [F3D](https://f3d.app/) or import it
into [Blender](https://www.blender.org/). Neither is needed for export.
In F3D, use the [scene hierarchy](https://f3d.app/docs/user/OPTIONS/)
to browse groups and individually marked parts.

```shell
f3d tower.glb --scene-hierarchy
```

Select a connection in OpenLine to include all its members, fittings and bolts
even if the viewer has no concept of a joint. Selections retain all shapes with
the same mark and station. Filters intersect and leave the original scene intact.
In the installed span above, `J0001` occurs at both ends. Restrict the selection
to `line.span` for the far end. Continuous wires have no station.

```python
installed = drawing.scene(span, tolerance=u.mm(0.5))
splice = installed.isolate(connection="J0001")
splice.isolate(station=line.span).save("far-splice.glb")
installed.isolate(phase=line.labels[0]).save("phase.glb")
```

A scene omits shapes known in only one elevation. A design without spatial
geometry or a filter with no matches raises `Missing`. Lines and point markers
represent known axes and locations where physical sections are unavailable.

In GLB, the default 0.5 mm tolerance limits chord error on circular sections. Analytic
wires split the budget between the catenary centerline and the section. Existing
sweep paths follow their supplied stations. Measurements depend on mesh
resolution, floating-point precision and the accuracy of the underlying shapes.
Bolt geometry ends at the bearing surfaces.

GLB uses meters. A root rotation maps across, along and up onto X, negative Z
and Y. Each occurrence has an `extras.openline` record on its node. Scene
`extras.openline.connections` relates those nodes by index. A joint datum is
given in the original OpenLine coordinates. A filtered joint retains only
exported participants and is flagged `partial` when others are missing.

### Exchange CAD geometry

Install either extra on its own or both together.

```shell
pip install "openline[step,dxf]"
```

```python
from openline import drawing
from openline.catalog.structures.tower import PATAGOTITAN

scene = drawing.scene(PATAGOTITAN)
scene.save("tower.step")
scene.save("tower.dxf")

splice = scene.isolate(connection="J0001")
splice.save("splice.stp")
splice.save("splice.dxf")
```

Both CAD formats use millimeters with X across, Y along and Z up. The
scene tolerance bounds the chord error when sampling analytic span wires.
The endpoints, midpoint and accessory stations remain on the curve.
Sweeps defined by a list of stations retain those stations.

**STEP** uses Open CASCADE to build boundary representations from the model.
Drawing groups contain marked occurrences, with separate branches for each
installed structure and the span. Identical parts can share a definition.
Colors use the same display finishes as GLB. Angles use their cut faces,
bolts their grip cylinders and swept parts circular sections joined by ruled
surfaces. A schematic segment stays an edge and a location stays a vertex.
OpenLine checks each new shape before writing. The model describes the
specified geometry only. For example, a bolt does not imply a drilled hole.

**DXF** uses ezdxf to write structural axes and schematic segments as
`LINE` entities. An angle or beam carries its working line in `Item.axis`.
For example, `BO001` has a working length 60 mm longer than its cut length.
Its layer `BodyBracing_L64x64x6` combines the drawing group with nominal
dimensions rounded to millimeters. The steel section retains its 6.4 mm
thickness in STEP. Conductor and shield centerlines are 3D `POLYLINE`
entities. Supports, accessory locations and complete connection datums
are `POINT` entities.

The DXF of `J0001` contains two member lines and the joint point. Its STEP
assembly contains two cut angles, four plates and 24 bolts. A selection of
bolts alone raises `Missing` in DXF because it has no structural linework
or location points. Joint points are independent of the member endpoints.
Each DXF entity stores its mark in `OPENLINE` extended data (code 1000),
followed by its phase (1000) and station in millimeters (1040) when present.

## Assembly API

```{openline:api} openline.geometry
:order: assemble Assembly Item Segment SpanWire
```

## Drawing API

```{openline:api} openline.drawing
:order: elevation plan isometric profile scene Drawing Scene
```
