"""Forward current-wave propagation and modal phase delays."""

from collections.abc import Iterator
from typing import overload

from openline.electrical.matrices import Phases
from openline.records import Record
from openline.units import (
    CharacteristicAdmittance,
    Duration,
    Frequency,
    Length,
    PropagationConstant,
)

__all__ = ["Propagation", "PropagationMode", "PropagationSweep"]


class PropagationMode(Record):
    """One mode of the forward phase currents, keeping its index across a sweep."""

    constant: PropagationConstant
    r""":math:`\gamma`, an eigenvalue of :math:`\boldsymbol\Gamma`: attenuation
    :math:`\mathrm{Re}\,\gamma` and phase constant :math:`\mathrm{Im}\,\gamma` per unit length."""
    function: complex
    r""":math:`e^{-\ell\gamma}`, the eigenvalue of :math:`\mathbf H`."""
    characteristic_admittance: CharacteristicAdmittance
    r""":math:`\gamma\,\mathbf q^\mathsf H\mathbf q/\mathbf q^\mathsf H\mathbf Z_\phi\mathbf q` for
    the mode's phase currents :math:`\mathbf q`, which keeps its complex power
    (`Williams, Hayden and Marks 1997 <https://doi.org/10.6028/jres.102.029>`__)."""
    phase_delay: Duration
    r""":math:`\ell\,\mathrm{Im}\,\gamma/\omega`."""


class Propagation(Record):
    """Forward current waves over a length of a line at one frequency, from
    :func:`~openline.electrical.propagation`."""

    frequency: Frequency
    """Frequency."""
    length: Length
    r""":math:`\ell`, independent of the line's span."""
    function: Phases[complex]
    r""":math:`\mathbf H`, which carries forward phase currents over the length."""
    characteristic_admittance: Phases[CharacteristicAdmittance]
    r""":math:`\mathbf Y_c`, forward phase currents per forward phase voltage."""
    modes: tuple[PropagationMode, ...]
    """Modes in order of phase constant, or as tracked over a sweep."""


class PropagationSweep(Record):
    """Propagation at increasing frequencies, each mode keeping its index, from
    :func:`~openline.electrical.propagation_sweep`.

    Repeated modes have no identity of their own. The phase matrices stay defined, and a finer
    grid separates close modes.
    """

    samples: tuple[Propagation, ...]
    """Propagation at each frequency."""

    def minimum_delays(self, *, magnitude_cutoff: float = 1e-5) -> tuple[Duration, ...]:
        r"""Each mode's delay, with the phase of its attenuation removed.

        A mode's delay is taken at its first sample with :math:`|e^{-\ell\gamma}|` at most
        ``magnitude_cutoff``, or at the last sample. Bode phase reconstruction uses the whole
        sweep, magnitudes below the cutoff included. It takes three frequencies or more, and
        converges with magnitudes two decades or more either side of the delay's frequency;
        estimates near the sweep's ends depend on the magnitudes beyond them. The response is
        taken as minimum-phase once the delay is removed, which does not establish passivity.
        """
        from openline.electrical._propagation import minimum_delays

        return minimum_delays(self, magnitude_cutoff=magnitude_cutoff)

    @overload
    def __getitem__(self, index: int) -> Propagation: ...
    @overload
    def __getitem__(self, index: slice) -> tuple[Propagation, ...]: ...
    def __getitem__(self, index: int | slice) -> Propagation | tuple[Propagation, ...]:
        return self.samples[index]

    def __iter__(self) -> Iterator[Propagation]:
        return iter(self.samples)

    def __len__(self) -> int:
        return len(self.samples)
