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
```

Install `openline[drawing]` for PNG, `openline[step]` for STEP and
`openline[dxf]` for DXF.

For a solved structure, `drawing.deformed(response, scale=10)` compares the
displaced axes with the original framing. The same scale on
`drawing.scene(tower).deformed(response, scale=10)` gives a GLB of the member
centerlines. Use the original scene for fabrication exports.

STEP includes the scheduled bores. The display mesh shows the outside
geometry. `geometry.strike(response, "A")` checks local live hardware
against displaced steel. The recovered member curves translate each
section, and the shown wire ends follow the seat. Check full-span
blowout and section twist separately.

## Geometry

```{openline:api} openline.geometry
```

## Drawings

```{openline:api} openline.drawing
```
