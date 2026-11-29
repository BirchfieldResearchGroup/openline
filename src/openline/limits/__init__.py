"""Published limits on conductor tension and ground clearance, by the code that sets them, and
the limits a line's own parts set (``voltage_violations``)."""

from openline.lines import Line
from openline.units import kv

from . import nesc

__all__ = ["nesc", "voltage_violations"]


def voltage_violations(line: Line) -> tuple[str, ...]:
    """Report circuit voltage mismatches with the selected class, structure and strings.

    Each occupied support circuit must list the selected equipment class when ratings
    are known. Strings must withstand the operating voltage. If only a class is given,
    it also sets the required string rating. Parts with unspecified ratings are skipped.
    """
    found: list[str] = []
    structure = line.structure
    for name, circuit in zip(line.circuit_names, line.circuits, strict=True):
        rating = circuit.voltage_class or circuit.voltage
        if rating is None:
            continue
        voltage = circuit.voltage or rating
        if voltage > rating:
            found.append(f"Circuit {name}'s {voltage} exceeds its {rating} equipment class")
        numbers = dict.fromkeys(s.circuit for phase in circuit.phases for s in phase.supports)
        for number in numbers:
            rated = structure.rated(number)
            if rated and rating not in rated:
                classes = ", ".join(format(each.to(kv), "g") for each in sorted(rated))
                location = f" circuit {number}" if number is not None and len(numbers) > 1 else ""
                found.append(
                    f"{structure.title}{location} is rated for {classes} kV, "
                    f"not circuit {name}'s {rating}"
                )
        strings = dict.fromkeys(p.insulator for p in circuit.phases if p.insulator is not None)
        for string in strings:
            if string.voltage is not None and string.voltage < voltage:
                found.append(
                    f"{string.title} is made for {string.voltage}, below circuit {name}'s {voltage}"
                )
    return tuple(found)
