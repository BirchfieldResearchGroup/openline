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

## Assembly API

```{openline:api} openline.geometry
:order: assemble Assembly Item Segment SpanWire
```

## Drawing API

```{openline:api} openline.drawing
:order: elevation plan isometric profile Drawing
```
