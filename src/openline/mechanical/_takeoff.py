"""Gross quantities of scheduled steel and marked components, once per mark."""

import math
from collections.abc import Mapping
from itertools import pairwise
from typing import Any

import numpy as np

from openline.materials import Material, Metal
from openline.records import Missing, Record
from openline.structures import Tower
from openline.structures._spatial import section_axes, xyz
from openline.structures.schedule import Bolt, Cylinder, Owner, Prism, Revolution, Solid
from openline.units import Density, Mass, Volume, kg, m3


class TakeoffItem(Record):
    """The volume and mass of one marked part."""

    mark: str
    """Piece or component mark."""
    group: str
    """Drawing group."""
    owner: Owner
    """Assembly supplying this item."""
    material: type[Material] | None
    """Specified material, absent for mixed or unspecified items."""
    volume: Volume
    """Sum of the modeled solids, before drilling or overlap deductions."""
    mass: Mass | None
    """Published mass or gross mass from the material density."""


class Takeoff(Record):
    """One tower's quantities. A part with several solids counts once."""

    items: tuple[TakeoffItem, ...]
    """Scheduled pieces followed by components in drawing order."""

    def select(
        self,
        *,
        material: type[Material] | None = None,
        group: str | None = None,
        owner: Owner | None = None,
    ) -> "Takeoff":
        """A new takeoff with the parts that meet all the given conditions."""
        return Takeoff(
            items=tuple(
                item
                for item in self.items
                if (
                    material is None
                    or (item.material is not None and issubclass(item.material, material))
                )
                and (group is None or group == item.group)
                and (owner is None or owner is item.owner)
            )
        )

    @property
    def volume(self) -> Volume:
        """Gross volume, including items without a known density."""
        return m3(math.fsum(item.volume.si for item in self.items))

    @property
    def unresolved(self) -> tuple[str, ...]:
        """Marks requiring material, density or a breakdown into separate materials."""
        return tuple(item.mark for item in self.items if item.mass is None)

    @property
    def known_mass(self) -> Mass:
        """Subtotal limited to items with a known mass."""
        return kg(math.fsum(item.mass.si for item in self.items if item.mass is not None))

    @property
    def mass(self) -> Mass:
        """Gross mass. Raises ``Missing`` if any part lacks a mass."""
        if marks := self.unresolved:
            raise Missing(f"missing mass for {len(marks)} items, starting with {marks[0]}")
        return self.known_mass


def _volume(shape: Solid) -> float:
    if isinstance(shape, Revolution):
        # Signed frusta subtract the recesses under a skirt.
        return (
            math.pi
            / 3
            * math.fsum(
                (b.si - a.si) * (r.si**2 + r.si * s.si + s.si**2)
                for (r, a), (s, b) in pairwise(shape.boundary)
            )
        )
    if isinstance(shape, Prism):
        # Project the polygon's vector area onto the actual extrusion.
        points = np.array([xyz(p) for p in (*shape.first, shape.last[0])])
        points -= points[0].copy()
        normal = np.cross(points[1:-2], points[2:-1]).sum(axis=0)
        return abs(float(normal @ points[-1])) / 2
    if isinstance(shape, Bolt | Cylinder):
        radius = shape.diameter.si / 2 if isinstance(shape, Bolt) else shape.radius.si
        return math.pi * radius**2 * shape.start.distance(shape.end)
    # A ruled loft linearly interpolates its two radius vectors. The section's
    # vector area is quadratic, so Simpson's rule integrates each interval exactly.
    path = np.array([xyz(p) for p in shape.path])
    u, v = section_axes(path, np.array([r.si for r in shape.radii]), shape.closed)
    if shape.closed:
        path = np.vstack((path, path[0]))
        u = np.vstack((u, u[0]))
        v = np.vstack((v, v[0]))
    end = np.cross(u, v)
    middle = np.cross(u[:-1] + u[1:], v[:-1] + v[1:])
    area = (math.pi / 6) * (end[:-1] + middle + end[1:])
    return float(np.sum(area * np.diff(path, axis=0)))


def takeoff(
    tower: Tower[Any], *, densities: Mapping[type[Material], Density] | None = None
) -> Takeoff:
    """How much material goes into a tower, by piece and component mark.

    A published component mass covers the whole mark. Otherwise count the
    full volume of each solid, including overlaps, before drilling.
    Members use their cut faces and schedule density. For other parts, give densities
    by material or use the material's unique schedule density or published density.
    """
    supplied = densities or {}
    for value in supplied.values():
        if not isinstance(value, Density) or not 0 < value.si < math.inf:
            raise ValueError("densities must be positive and finite")
    rows: list[TakeoffItem] = []
    scheduled: dict[type[Material], set[Density]] = {}
    for schedule in tower.schedules:
        scheduled.setdefault(schedule.material, set()).add(schedule.density)
        for piece in schedule.pieces:
            volume = _volume(piece.solid)
            rows.append(
                TakeoffItem(
                    mark=piece.mark,
                    group=schedule.group,
                    owner=Owner.TOWER,
                    material=schedule.material,
                    volume=m3(volume),
                    mass=kg(volume * schedule.density.si),
                )
            )

    def density(material: type[Material] | None) -> Density | None:
        if material is None:
            return None
        if material in supplied:
            return supplied[material]
        if material in scheduled:
            found = scheduled[material]
            return next(iter(found)) if len(found) == 1 else None
        if issubclass(material, Metal):
            try:
                return material.density
            except Missing:
                return None
        return None

    for part in tower.components.values():
        volume = math.fsum(_volume(s) for s in part.shapes)
        mass = part.mass
        if mass is None and (rho := density(part.material)) is not None:
            mass = kg(volume * rho.si)
        rows.append(
            TakeoffItem(
                mark=part.mark,
                group=part.group,
                owner=part.owner,
                material=part.material,
                volume=m3(volume),
                mass=mass,
            )
        )
    if not rows:
        raise Missing("the tower has no scheduled pieces or components")
    return Takeoff(items=tuple(rows))
