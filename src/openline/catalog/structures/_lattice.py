"""Build the two faces, returns, diaphragms and mountings of lattice catalog designs."""

from collections.abc import Iterator
from itertools import pairwise
from typing import Any

from openline.geometry.framing import between, outline, point
from openline.structures import Tower
from openline.structures.connections import Inventory
from openline.structures.geometry import Face, Point
from openline.structures.members import Role, Truss
from openline.structures.panels import PanelRun
from openline.structures.sections import EqualAngle
from openline.units import Length, mm

from ._equipment import equip
from ._shop import Shop, move, plate, pt, rod, tube

_STOCK = {
    Role.CHORD: EqualAngle(mm(150), mm(14)),
    Role.DIAGONAL_BRACE: EqualAngle(mm(76), mm(7)),
    Role.TRANSVERSE_BRACE: EqualAngle(mm(95), mm(9)),
}


def _front(s: Tower[Any]) -> Iterator[tuple[str, Point, Point, Role]]:
    """Keep explicit truss incidences. Split panel chords at terminating brace ends."""
    panels: list[tuple[str, Point, Point]] = []
    for part in s.parts:
        run = part.construction
        name = type(part).__name__
        if isinstance(run, Truss):
            for bar in run.bars:
                yield name, bar.start, bar.end, bar.role
        elif isinstance(run, PanelRun) and run.face is Face.TRANSVERSE:
            panels.extend((name, seg.start, seg.end) for seg in outline(run))

    def snap(p: Point) -> Point:
        return pt(round(p.across.si, 6), 0, round(p.height.si, 6))

    nodes = dict.fromkeys(snap(p) for _, a, b in panels for p in (a, b))
    for name, a, b in panels:
        ends = sorted(
            (p for p in nodes if abs(a.distance(p) + p.distance(b) - a.distance(b)) < 0.0000015),
            key=a.distance,
        )
        for u, v in pairwise(ends):
            dx, dz = abs((v.across - u.across).si), abs((v.height - u.height).si)
            role = (
                Role.CHORD
                if dz > dx * 2 or (name in ("Head", "Crossarm", "Peak") and dx > dz * 2)
                else Role.TRANSVERSE_BRACE
                if dz < 0.01
                else Role.DIAGONAL_BRACE
            )
            yield name, u, v, role


def build(s: Tower[Any], height: Length | None) -> Inventory:
    front = list(_front(s))
    nodes = dict.fromkeys(p for _, a, b, _ in front for p in (a, b))
    low = min(p.height.si for p in nodes)
    top = max(p.height.si for p in nodes)
    bottom = -height.si if height is not None else low
    feet = [p for p in nodes if abs(p.height.si - low) < 1e-5]
    base = max(abs(p.across.si) for p in feet)
    # Keep the entire head, including V-string pins below the datum, rigid.
    supports = dict.fromkeys(point(p) for at in s.supports for p in (at.mounts or (at.point,)))
    shoulder = min((p.height.si for p in supports if p.height.si < 0), default=0.0)
    shop = Shop()
    seen: set[frozenset[Point]] = set()

    def bar(group: str, a: Point, b: Point, role: Role) -> None:
        edge = frozenset((a, b))
        if edge in seen or a == b:
            return
        seen.add(edge)
        shop.member(group, a, b, role, _STOCK[role])

    def locate(p: Point) -> tuple[Point, Point]:
        # A square base tapers into a box mast. Arm and peak ends narrow further.
        z = p.height.si
        above = max(0.0, min(1.0, (z - low) / (top - low)))
        taper = (1 - above) ** 3
        depth = 0.66 + (base - 0.66) * taper
        depth = max(0.35, depth - 0.065 * max(0.0, abs(p.across.si) - depth))
        if z < shoulder and bottom != low:
            z = shoulder + (z - shoulder) * (bottom - shoulder) / (low - shoulder)
        return pt(p.across.si, -depth, z), pt(p.across.si, depth, z)

    faces = {p: locate(p) for p in nodes}

    pins = {p: min(faces, key=p.distance) for p in supports}
    ends = set(pins.values())
    for group, a, b, role in front:
        left, r = faces[a]
        u, v = faces[b]
        bar(group, left, u, role)
        bar(group, r, v, role)
        if role is Role.CHORD and a.distance(b) > 0.65:
            bar("Lacing", left, v, Role.DIAGONAL_BRACE)
            bar("Lacing", r, u, Role.DIAGONAL_BRACE)
        elif role is Role.TRANSVERSE_BRACE and a.distance(b) > 1.3:
            bar("Diaphragms", left, v, Role.DIAGONAL_BRACE)
    for p, (a, b) in faces.items():
        if p not in ends:
            bar("Ties", a, b, Role.TRANSVERSE_BRACE)

    mounts = {}
    for pin, node in pins.items():
        a, b = faces[node]
        bar("Hangers", a, pin, Role.TRANSVERSE_BRACE)
        bar("Hangers", pin, b, Role.TRANSVERSE_BRACE)
        j = shop.joint(pin)
        j.name = "hanger saddle"
        shop.part(
            j,
            "Hardware",
            "hanger gusset",
            plate(pin, 0.32, 0.14, 0.23, clip=0.046),
            rod(move(pin, y=-0.14), move(pin, y=0.14), 0.039),
        )
        mounts[pin] = j

    for foot in feet:
        for p in faces[foot]:
            shop.footing(p)
    for j in shop.joints.values():
        if j.name != "anchor cage":
            heavy = len(j.members) >= 5
            shop.splice(j, 0.106 if heavy else 0.079, heavy=heavy)
    # Step irons follow one outside chord up each climbing bay.
    for group, p, q, role in front:
        if (
            group not in ("Leg", "Body")
            or role is not Role.CHORD
            or min(p.across.si, q.across.si) <= 0
        ):
            continue
        a, b = faces[p][0], faces[q][0]
        n = int(abs((a.height - b.height).si) / 0.36)
        if n < 2:
            continue
        j = shop.joint(a)
        for i in range(1, n):
            step = between(a, b, i / n)
            x = 0.22 if i % 2 else -0.22
            shop.part(
                j,
                "Access",
                "return step",
                tube(
                    (step, move(step, y=-0.18), move(step, x, -0.18), move(step, x, -0.18, 0.046)),
                    0.014,
                ),
            )
    equip(shop, s, mounts)
    return shop.finish()
