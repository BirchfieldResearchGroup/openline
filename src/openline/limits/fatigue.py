"""Rainflow counting and cumulative fatigue from an ordered stress history."""

import math
from collections.abc import Iterable, Iterator
from itertools import pairwise

from openline import units as u
from openline.records import Record

from ._validation import fraction, positive

__all__ = ["Curve", "cycles", "damage"]


class Curve(Record):
    """Constant-slope stress-range curve through one specified life."""

    stress: u.Stress
    cycles: float
    slope: float

    def __post_init__(self) -> None:
        positive(u.Stress, self.stress)
        fraction(self.cycles)
        fraction(self.slope)


def _turning(history: Iterable[u.Stress]) -> Iterator[float]:
    last = None
    trend = 0.0
    for stress in history:
        if not isinstance(stress, u.Stress) or not math.isfinite(stress.si):
            raise ValueError("a stress history must contain finite stresses")
        value = stress.si
        if last is None:
            yield value
        elif value != last:
            if (value - last) * trend < 0:
                yield last
            trend = value - last
        last = value
    if last is None:
        raise ValueError("supply a stress history")
    if trend:
        yield last


def cycles(history: Iterable[u.Stress]) -> Iterator[tuple[u.Stress, float]]:
    """Yield stress ranges and counts. Open end ranges contribute half cycles."""
    points: list[float] = []
    for value in _turning(history):
        points.append(value)
        while len(points) >= 3:
            span = abs(points[-2] - points[-3])
            if abs(points[-1] - points[-2]) < span:
                break
            if len(points) == 3:
                yield u.Stress(span), 0.5
                del points[0]
            else:
                yield u.Stress(span), 1.0
                del points[-3:-1]
    for a, b in pairwise(points):
        yield u.Stress(abs(a - b)), 0.5


def damage(history: Iterable[u.Stress], *, curve: Curve) -> float:
    """Miner sum for one history. Apply any mean stress correction before counting."""
    return math.fsum(
        n * (stress.si / curve.stress.si) ** curve.slope / curve.cycles
        for stress, n in cycles(history)
    )
