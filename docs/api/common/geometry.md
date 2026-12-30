# Geometry and drawings

Draw a structure on its own or a line between two structures. A line adds the
wires and the hardware you chose for them.

Every catalog structure includes a synthetic reference installation.
The dimensioned elevation follows the layout. Isometric drawings,
plans, GLB and CAD views use the same scheduled members and fittings.
A custom structure can also supply only an outline or a single face.

```python
from openline import drawing, geometry
from openline.catalog.structures.frame import TRICERATOPS

model = geometry.assemble(TRICERATOPS)
scene = drawing.scene(model)
scene.save("frame.glb")
scene.select(group="Crossarms").save("crossarms.step")
scene.select(phase="A").save("phase-a.glb")
```

For a tower, select an individual joint or plate by its drawing mark.

```python
from openline import drawing
from openline.catalog.structures.tower import PATAGOTITAN

drawing.elevation(PATAGOTITAN).save("tower.svg")

tower = drawing.scene(PATAGOTITAN)
tower.save("tower.glb")
tower.select(connection="J0001").save("splice.step")
plate = tower.select(mark="splice-plate-1").project("front")
```

Install `openline[drawing]` for PNG, `openline[step]` for STEP and
`openline[dxf]` for DXF. A solid projection also uses `openline[step]`.
Its visible, hidden and section curves are in millimetres. Pass a length
as `cut` to intersect the selected solids at a Y, X or Z coordinate in the
front, side or plan view respectively.

Use `drawing.gaps(PATAGOTITAN)` to locate open member ends and isolated
joints. The connectivity check uses the drawing's documented connections.

`geometry.assemble(tower)` places the reference hardware. With a line,
`geometry.assemble(line, temperature=...)` places the selected hardware
and traces the wires at the specified conductor temperature. Without a
temperature it uses the stringing condition.

STEP includes scheduled bores. The display mesh shows the outside
geometry. Use `geometry.strike(PATAGOTITAN, "A")` to measure the gap
between phase A hardware and tower steel in the reference drawing.
`geometry.separation(PATAGOTITAN, ("stay-C-3",), ("disc-180",))` measures
between two sets of marks. Both operations return the closest pair of
solids, their surface points and the gap. A zero gap includes contact and
overlap. Both operations require `openline[step]`.

## Geometry

```{openline:api} openline.geometry
```

## Drawings

```{openline:api} openline.drawing
```
