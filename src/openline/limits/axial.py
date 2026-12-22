"""Compare axial demands with capacities specified for the installed parts."""

import math
from typing import Literal

from openline.mechanical.results import Response
from openline.records import Record
from openline.structures.schedule import AxialCapacity
from openline.units import Force

__all__ = ["Check", "Checks", "check"]


class Check(Record):
    """One demand and its specified limit. Utilization is absent without a matching limit."""

    member: str
    joint: str | None
    direction: Literal["tension", "compression"]
    demand: Force
    capacity: Force | None

    @property
    def utilization(self) -> float | None:
        """Demand divided by capacity, both magnitudes."""
        if self.capacity is None:
            return None
        if self.capacity.si == 0:
            return math.inf if self.demand.si else 0.0
        return self.demand / self.capacity


class Checks(Record):
    """Only specified axial limits. Other limit states remain outside this check."""

    response: Response
    members: tuple[Check, ...]
    connections: tuple[Check, ...]

    @property
    def missing(self) -> tuple[Check, ...]:
        """Demands for which no limit was supplied."""
        return tuple(c for c in (*self.members, *self.connections) if c.capacity is None)

    @property
    def governing(self) -> Check | None:
        """Highest known utilization. Inspect missing demands separately."""
        known = (c for c in (*self.members, *self.connections) if c.capacity is not None)
        return max(known, key=lambda c: c.utilization or 0.0, default=None)

    def member(self, mark: str) -> tuple[Check, ...]:
        """Checks of the member itself, one per loaded direction."""
        if mark not in self.response.structure.pieces:
            raise KeyError(mark)
        return tuple(c for c in self.members if c.member == mark)


def _check(mark: str, joint: str | None, force: Force, capacity: AxialCapacity | None) -> Check:
    limit = (
        None if capacity is None else (capacity.tension if force.si >= 0 else capacity.compression)
    )
    return Check(
        member=mark,
        joint=joint,
        direction="tension" if force.si >= 0 else "compression",
        demand=abs(force),
        capacity=limit,
    )


def check(response: Response) -> Checks:
    """Compare signed axial extremes and the force transferred by each incidence.

    Supply limits on the same design basis as the case. A through attachment
    carries the change of force across its station.
    """
    members: list[Check] = []
    connections: list[Check] = []
    tower = response.structure
    for result in response.members:
        values = [f.axial for s in result.segments for f in (s.first, s.last)]
        low, high = min(values), max(values)
        capacity = tower.pieces[result.mark].capacity
        if low.si < 0:
            members.append(_check(result.mark, None, low, capacity))
        if high.si > 0:
            members.append(_check(result.mark, None, high, capacity))
    for j, r in zip(tower.connections, response.connections, strict=True):
        for i, t in zip(j.members, r.transfers, strict=True):
            if t.axial.si:
                connections.append(_check(i.member, j.mark, t.axial, i.capacity))
    return Checks(response=response, members=tuple(members), connections=tuple(connections))
