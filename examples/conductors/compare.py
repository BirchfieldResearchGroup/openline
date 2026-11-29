"""Which Drake?

A code word can identify several constructions. Compare the standards and strands
sold under the name Drake.
"""

from openline import catalog
from openline.conductors import Conductor

designs = []
for conductor in catalog.named("drake", Conductor):
    for part, strand in conductor.parts:
        designs.append((conductor.title, part, type(strand).__name__, strand.count))

# Results: designs | Conductor | Part | Wire shape | Wire count
