"""Traceable design decisions for one solved response or a complete study."""

from __future__ import annotations

import math
from dataclasses import field
from enum import StrEnum
from functools import cached_property
from typing import Any, Literal

from openline import units as u
from openline.mechanical.loads import Load
from openline.mechanical.results import Forces, Response, Study
from openline.records import Record
from openline.structures import Tower
from openline.structures.supports import Support

__all__ = ["Check", "Checks", "Group", "Status"]

type Kind = Literal["case", "member", "connection", "foundation", "joint", "support", "clearance"]
type Value = u.Force | u.Moment | u.Length | u.Angle | u.Stress | u.ForcePerLength | float
type Inputs = tuple[tuple[str, u.Quantity[Any] | float | str], ...]


class Status(StrEnum):
    """Failures remain visible if a different check has missing inputs."""

    PASS = "pass"
    FAIL = "fail"
    MISSING = "missing"
    INAPPLICABLE = "inapplicable"


class Check(Record):
    """A single rule on one physical item in one case. Comparisons use magnitudes."""

    case: str
    kind: Kind
    mark: str
    rule: str
    clause: str
    demand: Value | None = None
    resistance: Value | None = None
    reason: str | None = None
    applicable: bool = True
    strict: bool = False
    """Require demand strictly below resistance, as for Euler stability."""
    station: u.Length | None = None
    side: Literal["before", "after"] | None = None
    forces: Forces | None = None
    """All six signed actions at this member cut."""
    load: Load | None = None
    """Simultaneous action at the checked joint or foundation datum."""
    inputs: Inputs = ()
    support: Support | None = None

    def __post_init__(self) -> None:
        if not all(x.strip() for x in (self.case, self.mark, self.rule, self.clause)):
            raise ValueError("a check needs a case, mark, rule and clause")
        if self.demand is None or self.resistance is None or not self.applicable:
            if not self.reason or not self.reason.strip():
                raise ValueError("state the reason for a missing or inapplicable check")
        elif (
            isinstance(self.demand, u.Quantity) or isinstance(self.resistance, u.Quantity)
        ) and type(self.demand) is not type(self.resistance):
            raise ValueError("compare quantities of the same dimension")
        for item in (self.demand, self.resistance):
            if item is not None:
                value = item.si if isinstance(item, u.Quantity) else item
                if not 0 <= value < math.inf:
                    raise ValueError("check magnitudes must be nonnegative and finite")

    @property
    def utilization(self) -> float | None:
        """Demand divided by resistance when both are known."""
        if not self.applicable or self.demand is None or self.resistance is None:
            return None
        p = self.demand.si if isinstance(self.demand, u.Quantity) else self.demand
        r = self.resistance.si if isinstance(self.resistance, u.Quantity) else self.resistance
        if r == 0:
            return math.inf if p else 0.0
        return p / r

    @property
    def status(self) -> Status:
        """Outcome for this rule alone."""
        if not self.applicable:
            return Status.INAPPLICABLE
        if (ratio := self.utilization) is None:
            return Status.MISSING
        return Status.FAIL if ratio > 1 or (self.strict and ratio == 1) else Status.PASS


class Group(Record):
    """A selection of checks. A known maximum does not imply complete coverage."""

    checks: tuple[Check, ...]

    @property
    def missing(self) -> tuple[Check, ...]:
        """Applicable checks lacking either demand or resistance."""
        return tuple(c for c in self.checks if c.status is Status.MISSING)

    @property
    def failed(self) -> tuple[Check, ...]:
        """Checks with demand exceeding resistance."""
        return tuple(c for c in self.checks if c.status is Status.FAIL)

    @property
    def governing(self) -> Check | None:
        """Largest evaluated ratio, including failures."""
        known = (c for c in self.checks if c.utilization is not None)
        return max(
            known, key=lambda c: (c.utilization or 0.0, c.status is Status.FAIL), default=None
        )

    @property
    def utilization(self) -> float | None:
        """Largest known ratio in the selection."""
        return None if (worst := self.governing) is None else worst.utilization

    @property
    def status(self) -> Status:
        """A failed check governs. Otherwise any missing required check blocks a pass."""
        states = {c.status for c in self.checks}
        for status in (Status.FAIL, Status.MISSING, Status.PASS):
            if status in states:
                return status
        return Status.INAPPLICABLE


class Checks(Group):
    """Engineering checks, including any unsolved cases in the requested study."""

    source: Response | Study
    basis: tuple[Record, ...] = ()
    """Design limits held fixed across rating trials, independent of the active rules."""
    _evaluated: tuple[Check, ...] | None = field(default=None, repr=False, compare=False)
    """Original rule results. A selection is useful for reporting, never for rating."""

    @property
    def structure(self) -> Tower[Any]:
        """Structure used in every case."""
        return self.source.structure

    @property
    def responses(self) -> tuple[Response, ...]:
        """Equilibrated responses only. Unsolved cases appear in missing."""
        return responses(self.source)

    @cached_property
    def _by_item(self) -> dict[tuple[Kind, str], list[Check]]:
        index: dict[tuple[Kind, str], list[Check]] = {}
        for item in self.checks:
            index.setdefault((item.kind, item.mark), []).append(item)
        return index

    @cached_property
    def _unsolved(self) -> tuple[Check, ...]:
        return tuple(c for c in self.checks if c.kind == "case")

    def _group(self, kind: Kind, mark: str) -> Group:
        return Group(checks=(*self._by_item.get((kind, mark), ()), *self._unsolved))

    def member(self, mark: str) -> Group:
        """Member rules and their governing cut."""
        if mark not in self.structure.pieces:
            raise KeyError(mark)
        return self._group("member", mark)

    def connection(self, mark: str) -> Group:
        """Rules for all transfers through this connection."""
        if not any(j.mark == mark for j in self.structure.connections):
            raise KeyError(mark)
        return self._group("connection", mark)

    def clearance(self, mark: str) -> Group:
        """Surface distance checks for a named pair of groups."""
        return self._group("clearance", mark)

    def joint(self, mark: str) -> Group:
        """Movement checks on a joint."""
        if not any(j.mark == mark for j in self.structure.connections):
            raise KeyError(mark)
        return self._group("joint", mark)

    def foundation(self, mark: str) -> Group:
        """Foundation rules for this supported joint."""
        if not any(
            j.mark == mark and (j.restraint or j.springs) for j in self.structure.connections
        ):
            raise KeyError(mark)
        return self._group("foundation", mark)

    def support(self, support: Support) -> Group:
        """Rules for one installed wire support."""
        if support not in self.structure.supports:
            raise KeyError(support)
        return Group(
            checks=tuple(c for c in self.checks if c.support == support or c.kind == "case")
        )


def responses(source: Response | Study) -> tuple[Response, ...]:
    return (source,) if isinstance(source, Response) else source.responses


def collect(source: Response | Study, checks: list[Check], *, basis: tuple[Record, ...]) -> Checks:
    if not isinstance(source, Response):
        for case in source.cases:
            if case.status != "solved":
                checks.append(
                    Check(
                        kind="case",
                        mark=case.name,
                        case=case.name,
                        rule="Equilibrium",
                        clause="Required case",
                        reason=case.reason or case.status,
                    )
                )
    rows = tuple(checks)
    return Checks(source=source, checks=rows, basis=basis, _evaluated=rows)
