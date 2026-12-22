# Lines

Place hardware by distance from the first structure. When only the station
is known, use `At(m(35))`.

```python
from openline.catalog.hardware.spacer import SIX_381
from openline.lines import At
from openline.units import m

spacers = (At(m(36.576), SIX_381), At(m(85.344), SIX_381))
```

```{openline:api} openline.lines
```
