"""Resistance of one installed bolt and the layers it actually pierces."""

import math
from dataclasses import dataclass

from openline import units as u
from openline.materials import Material
from openline.records import Missing
from openline.structures._spatial import Array, unit, xyz
from openline.structures.connections import Hole
from openline.structures.schedule import Bolt

from ..results import Check, Inputs, Value
from ._connections import Joints
from ._equations import bearing, block_shear, bolt_interaction, bolt_stress_area


@dataclass(frozen=True)
class Layer:
    part: str
    thickness: float
    gap: float
    grade: type[Material] | None

    def resistance(
        self, bolt: Bolt, ultimate: u.Stress | None, shear: u.Stress | None
    ) -> tuple[tuple[str, u.Force | None], ...]:
        t, g = self.thickness, self.gap
        seat = block = None
        if self.grade:
            try:
                fu = self.grade.ultimate_strength
                if ultimate:
                    seat = (
                        bearing(bolt.diameter, thickness=u.m(t), plate=fu, bolt=ultimate)
                        if t
                        else u.n(0)
                    )
                block = (
                    block_shear(
                        shear=u.m2(2 * t * g),
                        tension=u.m2(t * g),
                        yield_strength=self.grade.yield_strength,
                        ultimate_strength=fu,
                    )
                    if t * g
                    else u.n(0)
                )
            except Missing:
                pass
        tear = u.n(2 * t * g * shear.si) if shear else None
        return (("Bearing", seat), ("Tear-out", tear), ("Block shear", block))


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


@dataclass(frozen=True)
class Installed:
    axis: Array
    bolt: Bolt
    shear: u.Force | None
    tension: u.Force | None
    capacity: tuple[tuple[str, str, u.Force | None], ...]
    gap: u.Length
    layers: int

    @classmethod
    def build(
        cls,
        bolt: Bolt,
        grade: type[Material] | None,
        holes: list[Hole],
        layers: list[Layer],
        design: Joints,
    ) -> "Installed":
        try:
            fu = grade.ultimate_strength if grade else None
        except Missing:
            fu = None
        spec = design.fastener
        shear = tension = None
        if spec:
            area = (
                bolt_stress_area(bolt.diameter, pitch=bolt.pitch)
                if bolt.pitch is not None
                else None
            )
            if isinstance(spec.shear, u.Force):
                shear = spec.shear
            elif isinstance(spec.shear, u.Stress) and area:
                shear = u.n(area.si * spec.shear.si)
            elif spec.shear_area:
                if spec.shear_area.si > math.pi * bolt.diameter.si**2 / 4 * (1 + 1e-12):
                    raise ValueError("effective shear area exceeds bolt area")
                if fu:
                    shear = u.n(0.62 * fu.si * spec.shear_area.si)
            proof = spec.proof or (fu * 0.6 if fu else None)
            if proof and area:
                tension = u.n(proof.si * area.si)
        capacity = tuple(
            (layer.part, rule, limit)
            for layer in layers
            for rule, limit in layer.resistance(bolt, fu, design.shear)
        )
        return cls(
            unit(xyz(bolt.end) - xyz(bolt.start)),
            bolt,
            shear,
            tension,
            capacity,
            u.m(_stack(bolt, holes)),
            len({h.part for h in holes}),
        )

    def checks(
        self, joint: str, case: str, mark: str, actions: Array, design: Joints
    ) -> list[Check]:
        shear, normal = map(u.n, actions)
        pry = design.fastener.prying if design.fastener else None
        tension = (
            normal + pry if isinstance(pry, u.Force) else normal * pry if pry is not None else None
        )
        data: Inputs = (
            ("Bolt", mark),
            ("Shear", shear),
            ("Normal", normal),
            ("Diameter", self.bolt.diameter),
            ("Layers", float(self.layers)),
        )
        if self.bolt.pitch is not None:
            data += (("Pitch", self.bolt.pitch),)
        if tension is not None:
            data += (("Tension", tension),)
        rows = []

        def add(
            rule: str,
            demand: Value | None,
            limit: Value | None,
            inputs: Inputs = data,
            reason: str = "Specify the installed material and design limit",
            clause: str = "Project drilled group",
        ) -> None:
            rows.append(
                Check(
                    kind="connection",
                    mark=joint,
                    case=case,
                    rule=rule,
                    clause=clause,
                    demand=demand,
                    resistance=limit,
                    inputs=inputs,
                    reason=reason if demand is None or limit is None else None,
                )
            )

        add("Bolt shear", shear, self.shear, clause="4.3.2")
        add(
            "Bolt tension",
            tension,
            self.tension,
            reason="Specify thread pitch, strength and prying",
            clause="4.3.3",
        )
        if self.shear and self.tension and tension is not None:
            ratio = bolt_interaction(
                shear=shear, tension=tension, shear_limit=self.shear, tension_limit=self.tension
            )
            add("Bolt interaction", ratio, 1.0, clause="4.3-2")
        if self.layers < 2:
            add("Mating part", None, None, reason="Shank must cross at least two assigned layers")
        else:
            add("Grip fit", self.gap, design.fit, reason="Specify bearing face tolerance")
        for part, rule, resistance in self.capacity:
            add(rule, shear, resistance, (*data, ("Part", part)))
        return rows
