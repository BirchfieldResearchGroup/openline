"""Installed and displaced separation of specified phase hardware from tower steel."""

import math
from typing import Any

import numpy as np

from openline.hardware import Ring
from openline.materials import Steel
from openline.mechanical.results import Response
from openline.records import Missing, Record
from openline.structures import Tower
from openline.structures._spatial import Array, xyz
from openline.structures.geometry import Point
from openline.structures.schedule import Bolt, Cylinder, Owner, Prism, Revolution, Tube
from openline.units import Length, m, mm

from ._model import Item, Segment


class Strike(Record):
    """Where a phase comes closest to the tower steel."""

    phase: str
    """Phase label on the tower drawing."""
    gap: Length
    """Minimum separation of the two solids."""
    live: str
    """Mark of the line-end component."""
    steel: str
    """Mark of the permanent steel item."""
    live_point: Point
    """Closest point on the live component."""
    steel_point: Point
    """Closest point on the tower steel."""


def _bounds(item: Item, directions: Array) -> tuple[Array, Array]:
    """Enclose the whole solid between pairs of parallel supporting planes."""
    shape = item.shape
    if isinstance(shape, Prism):
        points = np.array([xyz(p) for p in (*shape.first, *shape.last)]) @ directions
        return points.min(axis=0), points.max(axis=0)
    if isinstance(shape, Tube):
        path = np.array([xyz(p) for p in shape.path]) @ directions
        radii = np.array([[r.si] for r in shape.radii])
        return (path - radii).min(axis=0), (path + radii).max(axis=0)
    if isinstance(shape, Point | Segment):
        raise Missing(f"{item.mark} has no solid")
    a, b = xyz(shape.start) @ directions, xyz(shape.end) @ directions
    if isinstance(shape, Revolution):
        # Each profile vertex sweeps a circle. Extrema occur on a vertex circle.
        tilt = (b - a) / shape.start.distance(shape.end)
        radial = np.sqrt(np.maximum(0, 1 - tilt**2))
        profile = np.array([(r.si, z.si) for r, z in shape.profile])
        centers = a + profile[:, 1:] * tilt
        limits = profile[:, :1] * radial
        return (centers - limits).min(axis=0), (centers + limits).max(axis=0)
    r = shape.radius.si if isinstance(shape, Cylinder) else shape.diameter.si / 2
    return np.minimum(a, b) - r, np.maximum(a, b) + r


def _directions() -> Array:
    # Diagonal axes separate long sloping braces from the openings they surround.
    # Projections only prune pairs, every candidate is measured on its CAD surfaces.
    theta = np.arange(32) * math.pi / 32
    axes = np.stack((np.cos(theta), np.sin(theta), np.zeros_like(theta)))
    return np.hstack([np.roll(axes, i, axis=0) for i in range(3)])


def _separation(tube: Tube, solid: Prism | Bolt | Cylinder) -> float:
    """Bound each swept interval along its separation from the opposing axis."""
    path = np.array([xyz(p) for p in tube.path])
    radii = np.array([r.si for r in tube.radii])
    if tube.closed:
        path = np.vstack((path, path[0]))
        radii = np.append(radii, radii[0])
    if isinstance(solid, Prism):
        corners = np.array([xyz(p) for p in (*solid.first, *solid.last)])
        base = corners[: len(solid.first)].mean(axis=0)
        axis = corners[len(solid.first)] - corners[0]
        radius = 0.0
    else:
        corners = np.array([xyz(solid.start), xyz(solid.end)])
        base = corners[0]
        axis = corners[1] - base
        radius = solid.radius.si if isinstance(solid, Cylinder) else solid.diameter.si / 2
    mid = (path[:-1] + path[1:]) / 2
    t = ((mid - base) @ axis / (axis @ axis)).clip(0, 1)
    delta = base + t[:, None] * axis - mid
    direction = delta / np.maximum(np.linalg.norm(delta, axis=1, keepdims=True), 1e-15)
    outer = np.maximum(
        np.sum(path[:-1] * direction, axis=1) + radii[:-1],
        np.sum(path[1:] * direction, axis=1) + radii[1:],
    )
    return float(((direction @ corners.T).min(axis=1) - outer).min()) - radius


def strike(tower: Tower[Any] | Response, phase: str) -> Strike:
    """Shortest local gap from phase hardware to steel, installed or under load.

    Includes the conductors, armour, yoke fittings and rings shown on the tower.
    With a response, translate fittings with their attachments and carry
    sections along the recovered member curves. The tower wire stubs follow
    the seat. This excludes section twist, in-span blowout and string interiors.
    Requires ``openline[step]``.
    """
    from . import assemble

    response = tower if isinstance(tower, Response) else None
    design = tower.structure if isinstance(tower, Response) else tower
    live: list[Item] = []
    steel: list[Item] = []
    for item in assemble(design).items:
        if item.face is not None or isinstance(item.shape, Point | Segment):
            continue
        if item.owner is Owner.TOWER and item.material and issubclass(item.material, Steel):
            steel.append(item)
        elif item.phase == phase and (
            item.owner in (Owner.CONDUCTOR, Owner.ARMOUR, Owner.YOKE)
            or isinstance(item.fitting, Ring)
        ):
            live.append(item)
    if response:
        from ._displaced import moved

        live = list(moved(response, live))
        steel = list(moved(response, steel))
    if not live or not steel:
        raise Missing(f"strike distance needs live solids for phase {phase} and tower steel")
    gap = _nearest(live, steel)
    return Strike(
        phase=phase,
        gap=gap.gap,
        live=gap.first,
        steel=gap.second,
        live_point=gap.first_point,
        steel_point=gap.second_point,
    )


class Separation(Record):
    """Closest surfaces of two sets of marked solids. Contact has zero gap."""

    first: str
    second: str
    gap: Length
    first_point: Point
    second_point: Point


def separation(
    source: Tower[Any] | Response, first: tuple[str, ...], second: tuple[str, ...]
) -> Separation:
    """Minimum installed or displaced CAD distance over two disjoint sets of marks.

    Every requested mark must have spatial solids. Uses the same solved poses
    as strike distance. Requires Open CASCADE through openline[step].
    """
    from . import assemble
    from ._displaced import moved

    if not first or not second or set(first).intersection(second):
        raise ValueError("select two nonempty, disjoint groups of marks")
    design = source.structure if isinstance(source, Response) else source
    marks = set(first).union(second)
    selected = [item for item in assemble(design).items if item.mark in marks]
    missing = marks.difference(item.mark for item in selected)
    if missing:
        raise Missing(f"no geometry for {sorted(missing)}")
    for item in selected:
        if item.face is not None or isinstance(item.shape, Point | Segment):
            raise Missing(f"{item.mark} needs a spatial solid")
    if isinstance(source, Response):
        selected = list(moved(source, selected))
    group = set(first)
    return _nearest(
        [x for x in selected if x.mark in group], [x for x in selected if x.mark not in group]
    )


def _nearest(live: list[Item], steel: list[Item]) -> Separation:
    try:
        from OCP.BRepExtrema import BRepExtrema_DistShapeShape
        from OCP.TopoDS import TopoDS_Shape

        from ._brep import place
    except ModuleNotFoundError as exc:
        if exc.name != "OCP":
            raise
        raise ImportError("solid distance requires openline[step]") from exc

    cache: dict[int, TopoDS_Shape] = {}

    def body(item: Item) -> TopoDS_Shape:
        if id(item) not in cache:
            placed = place(item)
            cache[id(item)] = placed.build().Moved(placed.location)
        return cache[id(item)]

    # Start with the smallest lower bound. No pair outside the current
    # clearance can improve it. Only build CAD shapes for the remaining pairs.
    directions = _directions()
    low, high = np.array([_bounds(item, directions) for item in steel]).transpose(1, 0, 2)

    def distances(item: Item) -> Array:
        a, b = _bounds(item, directions)
        d: Array = np.maximum(low - b, a - high).max(axis=1).clip(min=0)
        return d

    bounds = np.array([distances(item) for item in live])
    best = math.inf
    result = None
    while True:
        i, j = np.unravel_index(bounds.argmin(), bounds.shape)
        if bounds[i, j] >= best:
            break
        a, b = live[i], steel[j]
        if isinstance(a.shape, Tube) and isinstance(b.shape, Prism | Cylinder | Bolt):
            lower = _separation(a.shape, b.shape)
            if lower > bounds[i, j]:
                # A tighter bound can move this pair behind another candidate.
                bounds[i, j] = lower
                continue
        bounds[i, j] = math.inf
        pair = BRepExtrema_DistShapeShape(body(a), body(b))
        if not pair.IsDone():
            raise ValueError(f"distance failed for {a.mark} and {b.mark}")
        gap = pair.Value() / 1000
        if gap < best:
            best = gap
            result = Separation(
                gap=m(gap),
                first=a.mark,
                second=b.mark,
                first_point=Point(*(mm(x) for x in pair.PointOnShape1(1).Coord())),
                second_point=Point(*(mm(x) for x in pair.PointOnShape2(1).Coord())),
            )
    if result is None:
        raise ValueError("no finite separation found")
    return result
