"""Propagation and characteristic admittance

Track the three current modes of an untransposed, unshielded 230 kV line over
100 km. Remove each mode's phase delay at the first magnitude at or below 1e-5,
or at the last sample.
"""

# %% Setup
import matplotlib.pyplot as plt
import numpy as np

from openline import electrical
from openline import units as u
from openline.catalog.conductors.astm.b232 import DRAKE
from openline.catalog.hardware.disc_string import TM_1A_230_12
from openline.catalog.structures.frame import TRICERATOPS
from openline.environment import Earth
from openline.lines import Circuit, Line, Strung

stringing = Strung(u.kn(28), u.celsius(15))
circuit = Circuit.uniform(
    DRAKE, TRICERATOPS.phases, stringing, insulator=TM_1A_230_12, voltage=u.kv(230)
)
line = Line(
    structure=TRICERATOPS,
    height=u.m(22),
    span=u.m(300),
    circuits=(circuit,),
    shields=(),
    earth=Earth(u.ohm_m(100), 10),
)

# %% Calculation
hertz = np.geomspace(1, 1e8, 121)
sweep = electrical.propagation_sweep(
    line, u.celsius(50), map(u.hz, hertz), u.km(100)
)
tracks = list(zip(*(sample.modes for sample in sweep), strict=True))

cutoff = 1e-5
stops = []
delays = []
for number, track in enumerate(tracks, 1):
    crossings = (i for i, mode in enumerate(track) if abs(mode.function) <= cutoff)
    stop = next(crossings, len(track) - 1)
    stops.append(stop)
    delays.append((number, sweep[stop].frequency, track[stop].phase_delay))

# Results: delays | Mode | Cutoff frequency | Phase delay

# %% Plot
plt.style.use("openline.gallery")
fig, (real, imag) = plt.subplots(
    1, 2, sharex=True, num="Modal characteristic admittance"
)
for number, track in enumerate(tracks, 1):
    yc = np.array([mode.characteristic_admittance.to(u.siemens) for mode in track])
    real.semilogx(hertz, 1000 * yc.real, label=f"Mode {number}")
    imag.semilogx(hertz, 1000 * yc.imag)
real.set(xlabel="Frequency (Hz)", ylabel="Real admittance (mS)")
imag.set(xlabel="Frequency (Hz)", ylabel="Imaginary admittance (mS)")
real.set_xlim(hertz[0], hertz[-1])
fig.legend(loc="outside upper center", ncols=3)

fig, (magnitude, phase, residual) = plt.subplots(
    3, sharex=True, figsize=(7.2, 6.6), num="Modal current propagation"
)
for number, (track, stop) in enumerate(zip(tracks, stops, strict=True), 1):
    visible = track[: stop + 1]
    f = hertz[: stop + 1]
    tau = np.array([mode.phase_delay.to(u.seconds) for mode in visible])
    magnitude.loglog(
        f, [abs(mode.function) for mode in visible], label=f"Mode {number}"
    )
    phase.semilogx(f, -360 * f * tau)
    residual.semilogx(f, 360 * f * (tau[-1] - tau), marker="o", markevery=[-1])

magnitude.set(ylabel="Magnitude |H|", ylim=(cutoff, 1.2))
phase.set_ylabel("Phase (°)")
residual.set(xlabel="Frequency (Hz)", ylabel="Residual phase (°)")
residual.set_xlim(hertz[0], hertz[-1])
fig.legend(loc="outside upper center", ncols=3)
plt.show()
