<p align="center">
  <img src="https://raw.githubusercontent.com/BirchfieldResearchGroup/openline/main/docs/images/banner.webp" width="100%" alt="ACSR Bluebird to ASTM B232, its four layers of aluminum wires cut back one by one to its steel core">
</p>

# OpenLine

[![CI](https://img.shields.io/github/actions/workflow/status/BirchfieldResearchGroup/openline/ci.yml?branch=main&label=CI)](https://github.com/BirchfieldResearchGroup/openline/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/openline?label=PyPI)](https://pypi.org/project/openline/)
[![Python 3.12 to 3.14](https://img.shields.io/badge/python-3.12%20%7C%203.13%20%7C%203.14-blue)](https://pypi.org/project/openline/)
[![Documentation](https://img.shields.io/readthedocs/openline?label=docs)](https://openline.readthedocs.io)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](https://github.com/BirchfieldResearchGroup/openline/blob/main/LICENSE)

OpenLine is a Python library for modeling overhead transmission lines. It calculates line
impedance and admittance, conductor ampacity, sag, and tension, with a catalog of conductors,
structures and line hardware drawn from standards and manufacturer documents.

[Documentation](https://openline.readthedocs.io): examples, conductors, structures, hardware,
and API.

```bash
pip install openline
```

```python
from openline import electrical, mechanical, units as u
from openline.catalog.conductors.astm.b232 import DRAKE

resistance = electrical.resistance(DRAKE, u.celsius(75), u.hz(60))  # 0.08567 Ω/km
mass = mechanical.mass(DRAKE)  # 1.63 kg/m
```

| Module | Purpose |
| --- | --- |
| `catalog` | Shipped designs, exact references, lookup by type and name |
| `conductors`, `structures`, `hardware` | Construction rules, geometry and fittings |
| `lines` | Line assembly, circuits, shield wires and stringing conditions |
| `geometry` | Locate structural parts, installed hardware and sagging wires along a span |
| `drawing` | SVG and PNG diagrams, GLB scenes, STEP assemblies and DXF working lines |
| `matching` | Fit catalog lines to a branch equivalent |
| `electrical` | Line impedance and admittance, sequence values, wave propagation, and conductor resistance |
| `ratings` | Ampacity and conductor temperature, steady or transient, by IEEE Std 738-2023 |
| `mechanical` | Mass, strength, elasticity, expansion, sag, and tension |
| `limits` | NESC tension and clearance rules, and voltage checks for assembled lines |
| `materials` | Metal, wood and concrete properties, by class and grade |
| `environment` | Weather, sun and earth |
| `records` | Designs and records, and the `Missing` error |
| `units` | Typed quantities and scalar, complex, or matrix unit conversion |

See the [765 kV example](examples/lines/patagotitan.py) to inspect a tower's connections
and draw its installed span. SVG and GLB work with the base install. Install
`openline[drawing]` for PNG or `openline[step,dxf]` for both CAD formats.
The [geometry and drawing guide](docs/api/common/geometry.md) shows how to export
a structure, installed span or individual connection.

Calculations take a conductor's construction, its materials and its standard alone; the catalog
holds no reported values. The
[validation results](https://openline.readthedocs.io/en/latest/development/validation.html)
compare each calculation with what manufacturers and standards report.

## Author

[Luke Lowery](https://lukelowry.github.io/), PhD student in the
[Birchfield Research Group](https://birchfield.engr.tamu.edu/) at Texas A&M University ·
[Google Scholar](https://scholar.google.com/citations?user=CTynuRMAAAAJ&hl=en) ·
[ORCID](https://orcid.org/0009-0000-0029-3403)

Also by the author: [pyvectorfit](https://github.com/BirchfieldResearchGroup/pyvectorfit), vector
fitting for EMT line models.
