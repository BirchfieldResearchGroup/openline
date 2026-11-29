"""Find frames by nominal voltage

List the catalog frames rated for 230 kV and their materials.
"""

from openline import catalog
from openline import units as u
from openline.structures import Frame

voltage = u.kv(230)
frames = [
    (frame.title, frame.material.name)
    for frame in catalog.of(Frame)
    if voltage in frame.voltages
]

# Results: frames | Frame | Material
