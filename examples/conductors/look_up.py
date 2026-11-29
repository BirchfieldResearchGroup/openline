"""Inspect a conductor

Read Drake's catalog name, outside diameter, and mass per unit length.
"""

from openline import mechanical
from openline.catalog.conductors.astm.b232 import DRAKE

conductor = DRAKE.title
diameter = DRAKE.diameter
mass_per_length = mechanical.mass(DRAKE)

# Results: conductor, diameter, mass_per_length
