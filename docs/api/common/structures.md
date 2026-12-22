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

## Steel schedules

```{openline:api} openline.structures.schedule
```

A piece has working points for layout and cut faces for fabrication.
`piece.working_length` measures between the points. `piece.cut` determines
the steel quantity. `piece.centroid(station)` follows the installed section
at a distance from its working start, including any transverse offset.

## Sections

```{openline:api} openline.structures.sections
```

## Foundations

```{openline:api} openline.structures.foundations
```

## Connections

```{openline:api} openline.structures.connections
```

A connection records who meets there. `joint.station(piece)` locates the
incidence along the member. `joint.offset(piece)` measures to the working
end or axis. `joint.eccentricity(piece)` measures to the installed centroid
at that station. A rigid arm needs an explicit `rigid_offset=True` and, on
a through member, an explicit station.

A component in one joint transfers its weight at that joint by default.
Set `attachment=AtJoint("J4")` to identify a particular joint or
`attachment=OnMember("L2", u.m(3))` to apply the weight to the centroid
three metres along L2. These locations specify where the load enters the
steel. The wire support index on installed equipment identifies its place
in the line assembly.

## Suspension towers

```{openline:api} openline.structures.lattice
```

## Geometry

```{openline:api} openline.structures.geometry
```
