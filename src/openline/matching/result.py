"""A fitted catalog line and its route length."""

from openline.lines import Line
from openline.records import Record
from openline.units import Length, km

__all__ = ["Match"]


class Match(Record):
    """A catalog line fitted to a line's equivalent circuit, from
    :func:`~openline.matching.matches`."""

    line: Line
    """The line."""
    length: Length
    """Given route length or the length fitted to the branch's electrical length and distance."""
    error: float
    """Largest relative difference in resistance, in reactance, and in shunt admittance."""
    circuit: str = ""
    """The fitted circuit's name from ``Line.circuit_names``. Defaults to the first circuit."""
    circuits: int = 1
    """Number of identical, electrically independent copies of the fitted circuit in parallel."""

    def __post_init__(self) -> None:
        if (
            isinstance(self.circuits, bool)
            or not isinstance(self.circuits, int)
            or self.circuits < 1
        ):
            raise ValueError("a match needs a positive integer circuit count")
        names = self.line.circuit_names
        if not names:
            raise ValueError("a match needs a line with a circuit")
        if self.circuit == "":
            object.__setattr__(self, "circuit", names[0])
        elif self.circuit not in names:
            raise ValueError(f"line has no circuit {self.circuit!r}")

    def __str__(self) -> str:
        """``Gargoyleosaurus at 15.16 m, circuit 1: 2 \u00d7 Drake, 795 kcmil, 26/7 (ASTM B232);
        TM-1A, 4 discs, 69 kV; Y2TT050S1800, 2 conductors, 457.2 mm apart, suspension; 38.03 km:
        1.5e+00``: the circuit fitted, named where the line names it or has more than one, its
        conductors, its strings and its yokes."""
        circuit = self.line.circuits[self.line.circuit_names.index(self.circuit)]
        where = f"{self.line.structure.title} at {self.line.height}"
        if len(self.line.circuits) > 1 or circuit.name is not None:
            where += f", circuit {self.circuit}"
        if self.circuits > 1:
            where += f", {self.circuits} circuits in parallel"
        phase = circuit.phases[0]
        held = dict.fromkeys(
            each.title for p in circuit.phases for each in (p.insulator, p.yoke) if each is not None
        )
        parts = [f"{phase.bundle.count} \u00d7 {phase.conductor.title}", *held]
        return f"{where}: {'; '.join(parts)}; {self.length.to(km):.4g} km: {self.error:.1e}"
