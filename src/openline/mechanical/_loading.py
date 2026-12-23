"""Resolve source actions once, before assembling equilibrium equations."""

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from openline import units as u
from openline._installation import compatible, matches, mountings
from openline.hardware import Mounting
from openline.structures import Tower
from openline.structures._spatial import Array
from openline.structures.schedule import Owner

from ._errors import Unresolved
from ._mass import Seat, masses
from ._span import Spans, assemble
from ._weather import apply
from .loads import (
    Combination,
    Distributed,
    Equipment,
    Ice,
    Load,
    LoadCase,
    Movement,
    Pretension,
    SelfWeight,
    SpanLoad,
    Wind,
)
from .results import Issue


@dataclass
class Loading:
    joint: dict[str, Array]
    movement: dict[str, Array]
    line: dict[str, Array]
    strain: dict[str, float]
    concentrated: dict[str, dict[float, Array]] = field(default_factory=dict)
    spans: Spans | None = None
    omitted: frozenset[str] = frozenset()


def omitted(tower: Tower[Any], case: LoadCase | Combination) -> frozenset[str]:
    """Span accessories replace drawing stubs even for a released termination."""
    cases = case.cases if isinstance(case, Combination) else ((1.0, case),)
    selected: dict[int, Mounting] = {}
    for f, group in cases:
        for a in group.loads:
            if not f or not isinstance(a, SpanLoad):
                continue
            if a.line.structure != tower:
                raise ValueError("the span belongs to a different structure")
            for i, (unit, _) in mountings(a.line).items():
                if i in selected and not compatible(selected[i], unit):
                    raise Unresolved(
                        [
                            Issue(
                                support=unit.at,
                                reason="compatible string and yoke on adjacent spans",
                            )
                        ]
                    )
                selected[i] = unit
    if not selected:
        return frozenset()
    drawn = tower.mountings or tuple(Mounting(at=s) for s in tower.supports)
    missing = set()
    replacements: set[int] = set()
    for mark, c in tower.components.items():
        idx = c.support
        if idx is None or c.owner in (Owner.TOWER, Owner.FOUNDATION):
            continue
        if idx not in selected or not matches(c, drawn[idx], selected[idx]):
            missing.add(mark)
            if idx in selected and c.owner in (Owner.STRING, Owner.YOKE, Owner.SHIELD):
                replacements.add(idx)
    if replacements:
        raise Unresolved(
            [
                Issue(
                    support=tower.supports[idx],
                    reason="installed hardware schedule for the selected wire and mounting",
                )
                for idx in sorted(replacements)
            ]
        )
    return frozenset(missing)


def resolve(tower: Tower[Any], case: LoadCase | Combination) -> Loading:
    """Apply factors to actions and combine adjacent span pulls before resolving strings."""
    forces: dict[str, Array] = defaultdict(lambda: np.zeros(6))
    movement: dict[str, Array] = defaultdict(lambda: np.zeros(6))
    line: dict[str, Array] = defaultdict(lambda: np.zeros(3))
    strain: dict[str, float] = defaultdict(float)
    concentrated: dict[str, dict[float, Array]] = {}
    actions: list[tuple[float, SpanLoad]] = []
    equipment: dict[Seat, Array] = defaultdict(lambda: np.zeros(3))
    issues: list[Issue] = []
    materials = {p.mark: s.material for s in tower.schedules for p in s.pieces}
    joints = {j.mark: j for j in tower.connections}
    cases = case.cases if isinstance(case, Combination) else ((1.0, case),)
    loading = Loading(forces, movement, line, strain, concentrated, omitted=omitted(tower, case))
    ice = next((a for f, c in cases if f for a in c.loads if isinstance(a, Ice)), None)
    for factor, group in cases:
        if not factor:
            continue
        for load in group.loads:
            if isinstance(load, SelfWeight):
                try:
                    members, items, carried, suspended = masses(tower, loading.omitted)
                    for seat, total in suspended.items():
                        equipment[seat][2] -= factor * u.GRAVITY * total
                    for mark, rows in carried.items():
                        for station, mass in rows.items():
                            stations = concentrated.setdefault(mark, {})
                            stations.setdefault(station, np.zeros(3))[2] -= (
                                factor * mass * u.GRAVITY
                            )
                except Unresolved as error:
                    issues.extend(error.issues)
                    continue
                for mark, total in members.items():
                    line[mark][2] -= (
                        factor * u.GRAVITY * total / tower.pieces[mark].working_length.si
                    )
                for mark, total in items.items():
                    forces[mark][2] -= factor * u.GRAVITY * total
            elif isinstance(load, SpanLoad):
                actions.append((factor, load))
            elif isinstance(load, Equipment):
                if load.support not in tower.supports:
                    raise ValueError("equipment belongs to a different structure")
                equipment[load.support, None] += factor * np.array(
                    [load.across.si, load.along.si, load.up.si]
                )
            elif isinstance(load, Wind | Ice):
                issues.extend(apply(tower, loading, load, factor, ice, equipment))
            elif isinstance(load, Movement | Load):
                if load.joint not in joints:
                    raise ValueError(f"unknown joint {load.joint}")
                if isinstance(load, Load):
                    forces[load.joint] += factor * np.array(
                        [
                            load.across.si,
                            load.along.si,
                            load.up.si,
                            load.moment_across.si,
                            load.moment_along.si,
                            load.moment_up.si,
                        ]
                    )
                else:
                    prescribed = np.array(
                        [
                            load.across.si,
                            load.along.si,
                            load.up.si,
                            load.rotation_across.si,
                            load.rotation_along.si,
                            load.rotation_up.si,
                        ]
                    )
                    restraint = joints[load.joint].restraint
                    if not restraint or np.any(prescribed[~np.array(restraint.directions)]):
                        raise ValueError("prescribe movement only in restrained directions")
                    movement[load.joint] += factor * prescribed
            elif load.member not in materials:
                raise ValueError(f"unknown member {load.member}")
            elif isinstance(load, Pretension):
                area = tower.pieces[load.member].section.area
                strain[load.member] -= (
                    factor * load.force.si / (materials[load.member].modulus.si * area.si)
                )
            elif isinstance(load, Distributed):
                line[load.member] += factor * np.array([load.across.si, load.along.si, load.up.si])
            else:
                strain[load.member] += (
                    factor * materials[load.member].expansion.si * (load.final.si - load.initial.si)
                )
    try:
        loading.spans = assemble(tower, actions, equipment, forces)
    except Unresolved as error:
        issues.extend(error.issues)

    if issues:
        raise Unresolved(issues)
    return loading
