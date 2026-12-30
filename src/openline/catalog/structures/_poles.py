"""Tapered poles, through-bolted timber framing and raised tubular arms."""

from typing import Any

from openline.geometry.framing import between, davit_axis, point
from openline.materials import Concrete, Copper, PierConcrete, StructuralSteel
from openline.structures import Frame, LowestPhase, Pole
from openline.structures.connections import Incidence, Inventory
from openline.structures.geometry import Point
from openline.structures.members import Beam, Davit, Role
from openline.structures.schedule import Piece
from openline.structures.sections import Pipe
from openline.structures.supports import Hold
from openline.units import Length, m, mm

from ._equipment import equip
from ._shop import Joint, Shop, move, plate, pt, ring, rod, tube


def _through(j: Joint, piece: Piece, fraction: float) -> None:
    if 1e-7 < fraction < 1 - 1e-7 and all(i.member != piece.mark for i in j.members):
        j.members.append(Incidence(piece.mark, "through", piece.working_length * fraction))


def build(s: Frame[Any, Any] | Pole[Any, Any], height: Length | None) -> Inventory:
    shop = Shop()
    profile = s.profile if isinstance(s, Pole) else None
    concrete = issubclass(s.material, Concrete)
    if isinstance(s, Frame):
        tops = s.poles
    else:
        z = (
            max(a.point.height.si for a in s.supports) + 0.15
            if isinstance(s.datum, LowestPhase)
            else 0.0
        )
        tops = (pt(0, 0, z),)
    if height is not None:
        depth = height.si
    elif profile:
        depth = profile.depth.si
    else:
        depth = 15.0 if concrete else 21.0 if len(tops) > 1 else 18.0
    shafts = []

    def radius(d: float) -> float:
        if profile:
            return profile.radius(m(min(max(0.0, d), profile.depth.si))).si
        return (0.15 if concrete else 0.133) + 0.0055 * max(d, 0.0)

    for top in tops:
        base = pt(top.across.si, top.along.si, -depth)
        if base.height >= top.height:
            raise ValueError("the pole top must be above grade")
        length = top.distance(base)
        shaft = shop.member(
            "Poles",
            base,
            top,
            Role.CHORD,
            (radius(length), radius(0)),
            PierConcrete if concrete else s.material,
        )
        shafts.append(shaft)
        shop.footing(base)
        cap = shop.joint(top)
        cap.name = "pole cap"
        r = radius(0)
        shop.part(
            cap,
            "Caps",
            "weather cap",
            rod(move(top, z=-0.055), move(top, z=0.012), r + 0.009),
            rod(move(top, z=0.012), move(top, z=0.032), r * 0.8),
        )
        shop.part(
            cap,
            "Grounding",
            "copper downlead",
            tube(
                tuple(move(top, y=radius(d) + 0.008, z=-d) for d in (0, length * 0.5, length)),
                0.008,
            ),
            material=Copper,
        )
        for n in range(max(0, int((length - 1.8) / 0.39))):
            d = 0.52 + n * 0.39
            side = (-1) ** n
            q = move(top, z=-d)
            reach = side * (radius(d) + 0.163)
            shop.part(
                cap,
                "Access",
                "step pin",
                rod(move(q, x=side * radius(d) * 0.8), move(q, x=reach), 0.014),
                rod(move(q, x=reach), move(q, x=reach, z=0.046), 0.014),
                rod(move(q, x=side * radius(d)), move(q, x=side * (radius(d) + 0.014)), 0.033),
            )
        for d in (0.11, 0.42, length - 0.3, length - 1.4):
            if d > 0:
                q = move(top, z=-d)
                shop.part(
                    cap,
                    "Bands",
                    "binding strap",
                    rod(move(q, z=-0.029), move(q, z=0.029), radius(d) + 0.006),
                    plate(move(q, y=-radius(d)), 0.065, 0.026, 0.064),
                )

    def at_pole(p: Point) -> Joint:
        shaft = min(shafts, key=lambda a: abs((a.end.across - p.across).si))
        q = Point(shaft.end.across, shaft.end.along, p.height)
        if q.height >= shaft.end.height:
            return shop.joint(shaft.end)
        if q.height <= shaft.start.height:
            return shop.joint(shaft.start)
        j = shop.joint(q)
        _through(j, shaft, (q.height - shaft.start.height).si / shaft.working_length.si)
        return j

    beams: list[tuple[Point, Point, list[Piece]]] = []

    def on_beam(p: Point) -> Joint:
        # Project only designated brace ends and hanger pins onto the double arm.
        def project(row: tuple[Point, Point, list[Piece]]) -> tuple[float, float]:
            a, b, _ = row
            f = max(0.0, min(1.0, (p.across - a.across).si / (b.across - a.across).si))
            return p.distance(between(a, b, f)), f

        row = min(beams, key=project)
        a, b, rails = row
        _, t = project(row)
        q = a if t == 0 else b if t == 1 else between(a, b, t)
        j = shop.joint(q)
        for rail in rails:
            _through(j, rail, t)
        return j

    radii = s.davit_radii if isinstance(s, Pole) else {}
    for k, arm in enumerate(s.crossarms):
        if isinstance(arm, Davit):
            assert isinstance(s, Pole)
            if arm not in radii:
                continue
            axis = davit_axis(s, arm, radii[arm])
            root = at_pole(axis.start)
            davit = shop.member(
                "Davits", axis.start, axis.end, Role.CHORD, (0.112, 0.061), start=root.point
            )
            shop.part(
                root,
                "Bands",
                "davit saddle",
                plate(axis.start, 0.074, 0.28, 0.48, clip=0.03),
                *(
                    ring(move(root.point, z=z), abs(axis.start.across.si), 0.022)
                    for z in (-0.17, 0.17)
                ),
            )
            knee = at_pole(move(root.point, z=-0.48))
            tip = between(axis.start, axis.end, 0.45)
            j = shop.joint(tip)
            _through(j, davit, 0.45)
            shop.member("Knees", knee.point, tip, Role.DIAGONAL_BRACE, Pipe(mm(66), mm(5)))
            continue
        a, b = arm.start, arm.end
        gap = (
            arm.spacing.si / 2
            if arm.spacing
            else radius(-(a.height.si + b.height.si) / 2) + arm.section.width.si / 2
        )
        rails = [
            shop.member(
                "Crossarms",
                move(a, y=y),
                move(b, y=y),
                Role.TRANSVERSE_BRACE,
                arm.section,
                arm.material,
                start=a,
                end=b,
            )
            for y in ((-gap, gap) if arm.count == 2 else ((-1) ** (k + 1) * gap,))
        ]
        beams.append((a, b, rails))
        for shaft in shafts:
            f = (shaft.end.across - a.across).si / (b.across - a.across).si
            if 0 <= f <= 1:
                j = at_pole(between(a, b, f))
                for rail in rails:
                    _through(j, rail, f)

    def brace_end(p: Point) -> Joint:
        if not beams or min(abs((shaft.end.across - p.across).si) for shaft in shafts) < 0.03:
            return at_pole(p)
        return on_beam(p)

    for k, brace in enumerate(s.braces):
        first, last = brace_end(brace.start), brace_end(brace.end)
        stock = brace.section if isinstance(brace, Beam) else Pipe(mm(47), mm(4))
        material = brace.material if isinstance(brace, Beam) else StructuralSteel
        for y in (
            (-0.21, 0.21) if isinstance(brace, Beam) and brace.count == 2 else ((-1) ** k * 0.18,)
        ):
            shop.member(
                "Braces",
                move(first.point, y=y),
                move(last.point, y=y),
                Role.DIAGONAL_BRACE,
                stock,
                material,
                start=first.point,
                end=last.point,
            )

    mounts = {}
    for support in s.supports:
        p = point(support.point)
        if support.hold is Hold.SUSPENSION:
            j = shop.joint(p) if p in shop.joints else on_beam(p)
        else:
            j = at_pole(p)
            if support.hold is Hold.CLAMP and j.point.distance(p) > 0.07:
                shop.member("Shield arms", j.point, p, Role.TRANSVERSE_BRACE, Pipe(mm(88), mm(6)))
                j = shop.joint(p)
        if support.hold is Hold.POST:
            shop.part(
                j, "Hardware", "flanged post base", plate(j.point, 0.32, 0.36, 0.175, clip=0.052)
            )
        elif p.distance(j.point) > 0.001:
            shop.part(j, "Hardware", "hanger link", rod(j.point, p, 0.033))
        shop.part(j, "Hardware", "suspension pin", rod(move(p, y=-0.18), move(p, y=0.18), 0.026))
        mounts[p] = j
    depths = {
        p.mark: abs(p.start.along.si) + getattr(p.section, "width", mm(100)).si / 2
        for pieces in shop.members.values()
        for p in pieces
    }
    for j in shop.joints.values():
        if j.name == "panel joint":
            j.name = "framing bolt"
            grip = max((depths[i.member] for i in j.members), default=0.12)
            shop.splice(j, max(0.12, grip + 0.015))
    equip(shop, s, mounts)
    return shop.finish()
