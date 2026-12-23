"""Local steel and live solids at a solved suspension position."""

from collections.abc import Iterable, Iterator
from dataclasses import replace
from itertools import pairwise

import numpy as np

from openline.mechanical.results import Response
from openline.records import Missing
from openline.structures._spatial import Array, xyz
from openline.structures.geometry import Point
from openline.structures.schedule import AtJoint, OnSupport, Owner, Prism
from openline.units import m

from ._model import Item
from ._placement import Placement


def _point(p: Array) -> Point:
    return Point(m(p[0]), m(p[1]), m(p[2]))


def _member(response: Response, item: Item) -> Iterator[Item]:
    """Translate the installed section along each chord of the solved centroid."""
    piece = response.structure.pieces[item.mark]
    solid = item.shape
    if not isinstance(solid, Prism):
        raise Missing(f"displaced clearance needs a prismatic section for {item.mark}")
    axis = piece._placement[0][0]
    origin = xyz(piece.centroid(m(0)))
    first = float((xyz(solid.first[0]) - origin) @ axis)
    last = float((xyz(solid.last[0]) - origin) @ axis)
    offsets = np.array([xyz(p) - origin - first * axis for p in solid.first])
    samples = [
        (float(x), xyz(q))
        for s in response.member(item.mark).segments
        for x, q in zip(np.linspace(s.start.si, s.end.si, len(s.points)), s.points, strict=True)
    ]
    for i, ((a, p), (b, q)) in enumerate(pairwise(samples)):
        if b - a < 1e-10:
            continue
        lo = first if not i else max(a, first)
        hi = last if i == len(samples) - 2 else min(b, last)
        if hi - lo < 1e-9:
            continue
        start = p + (q - p) * ((lo - a) / (b - a))
        end = p + (q - p) * ((hi - a) / (b - a))
        shape = Prism(
            tuple(_point(start + v) for v in offsets), tuple(_point(end + v) for v in offsets)
        )
        yield replace(item, shape=shape)


def moved(response: Response, items: Iterable[Item]) -> Iterator[Item]:
    tower = response.structure
    motions = {
        d.joint: np.array((d.across.si, d.along.si, d.up.si)) for d in response.displacements
    }
    joints = {k: j.mark for j in tower.connections for k in (*j.parts, *j.bolts)}
    for item in items:
        if item.mark in tower.pieces:
            yield from _member(response, item)
            continue
        c = tower.components[item.mark]
        delta = None
        if c.owner is Owner.TOWER:
            offsets = []
            for at in c.anchors:
                if isinstance(at, AtJoint):
                    offsets.append(motions[at.joint])
                else:
                    segment = next(
                        s
                        for s in response.member(at.member).segments
                        if s.start <= at.station <= s.end
                    )
                    t = (
                        (at.station.si - segment.start.si)
                        / (segment.end.si - segment.start.si)
                        * (len(segment.points) - 1)
                    )
                    n = min(int(t), len(segment.points) - 2)
                    p, q = segment.points[n : n + 2]
                    offsets.append(
                        xyz(p)
                        + (t - n) * (xyz(q) - xyz(p))
                        - xyz(tower.pieces[at.member].centroid(at.station))
                    )
            if offsets:
                delta = np.mean(offsets, axis=0)
            elif item.mark in joints:
                delta = motions[joints[item.mark]]
        elif c.support is not None:
            support = tower.supports[c.support]
            try:
                state = response.support(support)
            except KeyError as exc:
                raise Missing(f"no solved support for {item.mark}") from exc
            delta = xyz(state.position) - xyz(state.installed)
            if isinstance(c.attachment, OnSupport) and c.attachment.leg is not None:
                leg = c.attachment.leg
                f = c.attachment.fraction
                delta = (1 - f) * motions[support.joints[leg]] + f * delta
        if delta is None:
            raise Missing(f"no motion for {item.mark}")
        shift = Placement(m(delta[0]), m(delta[1]), m(delta[2]))
        yield replace(item, shape=shift.shape(item.shape))
