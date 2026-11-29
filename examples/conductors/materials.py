"""Inspect material assumptions

Compare the resistivity and density of Drake's aluminum and steel at 75 °C.
"""

from openline import electrical
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE

temperature = u.celsius(75)
materials = []
for part, strand in DRAKE.parts:
    metal = strand.material
    resistivity = electrical.resistivity(metal, temperature)
    materials.append((part, metal.name, resistivity, metal.density))

# Results: materials | Part | Material | Resistivity | Density
