"""Project checks for drilled assemblies with welded moment transfer.

One elastic pattern per incidence uses all bolts actually crossing that member.
Every shared bolt is checked for the sum of the magnitudes of the participating
demands. Check installed welds independently for the full and residual actions.
Check reinforcement for the entire transfer without credit for bolt strength.
"""

import math
from collections import defaultdict
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

import numpy as np

from openline import units as u
from openline.materials import Material
from openline.mechanical.results import ConnectionResult, Response
from openline.records import Missing
from openline.structures import Tower
from openline.structures._spatial import Array, unit, xyz
from openline.structures.connections import Connection, Hole
from openline.structures.drilling import intervals
from openline.structures.schedule import Bolt, Prism, Revolution, Solid
from openline.structures.sections import Pipe

from ..results import Check, Inputs
from . import _connections
from ._connections import Joints, TransferLimit
from ._equations import block_shear
from ._fasteners import Installed, Layer
from ._pattern import Pattern, Row, ligament, pattern, weld_group
from ._pattern import rows as rupture_rows


@dataclass(frozen=True)
class _Path:
    group: Pattern
    welds: Array | None
    length: float
    tube: Revolution | None


@dataclass
class Joint:
    mark: str
    origin: Array
    bolts: dict[str, Installed]
    paths: dict[str, _Path]
    blocks: list[tuple[str, Row, u.Force | None]]
    design: Joints
    joint: Connection
    grades: Mapping[str, type[Material]]
    details: Mapping[tuple[str, str], _connections.Connection | TransferLimit]

    @classmethod
    def build(
        cls,
        tower: Tower[Any],
        joint: Connection,
        d: Joints,
        grades: Mapping[str, type[Material]],
        details: Mapping[tuple[str, str], _connections.Connection | TransferLimit],
        drilled: Mapping[str, tuple[Hole, ...]],
    ) -> "Joint":
        holes: dict[str, list[Hole]] = defaultdict(list)
        flats: dict[str, list[tuple[Hole, float, float]]] = defaultdict(list)
        centers: dict[str, dict[str, Array]] = defaultdict(dict)
        for h in joint.holes:
            if h.bolt:
                holes[h.bolt].append(h)
                centers[h.part][h.bolt] = (xyz(h.start) + xyz(h.end)) / 2
        # A whole-attachment resistance replaces its detailed load path.
        # A shared bolt or plate must be assessed under the complete group.
        covered = {
            i.member
            for i in joint.members
            if isinstance(details.get((joint.mark, i.member)), TransferLimit)
        }
        excluded = {key for mark in covered for key in centers[mark]}
        for mark, group in centers.items():
            if not excluded.isdisjoint(group) and (
                (mark in tower.pieces and mark not in covered) or not excluded.issuperset(group)
            ):
                raise ValueError(f"partial transfer limit on shared part {mark} at {joint.mark}")
        bolts = {}
        for name in joint.bolts:
            if name in excluded:
                continue
            (bolt,) = (s for s in tower.components[name].shapes if isinstance(s, Bolt))
            layers = []
            for hole in holes[name]:
                part = hole.part
                shape: Solid
                if part in tower.pieces:
                    shape = tower.pieces[part].solid
                else:
                    shapes = tower.components[part].shapes
                    if len(shapes) == 1:
                        shape = shapes[0]
                    else:
                        center = (xyz(hole.start) + xyz(hole.end)) / 2
                        station = float(
                            (center - xyz(bolt.start)) @ unit(xyz(bolt.end) - xyz(bolt.start))
                        )
                        matches = [
                            s
                            for s in shapes
                            if any(a <= station <= b for a, b in intervals(s, bolt))
                        ]
                        if len(matches) != 1:
                            raise ValueError(f"ambiguous drilled layer on {part}")
                        shape = matches[0]
                gap, t = ligament(hole, shape, drilled[part])
                if isinstance(shape, Prism):
                    flats[part].append((hole, gap, t))
                layers.append(Layer(part, t, gap, grades.get(part)))
            bolts[name] = Installed.build(
                bolt, tower.components[name].material, holes[name], layers, d
            )
        origin = xyz(joint.point)
        paths = {}
        for incidence in joint.members:
            mark = incidence.member
            if mark in covered:
                continue
            tube: Revolution | None = None
            if incidence.reinforcement:
                (solid,) = tower.components[incidence.reinforcement].shapes
                if not isinstance(solid, Revolution) or not isinstance(solid.section, Pipe):
                    raise ValueError("reinforcement requires a circular pipe")
                tube = solid
            paths[mark] = _Path(
                pattern(origin, centers[mark]),
                weld_group(origin, incidence.welds) if incidence.welds else None,
                sum(w.start.distance(w.end) for w in incidence.welds),
                tube,
            )
        blocks = []
        for part, layer in flats.items():
            for row in rupture_rows(layer):
                grade = grades.get(part)
                capacity = None
                if grade:
                    with suppress(Missing):
                        capacity = (
                            block_shear(
                                shear=u.m2(row.shear),
                                tension=u.m2(row.tension),
                                yield_strength=grade.yield_strength,
                                ultimate_strength=grade.ultimate_strength,
                            )
                            if row.shear > 0 and row.tension > 0
                            else u.n(0)
                        )
                blocks.append((part, row, capacity))
        return cls(joint.mark, origin, bolts, paths, blocks, d, joint, grades, details)

    def assess(
        self, response: Response, actions: ConnectionResult, redundant: set[str]
    ) -> list[Check]:
        rows = []
        d = self.design
        case = response.case.name
        demands: dict[str, Array] = defaultdict(lambda: np.zeros(2))
        for transfer in actions.transfers:
            mark = transfer.member
            load = transfer.load
            wrench = np.array(
                [
                    load.across.si,
                    load.along.si,
                    load.up.si,
                    load.moment_across.si,
                    load.moment_along.si,
                    load.moment_up.si,
                ]
            )
            inputs: Inputs = (("Member", mark),)
            detail = self.details.get((self.mark, mark))
            if detail is not None:
                rows.extend(
                    _connections.assess(response, self.joint, transfer, self.grades[mark], detail)
                )
                if isinstance(detail, TransferLimit):
                    continue
            path = self.paths[mark]
            forces = path.group.forces @ wrench
            for key, f in zip(path.group.bolts, forces, strict=True):
                axis = self.bolts[key].axis
                normal = float(f @ axis)
                shear = float(np.linalg.norm(f - normal * axis))
                opening = abs(normal)
                if detail:
                    if detail.opening is not None:
                        opening = normal if detail.opening == "forward" else -normal
                    if normal and (detail.opening is None or opening < 0):
                        rows.append(
                            Check(
                                kind="connection",
                                case=case,
                                mark=self.mark,
                                rule="Contact",
                                clause="4",
                                load=load,
                                inputs=(*inputs, ("Bolt", key)),
                                reason="Verify contact and opening direction",
                            )
                        )
                    rows.extend(
                        _connections.distances(
                            response,
                            self.joint,
                            transfer,
                            self.grades[mark],
                            detail,
                            key,
                            u.n(shear),
                            mark in redundant,
                        )
                    )
                demands[key] += [shear, max(0.0, opening)]
            residual = path.group.residual @ wrench
            if path.welds is not None:
                tractions = path.welds @ np.column_stack((wrench, residual))
                stress = float(np.linalg.norm(tractions, axis=1).max())
                rows.append(
                    Check(
                        case=case,
                        kind="connection",
                        mark=self.mark,
                        load=load,
                        rule="Weld group",
                        clause="Elastic line group",
                        demand=u.Stress(stress),
                        resistance=d.weld,
                        reason=None if d.weld else "Specify weld resistance",
                        inputs=(
                            *inputs,
                            ("Runs", float(len(path.welds) // 2)),
                            ("Effective length", u.m(path.length)),
                            ("Bolt count", float(len(path.group.bolts))),
                        ),
                    )
                )
            elif np.any(wrench) and (
                not path.group.bolts or not np.allclose(residual, 0, atol=1e-6)
            ):
                rows.append(
                    Check(
                        case=case,
                        kind="connection",
                        mark=self.mark,
                        load=load,
                        rule="Transfer equilibrium",
                        clause="Bolt and weld group",
                        reason="No weld group for the unresolved transfer",
                        inputs=inputs,
                    )
                )
            if path.tube:
                if (
                    d.shear is None
                    or d.bending is None
                    or d.weld is None
                    or d.diameter_ratio is None
                ):
                    rows.append(
                        Check(
                            case=case,
                            kind="connection",
                            mark=self.mark,
                            rule="Tube section",
                            clause="Project reinforced transfer",
                            load=load,
                            inputs=inputs,
                            reason="Specify tube and weld resistance",
                        )
                    )
                    continue
                tube = path.tube
                pipe = tube.section
                assert isinstance(pipe, Pipe)
                radius = pipe.diameter.si / 2
                length = tube.start.distance(tube.end)
                force = float(np.linalg.norm(wrench[:3]))
                moment = max(
                    float(np.linalg.norm(wrench[3:] + np.cross(self.origin - p, wrench[:3])))
                    for p in (self.origin, xyz(tube.start), xyz(tube.end))
                )
                wall = force / (0.5 * pipe.area.si * d.shear.si) + moment / (
                    pipe.moduli[0].si * d.bending.si
                )
                throat = pipe.thickness.si
                development = (force + 2 * moment / radius) / (
                    math.tau * radius * throat * d.weld.si
                )
                for rule, ratio in (
                    ("Tube section", wall),
                    ("Tube development", development),
                    ("Tube local slenderness", 2 * radius / pipe.thickness.si / d.diameter_ratio),
                ):
                    rows.append(
                        Check(
                            case=case,
                            kind="connection",
                            mark=self.mark,
                            load=load,
                            rule=rule,
                            clause="Project reinforced transfer",
                            demand=ratio,
                            resistance=1.0,
                            inputs=(
                                *inputs,
                                ("Diameter", pipe.diameter),
                                ("Wall", pipe.thickness),
                                ("Length", u.m(length)),
                                ("Face moment", u.n_m(moment)),
                            ),
                        )
                    )
        for part, block, strength in self.blocks:
            rows.append(
                Check(
                    case=case,
                    kind="connection",
                    mark=self.mark,
                    rule="Row rupture",
                    clause="Project straight shear path",
                    demand=u.n(sum(demands[key][0] for key in block.bolts)),
                    resistance=strength,
                    reason=None if strength is not None else "Specify drilled part strength",
                    inputs=(
                        ("Part", part),
                        ("Bolts", ", ".join(block.bolts)),
                        ("Net shear", u.m2(block.shear)),
                        ("Net tension", u.m2(block.tension)),
                    ),
                )
            )
        for key, bolt in self.bolts.items():
            rows.extend(bolt.checks(self.mark, case, key, demands[key], d))
        return rows
