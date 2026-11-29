"""PSRC benchmark

Compare mutual impedance and capacitance with ATP for the PSRC 230 kV line at 60
Hz. Use the benchmark's diameter, mean heights, full Carson term, and
perfect-earth capacitance.
"""

# %% Setup
import numpy as np

from openline import units as u
from openline.electrical import series, shunt
from openline.environment import Earth
from openline.lines import Placed
from openline.structures.geometry import Point

# Table 4 gives heights in feet. Appendix B.7 gives mutual R, X, C.
heights = ((100.0, 73.0), (83.5, 56.5), (67.0, 40.0))
atp = (
    (0, 1, 1.32550570, 8.82314492, -0.0454680689),
    (0, 2, 1.33607442, 7.54892738, -0.0215476823),
    (1, 2, 1.34686707, 8.79786722, -0.0413213989),
)
length_m = u.mi(15).to(u.m)
radius = u.inch(1.216) / 2
earth = Earth(u.ohm_m(50), 1)
frequency = u.hz(60)
wires = []
for top, middle in heights:
    mean_height = u.ft(top - 2 / 3 * (top - middle))
    position = Point(u.m(0), u.m(0), mean_height)
    wires.append(Placed(radius, position))

# %% Calculation
potential = [
    [shunt.external(a, b).to(u.m_per_f).real for b in wires] for a in wires
]
capacitance_uf = np.linalg.inv(potential) * length_m * 1e6

errors = []
for i, j, ref_r, ref_x, ref_c in atp:
    a, b = wires[i], wires[j]
    air = series.external(a, b, frequency).to(u.ohm_per_m)
    ground = series.earth(a, b, frequency, earth).to(u.ohm_per_m)
    z = (air + ground) * length_m
    fractions = np.array(
        [z.real / ref_r, z.imag / ref_x, capacitance_uf[i, j] / ref_c]
    )
    r_error, x_error, c_error = 100 * (fractions - 1)
    pair = "ABC"[i] + "ABC"[j]
    errors.append((pair, r_error, x_error, c_error))

# Results: errors | Pair | R error (%) | X error (%) | C error (%)
