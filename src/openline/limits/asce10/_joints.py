"""Project checks for drilled assemblies with welded moment transfer.

One elastic pattern per incidence uses all bolts actually crossing that member.
Every shared bolt is checked for the sum of the magnitudes of the participating
demands. Check installed welds independently for the full and residual actions.
Reinforcement is checked
independently for the entire transfer without adding its strength to the bolts.
"""

import math
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np

from openline import units as u
from openline.mechanical.results import ConnectionResult, Response
from openline.records import Record
from openline.structures import Tower
from openline.structures._spatial import Array, unit, xyz
from openline.structures.connections import Connection, Hole
from openline.structures.schedule import Bolt, Prism, Revolution
from openline.structures.sections import Pipe

from .._validation import positive
from ..results import Check, Inputs
from ._equations import bearing, block_shear, bolt_stress_area
from ._pattern import Pattern, Row, ligament, pattern, weld_group
from ._pattern import rows as rupture_rows


class Joints(Record):
    """Project stresses on installed bolt groups, welds and reinforcement.

    The supplied tension and shear stresses apply to thread stress area.
    Use the scheduled effective weld runs and full penetration at tube ends.
    """

    shear: u.Stress
    tension: u.Stress
    bolt_ultimate: u.Stress
    plate_yield: u.Stress
    plate_ultimate: u.Stress
    weld: u.Stress
    bending: u.Stress
    diameter_ratio: float
    fit: u.Length
    """Maximum permitted gap or overlap between bearing faces."""
    prying: float

    def __post_init__(self) -> None:
        positive(
            u.Stress,
            self.shear,
            self.tension,
            self.bolt_ultimate,
            self.plate_yield,
            self.plate_ultimate,
            self.weld,
            self.bending,
        )
        positive(u.Length, self.fit)
        if (
            not 0 < self.diameter_ratio < math.inf
            or not 1 <= self.prying < math.inf
            or self.plate_ultimate < self.plate_yield
        ):
            raise ValueError("invalid plate strengths, tube slenderness or prying multiplier")


@dataclass(frozen=True)
class _Bolt:
    axis: Array
    shear: float
    tension: float
    bearing: float
    tear: float
    block: float
    part: str
    layers: int
    gap: float


@dataclass(frozen=True)
class _Path:
    group: Pattern
    welds: Array | None
    length: float
    tube: Revolution | None


def _stack(bolt: Bolt, holes: list[Hole]) -> float:
    axis = unit(xyz(bolt.end) - xyz(bolt.start))
    start = xyz(bolt.start)
    lengths = sorted(
        tuple(sorted(float((xyz(p) - start) @ axis) for p in (h.start, h.end))) for h in holes
    )
    cursor = 0.0
    error = 0.0
    for a, b in lengths:
        error = max(error, abs(a - cursor))
        cursor = max(cursor, b)
    return max(error, bolt.grip.si - cursor)


@dataclass
class Joint:
    mark: str
    origin: Array
    bolts: dict[str, _Bolt]
    paths: dict[str, _Path]
    blocks: list[tuple[str, Row, u.Force]]
    design: Joints

    @classmethod
    def build(
        cls,
        tower: Tower[Any],
        joint: Connection,
        d: Joints,
        drilled: Mapping[str, tuple[Hole, ...]],
    ) -> "Joint":
        holes: dict[str, list[Hole]] = defaultdict(list)
        flats: dict[str, list[tuple[Hole, float, float]]] = defaultdict(list)
        centers: dict[str, dict[str, Array]] = defaultdict(dict)
        for h in joint.holes:
            if h.bolt:
                holes[h.bolt].append(h)
                centers[h.part][h.bolt] = (xyz(h.start) + xyz(h.end)) / 2
        bolts = {}
        for name in joint.bolts:
            (bolt,) = (s for s in tower.components[name].shapes if isinstance(s, Bolt))
            diameter = bolt.diameter
            # Proposed coarse metric pitches, in mm.
            pitch = {
                12.0: 1.75,
                14: 2.0,
                16: 2.0,
                18: 2.5,
                20: 2.5,
                22: 2.5,
                24: 3.0,
                27: 3.0,
                30: 3.0,
            }.get(round(diameter.to(u.mm), 6))
            if pitch is None:
                raise ValueError(f"specify thread pitch for {name}")
            area = bolt_stress_area(diameter, pitch=u.mm(pitch)).si
            capacities = []
            for hole in holes[name]:
                part = hole.part
                shape = (
                    tower.pieces[part].solid
                    if part in tower.pieces
                    else tower.components[part].shapes[0]
                )
                gap, t = ligament(hole, shape, drilled[part])
                if isinstance(shape, Prism):
                    flats[part].append((hole, gap, t))
                seat = (
                    bearing(
                        diameter, thickness=u.m(t), plate=d.plate_ultimate, bolt=d.bolt_ultimate
                    ).si
                    if t
                    else 0.0
                )
                # Shortest single-bolt ligament, no credit for neighboring material.
                tear = 2 * t * gap * d.shear.si
                block = (
                    block_shear(
                        shear=u.m2(2 * t * gap),
                        tension=u.m2(t * gap),
                        yield_strength=d.plate_yield,
                        ultimate_strength=d.plate_ultimate,
                    ).si
                    if gap * t > 0
                    else 0.0
                )
                capacities.append((seat, tear, block, part))
            layers = len({h.part for h in holes[name]})
            seat, tear, block, part = min(
                capacities, key=lambda row: min(row[:3]), default=(0.0, 0.0, 0.0, "")
            )
            bolts[name] = _Bolt(
                unit(xyz(bolt.end) - xyz(bolt.start)),
                area * d.shear.si,
                area * d.tension.si,
                min((x[0] for x in capacities), default=0.0),
                min((x[1] for x in capacities), default=0.0),
                min((x[2] for x in capacities), default=0.0),
                part,
                layers,
                _stack(bolt, holes[name]),
            )
        origin = xyz(joint.point)
        paths = {}
        for incidence in joint.members:
            mark = incidence.member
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
                capacity = (
                    block_shear(
                        shear=u.m2(row.shear),
                        tension=u.m2(row.tension),
                        yield_strength=d.plate_yield,
                        ultimate_strength=d.plate_ultimate,
                    )
                    if row.shear > 0 and row.tension > 0
                    else u.n(0)
                )
                blocks.append((part, row, capacity))
        return cls(joint.mark, origin, bolts, paths, blocks, d)

    def assess(self, response: Response, actions: ConnectionResult) -> list[Check]:
        rows = []
        d = self.design
        case = response.case.name
        demands: dict[str, Array] = defaultdict(lambda: np.zeros(2))
        for transfer in actions.transfers:
            mark = transfer.member
            path = self.paths[mark]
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
            for key, f in zip(path.group.bolts, path.group.forces @ wrench, strict=True):
                axis = self.bolts[key].axis
                normal = f @ axis
                demands[key] += [np.linalg.norm(f - normal * axis), abs(normal) * d.prying]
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
                        inputs=(
                            *inputs,
                            ("Runs", float(len(path.welds) // 2)),
                            ("Effective length", u.m(path.length)),
                            ("Bolt count", float(len(path.group.bolts))),
                        ),
                    )
                )
            elif not path.group.bolts or not np.allclose(residual, 0, atol=1e-6):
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
        # Keep the governing bolt per rule at this joint. Every fastener participates in the search.
        worst: dict[str, Check] = {}

        def keep(row: Check) -> None:
            current = worst.get(row.rule)
            if current is None or (row.utilization or 0.0) > (current.utilization or 0.0):
                worst[row.rule] = row

        for part, block, strength in self.blocks:
            keep(
                Check(
                    case=case,
                    kind="connection",
                    mark=self.mark,
                    rule="Row rupture",
                    clause="Project straight shear path",
                    demand=u.n(sum(demands[key][0] for key in block.bolts)),
                    resistance=strength,
                    inputs=(
                        ("Part", part),
                        ("Bolts", ", ".join(block.bolts)),
                        ("Net shear", u.m2(block.shear)),
                        ("Net tension", u.m2(block.tension)),
                    ),
                )
            )
        for key, bolt in self.bolts.items():
            shear, tension = demands[key]
            data: Inputs = (
                ("Bolt", key),
                ("Part", bolt.part),
                ("Shear", u.n(shear)),
                ("Tension", u.n(tension)),
                ("Layers", float(bolt.layers)),
                ("Stack error", u.m(bolt.gap)),
            )
            checks = (
                ("Bolt interaction", math.hypot(shear / bolt.shear, tension / bolt.tension), 1.0),
                ("Grip fit", u.m(bolt.gap), d.fit),
                ("Bearing", u.n(shear), u.n(bolt.bearing)),
                ("Tear-out", u.n(shear), u.n(bolt.tear)),
                ("Block shear", u.n(shear), u.n(bolt.block)),
            )
            for rule, demand, capacity in checks:
                keep(
                    Check(
                        case=case,
                        kind="connection",
                        mark=self.mark,
                        rule=rule,
                        clause="Project drilled group",
                        demand=demand,
                        resistance=capacity,
                        inputs=data,
                    )
                )
            if bolt.layers < 2:
                rows.append(
                    Check(
                        case=case,
                        kind="connection",
                        mark=self.mark,
                        rule="Drilled layers",
                        clause="Fastener through at least two parts",
                        reason=f"Shank crosses {bolt.layers} assigned parts. See bolt inputs.",
                        inputs=data,
                    )
                )
        return [*rows, *worst.values()]
