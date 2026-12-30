"""Orthographic vector views. Keep an item's mark on all of its projected faces."""

import math
from collections.abc import Iterator, Sequence
from enum import Enum
from html import escape
from typing import NamedTuple

from openline.geometry import Assembly, Item, Segment
from openline.lines import Line
from openline.records import Missing
from openline.structures import Frame, Pole, Tower
from openline.structures.geometry import Face, Point
from openline.structures.solids import Bolt, Cylinder, Prism, Revolution, Tube

from ._sheet import Drawing, sheet
from ._svg import XY, dimension

WIDTH = 1200
MARGIN = 58
STEEL = "#416479"
PHASE = "#c05919"
SHIELD = "#34588e"
GLASS = "#007f77"
COLORS = {
    "Conductors": PHASE,
    "ShieldWires": SHIELD,
    "Insulators": GLASS,
    "Foundations": "#96a4af",
    "Gussets": "#7993a3",
    "Hardware": "#386873",
}


class Vertex(NamedTuple):
    """A point in drawing coordinates. Larger depth is nearer the viewer."""

    x: float
    y: float
    depth: float


class View(Enum):
    PLAN = "Plan"
    ISOMETRIC = "Isometric"
    PROFILE = "Span profile"

    def project(self, p: Point, span: bool) -> Vertex:
        x, y, z = p.across.si, p.along.si, p.height.si
        if self is View.PROFILE:
            return Vertex(y, -z, x)
        if self is View.PLAN:
            # Place the longest span axis horizontally on a line drawing.
            return Vertex(y, x, z) if span else Vertex(x, -y, z)
        # Orthonormal basis looking toward the origin from (1, -1, 1).
        return Vertex(
            (x + y) / math.sqrt(2), (x - y - 2 * z) / math.sqrt(6), (x - y + z) / math.sqrt(3)
        )


class Projected(NamedTuple):
    item: Item
    points: tuple[Vertex, ...]
    radius: float

    @property
    def depth(self) -> float:
        return sum(p.depth for p in self.points) / len(self.points)


def project(assembly: Assembly, view: View) -> Iterator[Projected]:
    """Omit single-face linework from projections for which a coordinate is missing."""
    span = isinstance(assembly.design, Line)
    for item in assembly.items:
        if item.face is not None and not (view is View.PROFILE and item.face is Face.LONGITUDINAL):
            continue
        shape = item.shape
        radius = 0.0
        path: tuple[Point, ...]
        if isinstance(shape, Point):
            path = (shape,)
        elif isinstance(shape, Prism):
            path = shape.first + shape.last
        elif isinstance(shape, Tube):
            path = shape.path
            radius = max(r.si for r in shape.radii)
        elif isinstance(shape, Revolution):
            a, b = view.project(shape.start, span), view.project(shape.end, span)
            length = shape.start.distance(shape.end)
            dx, dy, dz = (b.x - a.x) / length, (b.y - a.y) / length, (b.depth - a.depth) / length
            centers = tuple(
                Vertex(a.x + dx * z.si, a.y + dy * z.si, a.depth + dz * z.si)
                for _, z in shape.profile
            )
            yield Projected(item, centers, max(r.si for r, _ in shape.profile))
            continue
        else:
            path = (shape.start, shape.end)
            if isinstance(shape, Cylinder):
                radius = shape.radius.si
            elif isinstance(shape, Bolt):
                radius = shape.diameter.si / 2
        yield Projected(item, tuple(view.project(p, span) for p in path), radius)


class Viewport(NamedTuple):
    scale: float
    tx: float
    ty: float
    height: float

    def at(self, p: Vertex) -> Vertex:
        return Vertex(p.x * self.scale + self.tx, p.y * self.scale + self.ty, p.depth * self.scale)


def fit(items: Sequence[Projected], span: float | None) -> Viewport:
    """Fit the geometry at one unexaggerated scale, allowing room for annotations."""
    if not items:
        raise Missing("this projection needs spatial geometry, try a documented elevation")
    xs, ys = ([] if span is None else [0.0, span]), ([] if span is None else [0.0])
    for _, path, r in items:
        for point in path:
            xs.extend((point.x - r, point.x + r))
            ys.extend((point.y - r, point.y + r))
    left, right = min(xs), max(xs)
    top, bottom = min(ys), max(ys)
    if left == right and top == bottom:
        raise Missing("spatial locations coincide in this view, try an elevation")
    scale = min((WIDTH - 2 * MARGIN) / max(right - left, 0.01), 1110 / max(bottom - top, 0.01))
    height = max(200.0, (bottom - top) * scale + 2 * MARGIN)
    return Viewport(
        scale, (WIDTH - (left + right) * scale) / 2, (height - (top + bottom) * scale) / 2, height
    )


def path(points: Sequence[Vertex]) -> str:
    return "M" + " ".join(f"{p.x:.3f},{p.y:.3f}" for p in points)


def prism(points: tuple[Vertex, ...], fill: str) -> str:
    """Paint the visible sides of an extrusion, including reentrant angle sections."""
    n = len(points) // 2
    near, far = points[:n], points[n:]
    if near[0].depth < far[0].depth:
        near, far = far, near
    winding = sum(a.x * b.y - b.x * a.y for a, b in zip(near, near[1:] + near[:1], strict=True))
    sides = []
    for i, p in enumerate(near):
        q, r, s = near[i - 1], far[i - 1], far[i]
        area = (q.x - p.x) * (s.y - p.y) - (q.y - p.y) * (s.x - p.x)
        if abs(area) < 1e-9 or (abs(winding) > 1e-9 and area * winding < 0):
            continue
        # A sloping side facing upward catches more light.
        light = "#608398" if (q.x - p.x) * (s.depth - p.depth) * area > 0 else "#29485c"
        sides.append((p.depth + q.depth, f'<path d="{path((p, q, r, s))}Z" fill="{light}"/>'))
    return "".join(svg for _, svg in sorted(sides)) + f'<path d="{path(near)}Z" fill="{fill}"/>'


def cylinder(a: Vertex, b: Vertex, radius: float, fill: str) -> str:
    """A round solid projects to a rectangle between two foreshortened circular ends."""
    if a.depth > b.depth:
        a, b = b, a
    dx, dy = b.x - a.x, b.y - a.y
    axis = math.hypot(dx, dy)
    depth = b.depth - a.depth
    turn = math.degrees(math.atan2(dy, dx))
    r = radius * depth / math.hypot(axis, depth)
    return (
        f'<g transform="translate({a.x:.3f} {a.y:.3f}) rotate({turn:.4f})" fill="{fill}">'
        f'<path d="M0,-{radius:.3f}H{axis:.3f}V{radius:.3f}H0'
        f'A{r:.3f},{radius:.3f} 0 0 1 0,-{radius:.3f}Z"/>'
        f'<ellipse cx="{axis:.3f}" rx="{r:.3f}" ry="{radius:.3f}"/>'
        f'<ellipse cx="{axis:.3f}" rx="{r:.3f}" ry="{radius:.3f}"'
        ' fill="white" fill-opacity=".25" stroke="#344e62" stroke-opacity=".5" stroke-width=".4"/>'
        "</g>"
    )


def turned(shape: Revolution, points: tuple[Vertex, ...], scale: float, fill: str) -> str:
    """Project the meridian and the circular rims of its flanks."""
    a, b = points[0], points[-1]
    dx, dy = b.x - a.x, b.y - a.y
    depth = b.depth - a.depth
    tilt = abs(depth) / math.hypot(dx, dy, depth)
    angle = math.atan2(dy, dx)
    upper, lower, rims = [], [], []
    for (r, _), p in zip(shape.profile, points, strict=True):
        x = (p.x - a.x) * math.cos(angle) + (p.y - a.y) * math.sin(angle)
        radius = r.si * scale
        upper.append(Vertex(x, radius, 0))
        lower.append(Vertex(x, -radius, 0))
        if radius and tilt:
            rims.append(f'<ellipse cx="{x:.3f}" rx="{radius * tilt:.3f}" ry="{radius:.3f}"/>')
    outline = path(upper + lower[::-1])
    return (
        f'<g transform="translate({a.x:.3f} {a.y:.3f}) rotate({math.degrees(angle):.4f})"'
        f' fill="{fill}"><path d="{outline}Z"/>{"".join(rims)}</g>'
    )


def tube(shape: Tube, points: tuple[Vertex, ...], scale: float) -> str:
    """Trace the centerline, using the mean end diameter on each varying segment."""
    radii = tuple(r.si * scale for r in shape.radii)
    if len(set(radii)) == 1:
        d = path(points) + ("Z" if shape.closed else "")
        return f'<path d="{d}" stroke-width="{max(0.55, 2 * radii[0]):.3f}"/>'
    edges = []
    for i in range(0 if shape.closed else 1, len(points)):
        width = radii[i - 1] + radii[i]
        edges.append(f'<path d="{path((points[i - 1], points[i]))}" stroke-width="{width:.3f}"/>')
    return "".join(edges)


def marker(item: Item, at: Vertex) -> str:
    x, y = at.x, at.y
    if item.name == "spacer":
        return f'<path d="M{x:.3f},{y - 4:.3f}v8" stroke="{STEEL}" stroke-width="2.5"/>'
    if item.name == "damper":
        return f'<path d="M{x:.3f},{y:.3f}l-3,5h6Z" fill="{SHIELD}"/>'
    if item.name == "shield":
        return f'<path d="M{x:.3f},{y - 4:.3f}l4,4 -4,4 -4,-4Z" fill="{SHIELD}"/>'
    if item.name == "heel":
        return f'<rect x="{x - 3:.3f}" y="{y - 3:.3f}" width="6" height="6" fill="{STEEL}"/>'
    if item.name == "pole top":
        return f'<path d="M{x - 4:.3f},{y - 4:.3f}h8v8h-8Z" fill="{STEEL}"/>'
    return f'<circle cx="{x:.3f}" cy="{y:.3f}" r="3" fill="{PHASE}" stroke="white"/>'


def draw(item: Projected, frame: Viewport) -> str:
    part = item.item
    shape = part.shape
    points = tuple(frame.at(p) for p in item.points)
    fill = COLORS.get(part.group, STEEL)
    radius = item.radius * frame.scale
    if isinstance(shape, Prism):
        body = prism(points, fill)
    elif isinstance(shape, Cylinder):
        body = cylinder(points[0], points[1], radius, fill)
    elif isinstance(shape, Revolution):
        body = turned(shape, points, frame.scale, fill)
    elif isinstance(shape, Point):
        body = marker(part, points[0])
    else:
        if isinstance(shape, Tube):
            stroke = tube(shape, points, frame.scale)
        else:
            width = 1.25 if isinstance(shape, Segment) else 2 * radius
            stroke = f'<path d="{path(points)}" stroke-width="{width:.3f}"/>'
        body = f'<g fill="none" stroke="{fill}">{stroke}</g>'
    identity = f'data-mark="{escape(part.mark)}" data-name="{escape(part.name)}"'
    if part.phase is not None:
        identity += f' data-phase="{escape(part.phase)}"'
    if part.station is not None:
        identity += f' data-station="{part.station.si:g}"'
    return f"<g {identity}>{body}</g>"


def legend(assembly: Assembly, y: float) -> str:
    """A color key for the wires present, with midspan sag at the resolved tension."""
    labels: list[str] = []
    for phase, title, fill in ((True, "Phase", PHASE), (False, "Shield", SHIELD)):
        values = [w.sag.si for w in assembly.wires if (w.phase is not None) == phase]
        if not values:
            continue
        label = f"{min(values):.2f}"
        if f"{max(values):.2f}" != label:
            label += f" to {max(values):.2f}"
        x = 40 + len(labels) * 374
        labels.append(
            f'<path d="M{x},{y - 6:g}h27" stroke="{fill}" stroke-width="3"/>'
            f'<text x="{x + 37}" y="{y:g}" font-size="17">{title} sag {label} m</text>'
        )
    return "".join(labels)


def render(assembly: Assembly, view: View) -> Drawing:
    """Project the assembly, drawing far items before near ones and symbols last."""
    design = assembly.design
    line = design if isinstance(design, Line) else None
    name = design.structure.name if isinstance(design, Line) else design.name
    span = line.span.si if line and view is not View.ISOMETRIC else None
    projected = list(project(assembly, view))
    frame = fit(projected, span)
    body = []
    description = "Only components with coordinates known in this view are drawn."
    if span is not None:
        left, right = frame.tx, frame.tx + span * frame.scale
        bottom = frame.height - MARGIN / 2
        if view is View.PROFILE:
            bottom = frame.ty
            body.append(f'<path class="ol-rule" d="M35,{bottom:g}H{WIDTH - 35}"/>')
        body.append(dimension(XY(left, bottom), XY(right, bottom), f"{span:g} m", -40))
    projected.sort(key=lambda part: (isinstance(part.item.shape, Point), part.depth))
    body.append('<g stroke-linejoin="round" stroke-linecap="round">')
    body.extend(draw(part, frame) for part in projected)
    body.append("</g>")
    notes = []
    if all(isinstance(p.item.shape, Point) for p in projected):
        names = {p.item.name for p in projected}
        if "heel" in names:
            notes.append(
                "Heel locations only" if len(names) == 1 else "Support and heel locations only"
            )
        else:
            notes.append("Support locations only")
    elif all(p.item.group == "Poles" and isinstance(p.item.shape, Segment) for p in projected):
        notes.append("Pole axes only")
    elif isinstance(design, Frame | Pole) and not design.schedules:
        notes.append("Upper structure only")
    elif isinstance(design, Tower) and all(
        isinstance(p.item.shape, Point)
        or (
            isinstance(p.item.shape, Segment)
            and p.item.shape.start.along == p.item.shape.end.along
            and p.item.shape.start.along.si == 0
        )
        for p in projected
    ):
        notes.append("Planar framing")
    if len(projected) < len(assembly.items):
        notes.append("Single-face geometry omitted")
    if view is View.PLAN:
        notes.append("Along the line to the right" if line else "Along the line upward")
    if view is View.PROFILE:
        notes.append("Level span")
    y = frame.height + 36
    if assembly.wires:
        body.append(legend(assembly, y))
    if notes:
        note = ". ".join(notes) + "."
        description += " " + note
        body.append(
            f'<text x="{WIDTH - 40}" y="{y:g}" text-anchor="end" font-size="16">{note}</text>'
        )
    if not notes and not assembly.wires:
        y -= 24
    return sheet(name, view.value, WIDTH, y + 10, "".join(body), description)
