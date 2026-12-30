# Structures

```{openline:api} openline.structures
```

## Supports

```{openline:api} openline.structures.supports
```

A structure holds each wire at a support. The line chooses what hangs there: a phase's
insulator string and the yoke that holds its bundle (`Phase`). `Support.end` is where a support
holds one conductor with a string, and `Support.held` each conductor of a bundle.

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

## Member schedules

```{openline:api} openline.structures.schedule
```

Poles, frames and towers expose the same `schedules`, `pieces`,
`components` and `connections`. The inventory can be a fixed `Inventory`
or a function of the structure and datum height. A height of `None`
requests the reference installation. Put schedules on the inventory
when the structure has no individually scheduled parts.

A piece has working points for layout and cut faces for fabrication.
`piece.working_length` measures between the points. `piece.cut` determines
the amount of stock. `Piece.tapered` uses the two end radii to calculate volume. `piece.centroid(station)` follows the installed section
at a distance from its working start, including any transverse offset.

## Sections

```{openline:api} openline.structures.sections
```

## Connections

```{openline:api} openline.structures.connections
```

A connection records who meets there. `joint.station(piece)` locates the
incidence along the member. `joint.offset(piece)` measures to the working
end or axis. `joint.eccentricity(piece)` measures to the installed centroid
at that station.

`structures.connectivity(tower)` groups pieces joined by a documented
connection or a shared part. It also identifies pieces with no joints,
open member ends and joints with no path to a piece. A through joint
connects the piece without closing either end. Crossing lines alone do
not connect. Connectivity describes the drawing and gives no indication
of load capacity.

```python
from openline import drawing, structures
from openline.catalog.structures.tower import PATAGOTITAN

graph = structures.connectivity(PATAGOTITAN)
print(len(graph.groups), len(graph.open_ends))
drawing.gaps(PATAGOTITAN).save("connections.svg")
```

For a spatial truss without a schedule, `structure.working_lines` gives the
bar marks and `connectivity` matches shared endpoints directly.
For a new schedule, `Inventory.at_ends(pieces)` joins coincident working
ends. Pass `terminals` to identify single ends at known mounting points.
Record through joints and offset connections explicitly.

## Components and attachments

`piece.frame` gives the section axes and centroid offset. Component
solids use structure coordinates.

```{openline:api} openline.structures.solids
```

```{openline:api} openline.structures.components
```

```{openline:api} openline.structures.attachments
```

Set `attachment=AtJoint("J4")` to locate a component at a joint, or
`attachment=OnMember("L2", u.m(3))` to place it three metres along L2.
Use `Between(a, b)` for a part spanning two such locations. A string
component with `attachment=Stay("J4")` links J4 to the suspended seat.
The support index identifies the mounting, and `wire` identifies a
particular wire in a bundle. Both indices start at zero.

Give each incidence its installed `welds`. A `Weld(start, end, throat=u.mm(6))`
runs between two points in structure coordinates. Use effective lengths
and throats from the fabrication detail.

`drilling.drill(inventory, pieces, clearance=u.mm(2))` cuts the marked
layers crossed by a shank axis and extends short grips to the outer faces.
`drilling.conflicts(tower)` also searches nearby plates, members and
reinforcement at other joints. Check head and nut clearance separately.

```{openline:api} openline.structures.drilling
```


## Geometry

```{openline:api} openline.structures.geometry
```
