# Hardware

A V-string can terminate at a common pin or at two separate pins above a bundle.
For a two-pin seat the string's `span` covers both fittings and the disc stack.
The yoke must match the pin spacing and the height of the pins above the bundle center.

```python
from openline.catalog.hardware.disc_string import SUSPENSION_765_35
from openline.catalog.hardware.yoke import SIX_381_V
from openline.catalog.structures.tower import PATAGOTITAN

support = PATAGOTITAN.phases[0]
lower_pins = support.pins
wires = support.held(SUSPENSION_765_35, SIX_381_V)
```

A tower can give a `Mounting` for each support to identify the equipment represented
in its detailed drawing. The mounting keeps the drawn pin locations and wire diameter.
An installed line selects its own string and yoke for each phase. See {doc}`geometry`.

```{openline:api} openline.hardware
```
