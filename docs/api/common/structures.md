# Structures

```{openline:api} openline.structures
```

## Supports

```{openline:api} openline.structures.supports
```

A structure holds each wire at a support. The line chooses what hangs there: a phase's
insulator string and the yoke that holds its bundle (`Phase`). `Support.end` is where a support
holds one conductor with a string, and `Support.held` each conductor of a bundle.
For a V with two distinct lower pins, `Support.end` is the bundle center. The two upper
`mounts` pair with the lower `pins` from left to right. Each `legs` length includes the
disc stack and both end fittings. The seat fixes the bundle center, so the yoke drop
is applied only once.

```python
from openline.catalog.hardware.disc_string import TM_1A_69
from openline.catalog.structures.pole import AGILISAURUS

pole = AGILISAURUS.reference_installation  # its davits on the reference pole
ends = [support.end(TM_1A_69) for support in pole.phases]
```

## Panels

```{openline:api} openline.structures.panels
```

## Members

```{openline:api} openline.structures.members
```

## Steel schedules

A tower can combine outlined panels, connected trusses and schedules of individual
angles. `Tower.schedules` returns the latter in part order. Each `Piece` has two working
points and a separate pair of cut faces. Use the working points for elevations and the
cut length for gross mass. A gap between working points can be bridged by a plate.
The drawing alone does not establish the joint connectivity for a structural analysis.

```python
from openline.catalog.structures.tower import PATAGOTITAN

pieces = {p.mark: p for part in PATAGOTITAN.schedules for p in part.pieces}
brace = pieces["BO001"]
cutback = brace.working_length - brace.cut
piers = [item.shape for item in PATAGOTITAN.details if item.name == "drilled pier"]
center_phase = [item for item in PATAGOTITAN.details if item.phase == "B"]
```

The {doc}`Patagotitan tower </structures/tower/patagotitan>` has 580 angles with
about 30,132 kg of gross steel. The 36.3 t design estimate also includes plates and bolts.

`Tower.details` gives additional geometry where available, including bolt grips,
plates, foundation cylinders and hardware sweeps. Large detail tables load on demand.
Several records can describe the same physical item. Use the schedules for angle
totals. The geometry alone does not establish load capacities.

```{openline:api} openline.structures.schedule
```

## Geometry

```{openline:api} openline.structures.geometry
```
