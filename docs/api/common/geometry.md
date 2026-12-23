# Geometry and drawings

Draw a structure on its own or a line between two structures. A line adds the
wires and the hardware you chose for them.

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

For a solved structure, `drawing.deformed(response, scale=10)` compares the
displaced axes with the original framing. The same scale on
`drawing.scene(tower).deformed(response, scale=10)` gives a GLB of the member
centerlines. Use the original scene for fabrication exports.

STEP includes the scheduled bores. The display mesh shows the outside
geometry. `geometry.strike(response, "A")` checks local live hardware
against displaced steel. The recovered member curves translate each
section, and the shown wire ends follow the seat. Check full-span
blowout and section twist separately.

Use `geometry.separation(response, ("stay-C-3",), ("disc-180",))`
for two sets of marks. The closest pair, both surface points and their
gap refer to the solved position. Pass the tower to measure the unloaded
assembly. A zero gap includes contact and overlap.

## Geometry

```{openline:api} openline.geometry
```

## Drawings

```{openline:api} openline.drawing
```
