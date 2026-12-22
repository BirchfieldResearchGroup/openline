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

## Sections

```{openline:api} openline.structures.sections
```

## Foundations

```{openline:api} openline.structures.foundations
```

## Connections

```{openline:api} openline.structures.connections
```

## Suspension towers

```{openline:api} openline.structures.lattice
```

## Geometry

```{openline:api} openline.structures.geometry
```
