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

brace = PATAGOTITAN.pieces["BO001"]
cutback = brace.working_length - brace.cut
piers = [item.shape for item in PATAGOTITAN.details if item.name == "drilled pier"]
center_phase = [item for item in PATAGOTITAN.details if item.phase == "B"]
```

The {doc}`Patagotitan tower </structures/tower/patagotitan>` has 580 angles with
about 30,132 kg of gross steel. The 36.3 t design estimate also includes plates and bolts.

`Tower.details` gives additional geometry where available, including bolt grips,
plates, foundation cylinders and hardware sweeps. Each detail points to its physical
`component`. A component can have several shapes, for instance a clamp body and
side plates. Count components by mark and angles by piece mark. `Solid` is the union
of `Prism`, `Cylinder`, `Bolt` and `Tube`. Large inventories load on first access.

```{openline:api} openline.structures.schedule
```

## Connections

`Tower.components` indexes physical components by mark. Each `Connection` names
the steel members, parts and bolts known to participate in a joint. Its incidences
distinguish a member's start, end and a point along a continuous member. A member
can cross another member without a joint.

```python
from openline.catalog.structures.tower import PATAGOTITAN

tower = PATAGOTITAN
joint = next(c for c in tower.connections if c.name == "leg splice")
plates = [tower.components[mark] for mark in joint.parts]
bolts = [tower.components[mark] for mark in joint.bolts]
members = [tower.pieces[end.member] for end in joint.members]
offsets = [joint.offset(member) for member in members]
```

Supply an `Inventory` when defining a tower with its own components and connections.
A connection's `bolt_groups` identify the participating parts and members where known.
A `Hole` records an individual bore when its diameter and endpoints are known. The
bolt grip alone does not specify a drilled hole. The connection inventory describes
physical relationships. An analysis also requires restraints, load cases and capacities.

Patagotitan has 680 physical connections with 4,600 bolt grips. Four waist struts
(`BO025` through `BO028`) have no documented attachments. Their steel remains in
the schedule. No holes are inferred from the grip axes.

See {doc}`geometry` for the difference between a tower drawing and an installation.

```{openline:api} openline.structures.connections
```

## Geometry

```{openline:api} openline.structures.geometry
```
