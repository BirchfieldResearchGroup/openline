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

## Geometry

```{openline:api} openline.geometry
```

## Drawings

```{openline:api} openline.drawing
```
