"""Local steel and live solids at a solved suspension position."""

from collections.abc import Iterable, Iterator
from dataclasses import replace
from itertools import pairwise

import numpy as np

from openline.mechanical.results import Response
from openline.records import Missing
from openline.structures._spatial import Array, xyz
from openline.structures.geometry import Point
from openline.structures.schedule import (
    AtJoint,
    Cylinder,
    OnSupport,
    Owner,
    Prism,
    Revolution,
    Stay,
)
from openline.units import m

from ._model import Item
from ._placement import Placement, transform
from ._structure import point


def _point(p: Array) -> Point:
    return Point(m(p[0]), m(p[1]), m(p[2]))


def _rotation(before: Array, after: Array) -> Array:
    """Shortest rotation of a pin-to-pin axis, with no imposed roll."""
    a = before / np.linalg.norm(before)
    b = after / np.linalg.norm(after)
    axis = np.cross(a, b)
    sine = np.linalg.norm(axis)
    if sine < 1e-12:
        if a @ b > 0:
            return np.eye(3)
        axis = np.cross(a, np.eye(3)[np.argmin(np.abs(a))])
        return 2 * np.outer(axis, axis) / (axis @ axis) - np.eye(3)
    x, y, z = axis / sine
    k = np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])
    result: Array = np.eye(3) + sine * k + (1 - a @ b) * (k @ k)
    return result


def _pose(item: Item, a: Point, b: Point, p: Point, q: Point, fraction: float) -> Item:
    old = xyz(b) - xyz(a)
    new = xyz(q) - xyz(p)
    if min(np.linalg.norm(old), np.linalg.norm(new)) < 1e-10:
        raise Missing(f"coincident pins on {item.mark}")
    rotation = _rotation(old, new)
    offset = xyz(p) + fraction * new - rotation @ (xyz(a) + fraction * old)

    def move(v: Point) -> Point:
        return _point(rotation @ xyz(v) + offset)

    return replace(item, shape=transform(item.shape, move))


def _stay(item: Item, a: Point, b: Point, p: Point, q: Point, end: int | None) -> Item:
    """Keep each end rigid and take up extension in the free barrel."""
    shape = item.shape
    length = a.distance(b)
    if isinstance(shape, Revolution) and shape.start == a and shape.end == b:
        delta = p.distance(q) - length
        profile = tuple((r, z if z.si <= length / 2 else z + m(delta)) for r, z in shape.profile)
        return replace(item, shape=replace(shape, start=p, end=q, profile=profile))
    if end is not None:
        return _pose(item, a, b, p, q, float(end))
    if isinstance(shape, Cylinder):
        if shape.start == a and shape.end == b:
            return replace(item, shape=replace(shape, start=p, end=q))
        if shape.start == b and shape.end == a:
            return replace(item, shape=replace(shape, start=q, end=p))
    raise Missing(f"no end assignment for {item.mark}")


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
        if item.mark not in tower.components:
            raise Missing(f"no attachment for {item.mark}")
        c = tower.components[item.mark]
        delta = None
        if c.owner in (Owner.TOWER, Owner.FOUNDATION):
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
            if isinstance(c.attachment, Stay):
                link = next((s for s in state.stays if s.mark == item.mark), None)
                if link is None:
                    raise Missing(f"no solved stay for {item.mark}")
                anchor = next(j.point for j in tower.connections if j.mark == c.attachment.joint)
                ends = c.attachment.ends or ()
                end = next((i for i, e in enumerate(ends) if item.shape == c.shapes[e.path]), None)
                yield _stay(item, state.installed, anchor, state.position, link.anchor, end)
                continue
            if isinstance(c.attachment, OnSupport) and c.attachment.leg is not None:
                leg = c.attachment.leg
                yield _pose(
                    item,
                    point(support.mounts[leg]),
                    point(support.pins[leg]),
                    state.mounts[leg],
                    state.pins[leg],
                    c.attachment.fraction,
                )
                continue
        if delta is None:
            raise Missing(f"no motion for {item.mark}")
        shift = Placement(m(delta[0]), m(delta[1]), m(delta[2]))
        yield replace(item, shape=shift.shape(item.shape))
