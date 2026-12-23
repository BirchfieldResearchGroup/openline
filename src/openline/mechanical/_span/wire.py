"""Resolve a conductor's end action against a fixed remote termination."""

import math
from dataclasses import dataclass
from functools import cached_property

import numpy as np

from openline import units as u
from openline.conductors import Conductor
from openline.lines import Phase, Strung
from openline.records import Missing
from openline.structures._spatial import Array
from openline.structures.supports import Support

from .._catenary import Plane, _tension
from .._properties import weight
from ..loads import SpanLoad, WirePull


@dataclass(frozen=True)
class Span:
    action: SpanLoad
    support: Support
    conductor: Conductor
    strung: Strung
    count: int
    phase: Phase | None
    factor: float

    @property
    def sign(self) -> int:
        return 1 if self.action.end == "start" else -1

    @cached_property
    def fittings(self) -> Array:
        """Resolve the end share of each accessory once, outside the tangent iteration."""
        a = self.action
        places = (
            self.phase.spacers
            if self.phase
            else next(s.dampers for s in a.line.shields if s.support == self.support)
        )
        load = np.zeros(3)
        for at in places:
            part = at.fitting
            if part is None or part.mass is None:
                raise Missing(f"installed accessory mass at {at.station}")
            if (a.ice or a.wind) and part.area is None:
                raise Missing(f"installed accessory area at {at.station}")
            share = at.station.si / a.line.span.si
            if a.end == "start":
                share = 1 - share
            area = part.area.si if part.area else 0.0
            mass = part.mass.si
            if a.ice:
                mass += 2 * area * a.ice.thickness.si * a.ice.density.si
                area *= a.ice.area_factor
            load[2] -= share * mass * u.GRAVITY
            if a.wind:
                drag = share * a.wind.pressure.si * a.wind.drag * area
                load[0] += drag * math.sin(a.wind.direction.si)
                load[1] += drag * math.cos(a.wind.direction.si)
        return self.factor * load

    def force(self, motion: Array) -> Array:
        """Move only the near end. Retain the actual bare stringing chord for strain."""
        a = self.action
        initial = a.line.span.si
        bearing = a.bearing.si
        horizontal = initial
        dz = a.rise.si
        if np.any(motion):
            x = initial * math.sin(bearing) - self.sign * motion[0]
            y = initial * math.cos(bearing) - self.sign * motion[1]
            horizontal = math.hypot(x, y)
            if horizontal <= 1e-8:
                raise Missing("a displaced span needs distinct horizontal terminations")
            bearing = math.atan2(x, y)
            dz -= self.sign * motion[2]
        vertical = weight(self.conductor).si
        diameter = self.conductor.diameter.si
        across = 0.0
        if a.ice:
            t = a.ice.thickness.si
            vertical += math.pi * t * (diameter + t) * a.ice.density.si * u.GRAVITY
            diameter += 2 * t
        if a.wind:
            normal = math.sin(a.wind.direction.si - bearing)
            across = a.wind.pressure.si * a.wind.drag * diameter * normal * abs(normal)
        # Chord projections in the plane containing the chord and resultant load.
        load = math.hypot(vertical, across)
        v, w = vertical / load, across / load
        side = dz * w
        plane = Plane(math.hypot(horizontal, side), dz * v, load)
        h = _tension(self.conductor, a.line.span, self.strung, a.temperature, a.rise, plane)
        against = plane.pull(h, self.sign)
        forward = self.sign * h * horizontal / plane.span
        transverse = self.sign * h * side / plane.span
        lateral = transverse * v - against * w
        s, c = math.sin(bearing), math.cos(bearing)
        return self.fittings + (
            self.factor
            * self.count
            * np.array(
                [
                    forward * s + lateral * c,
                    forward * c - lateral * s,
                    transverse * w + against * v,
                ]
            )
        )

    def pull(self, motion: Array) -> WirePull:
        x, y, z = self.force(motion)
        return WirePull(support=self.support, across=u.n(x), along=u.n(y), up=u.n(z))


def spans(action: SpanLoad, factor: float) -> list[Span]:
    """One free catenary per installed support and loaded span end."""
    result = []
    for circuit in action.line.circuits:
        for phase in circuit.phases:
            support = action.termination(phase)
            if support not in action.released:
                result.append(
                    Span(
                        action,
                        support,
                        phase.conductor,
                        phase.strung,
                        phase.bundle.count,
                        phase,
                        factor,
                    )
                )
    for shield in action.line.shields:
        if shield.support not in action.released:
            result.append(
                Span(action, shield.support, shield.conductor, shield.strung, 1, None, factor)
            )
    return result


def pulls(action: SpanLoad) -> tuple[WirePull, ...]:
    return tuple(s.pull(np.zeros(3)) for s in spans(action, 1.0))
