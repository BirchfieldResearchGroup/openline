"""Resolve source actions once, before assembling equilibrium equations."""

import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

import numpy as np

from openline import units as u
from openline.conductors import Conductor
from openline.lines import Strung
from openline.records import Missing
from openline.structures import Tower
from openline.structures._spatial import Array, unit, xyz
from openline.structures.geometry import Point, TransversePoint
from openline.structures.schedule import Prism
from openline.structures.supports import Hold, Support

from ._catenary import _tension, tension
from ._properties import weight
from ._takeoff import takeoff
from .loads import (
    Combination,
    Distributed,
    Load,
    LoadCase,
    Movement,
    Pretension,
    SelfWeight,
    SpanLoad,
    Wind,
    WirePull,
)


def pulls(action: SpanLoad) -> tuple[WirePull, ...]:
    line = action.line

    def pull(s: Support, c: Conductor, strung: Strung, count: int) -> WirePull:
        vertical = weight(c).si
        across = 0.0
        diameter = c.diameter.si
        if action.ice:
            t = action.ice.thickness.si
            vertical += math.pi * t * (diameter + t) * action.ice.density.si * u.GRAVITY
            diameter += 2 * t
        if action.wind:
            wind = action.wind
            normal = math.sin(wind.direction.si)
            across = wind.pressure.si * wind.drag * diameter * normal * abs(normal)
        load = math.hypot(vertical, across)
        if action.ice or across:
            h = _tension(c, line.span, strung, action.temperature, load)
        else:
            h = tension(c, strung, line.span, action.temperature).si
        length = h / load * math.sinh(load * line.span.si / (2 * h))
        return WirePull(
            support=s,
            across=u.n(across * length * count),
            along=u.n(h * count * (1 if action.end == "start" else -1)),
            up=u.n(-vertical * length * count),
        )

    result = []
    for circuit in line.circuits:
        for phase in circuit.phases:
            if len(phase.supports) != 1:
                raise Missing("a multi-support phase needs an explicit span termination")
            result.append(
                pull(phase.supports[0], phase.conductor, phase.strung, phase.bundle.count)
            )
    result.extend(pull(s.support, s.conductor, s.strung, 1) for s in line.shields)
    return tuple(result)


def _point(p: Point | TransversePoint) -> Array:
    if not isinstance(p, Point):
        raise Missing("span loading needs three-dimensional support coordinates")
    return xyz(p)


def _transfer(tower: Tower[Any], support: Support, force: Array) -> list[tuple[str, Array]]:
    if not support.joints:
        raise Missing(f"{support} needs explicit mounting joints")
    joints = {j.mark: j for j in tower.connections}
    mounts = [_point(p) for p in support.mounts or (support.point,)]
    for mark, mount in zip(support.joints, mounts, strict=True):
        if mark not in joints or np.linalg.norm(xyz(joints[mark].point) - mount) > 1e-8:
            raise Missing(f"{mark} needs a coincident mounting joint")
    if support.hold is Hold.CLAMP:
        return [(support.joints[0], force)]
    if support.hangs:
        if np.linalg.norm(force[:2]) > 1e-7 or force[2] > 0:
            raise Missing("unbalanced pull requires a displaced suspension string")
        return [(support.joints[0], force)]
    if not support.mounts:
        raise Missing(f"{support.hold} needs a defined force transfer")
    pins = [_point(p) for p in support.pins]
    center = _point(support.point)
    directions = [unit(b - a) for a, b in zip(mounts, pins, strict=True)]
    # A fixed set of taut legs must equilibrate the bundle in both force and
    # moment. An unbalanced pull needs a displaced assembly.
    matrix = np.column_stack(
        [np.r_[d, np.cross(p - center, d)] for p, d in zip(pins, directions, strict=True)]
    )
    applied = np.r_[force, np.zeros(3)]
    forces, _, rank, _ = np.linalg.lstsq(matrix, applied, rcond=None)
    if (
        rank != len(pins)
        or min(forces) < -1e-7
        or not np.allclose(matrix @ forces, applied, atol=1e-7, rtol=1e-9)
    ):
        raise Missing("span pulls cannot be balanced by the installed string geometry")
    return [(mark, f * d) for mark, f, d in zip(support.joints, forces, directions, strict=True)]


@dataclass
class Loading:
    joint: dict[str, Array]
    movement: dict[str, Array]
    line: dict[str, Array]
    strain: dict[str, float]


def masses(tower: Tower[Any]) -> tuple[dict[str, float], dict[str, float]]:
    """Member masses and concentrated masses assigned to exactly one joint."""
    attached: dict[str, list[str]] = defaultdict(list)
    for joint in tower.connections:
        for mark in (*joint.parts, *joint.bolts):
            attached[mark].append(joint.mark)
    members = {}
    joints: dict[str, float] = defaultdict(float)
    quantities = takeoff(tower)
    _ = quantities.mass
    for item in quantities.items:
        assert item.mass is not None
        if item.mark in tower.pieces:
            members[item.mark] = item.mass.si
        elif len(attached[item.mark]) == 1:
            joints[attached[item.mark][0]] += item.mass.si
        else:
            raise Missing(f"{item.mark} needs a unique mass attachment")
    return members, joints


def resolve(tower: Tower[Any], case: LoadCase | Combination) -> Loading:
    """Apply factors to actions and combine adjacent span pulls before resolving strings."""
    forces: dict[str, Array] = defaultdict(lambda: np.zeros(6))
    movement: dict[str, Array] = defaultdict(lambda: np.zeros(6))
    line: dict[str, Array] = defaultdict(lambda: np.zeros(3))
    strain: dict[str, float] = defaultdict(float)
    wires: dict[Support, Array] = defaultdict(lambda: np.zeros(3))
    materials = {p.mark: s.material for s in tower.schedules for p in s.pieces}
    joints = {j.mark: j for j in tower.connections}
    cases = case.cases if isinstance(case, Combination) else ((1.0, case),)
    for factor, group in cases:
        if not factor:
            continue
        for load in group.loads:
            if isinstance(load, SelfWeight):
                members, items = masses(tower)
                for mark, total in members.items():
                    line[mark][2] -= (
                        factor * u.GRAVITY * total / tower.pieces[mark].working_length.si
                    )
                for mark, total in items.items():
                    forces[mark][2] -= factor * u.GRAVITY * total
            elif isinstance(load, SpanLoad):
                if load.line.structure != tower:
                    raise ValueError("the span belongs to a different structure")
                for pull in load.pulls:
                    wires[pull.support] += factor * np.array(
                        [pull.across.si, pull.along.si, pull.up.si]
                    )
            elif isinstance(load, Wind):
                if tower.components:
                    raise Missing("wind on additional components needs explicit exposed areas")
                flow = np.array([math.sin(load.direction.si), math.cos(load.direction.si), 0.0])
                for p in tower.pieces.values():
                    axis = p._placement[0][0]
                    normal = flow - (flow @ axis) * axis
                    speed_ratio = float(np.linalg.norm(normal))
                    if speed_ratio < 1e-12:
                        continue
                    width_axis = np.cross(axis, normal) / speed_ratio
                    width = (
                        np.ptp([xyz(x) @ width_axis for x in p.solid.first])
                        if isinstance(p.solid, Prism)
                        else 2 * p.solid.profile[1][0].si
                    )
                    line[p.mark] += (
                        factor * load.pressure.si * load.drag * width * speed_ratio * normal
                    )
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
    for support, force in wires.items():
        for mark, resultant in _transfer(tower, support, force):
            forces[mark][:3] += resultant
    return Loading(forces, movement, line, strain)
