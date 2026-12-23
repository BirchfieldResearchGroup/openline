"""Repeatable weather and release cases for adjacent spans."""

import math
from collections.abc import Iterable
from dataclasses import replace

from openline import units as u
from openline._installation import mountings
from openline.records import Record

from .loads import Action, Combination, Ice, LoadCase, SelfWeight, SpanLoad, Wind


class LineLoads(Record, kw_only=False):
    """Two neighboring span ends with independent stringing and bearing."""

    back: SpanLoad
    ahead: SpanLoad
    drag: float
    """Drag coefficient of the structure and its attached hardware."""

    def __post_init__(self) -> None:
        if self.back.line.structure != self.ahead.line.structure or not 0 < self.drag < math.inf:
            raise ValueError("give a common structure and positive tower drag")
        if any(s.wind or s.ice or s.released for s in (self.back, self.ahead)):
            raise ValueError("provide intact bare ends and apply weather to the case")

    def case(
        self,
        name: str,
        *,
        wind: Wind | None = None,
        ice: Ice | None = None,
        temperature: u.Temperature | None = None,
    ) -> LoadCase:
        """Apply weather to the wires and frame together, with one gravity action."""

        def loaded(s: SpanLoad) -> SpanLoad:
            return replace(s, temperature=temperature or s.temperature, wind=wind, ice=ice)

        actions: list[Action] = [SelfWeight(), loaded(self.back), loaded(self.ahead)]
        if wind:
            actions.append(replace(wind, drag=self.drag))
        if ice:
            actions.append(ice)
        return LoadCase(name=name, loads=tuple(actions))

    def releases(self) -> tuple[LoadCase, ...]:
        """Remove one full wire or bundle on one side at a time."""
        results = []
        for side, end, other in (("ahead", self.ahead, self.back), ("back", self.back, self.ahead)):
            active = {end.termination(p) for c in end.line.circuits for p in c.phases}
            active.update(s.support for s in end.line.shields)
            for _, (mount, label) in sorted(mountings(end.line).items()):
                if mount.at in active:
                    name = label or f"Shield {end.line.structure.shields.index(mount.at) + 1}"
                    results.append(
                        LoadCase(
                            name=f"{name} off {side}",
                            loads=(SelfWeight(), other, replace(end, released=(mount.at,))),
                        )
                    )
        return tuple(results)


class Factors(Record):
    """Project factors. Each equilibrated span reaction is factored as one action."""

    name: str
    gravity: float
    spans: float
    wind: float
    ice: float

    def __post_init__(self) -> None:
        if not self.name.strip() or not all(
            math.isfinite(x) and x >= 0 for x in (self.gravity, self.spans, self.wind, self.ice)
        ):
            raise ValueError("specify a name and finite nonnegative load factors")

    def apply(self, cases: Iterable[LoadCase]) -> tuple[Combination, ...]:
        results = []
        for case in cases:
            factors = []
            for i, action in enumerate(case.loads, 1):
                if isinstance(action, SelfWeight):
                    f = self.gravity
                elif isinstance(action, SpanLoad):
                    f = self.spans
                elif isinstance(action, Wind):
                    f = self.wind
                elif isinstance(action, Ice):
                    f = self.ice
                else:
                    raise ValueError("specify a combination for non-line actions")
                if f:
                    factors.append((f, LoadCase(name=f"{case.name} {i}", loads=(action,))))
            if not factors:
                raise ValueError("a combination needs a nonzero action")
            results.append(Combination(name=f"{self.name} {case.name}", cases=tuple(factors)))
        return tuple(results)
