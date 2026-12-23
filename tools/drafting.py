"""Dimensioned A1 drawing primitives. All paper coordinates are in millimetres."""

import math
from itertools import pairwise

import numpy as np
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfgen import canvas
from scipy.spatial import ConvexHull

from openline.structures._spatial import section_axes, xyz
from openline.structures.geometry import Point
from openline.structures.schedule import Bolt, Cylinder, Prism, Revolution, Tube


class A1:
    def __init__(self, assembly, target, *, project, title, prefix, revision, count):
        self.project = project
        self.title_block = title
        self.prefix = prefix
        self.revision = revision
        self.count = count
        self.c = canvas.Canvas(
            str(target), pagesize=(841 * mm, 594 * mm), pageCompression=1, invariant=1
        )
        self.c.setAuthor("OpenLine")
        self.c.setTitle(f"{title} / {revision}")
        parts = []
        for item in assembly.items:
            s = item.shape
            if isinstance(s, Point):
                continue
            key = item.mark
            if isinstance(s, Prism):
                a = np.array([xyz(v) for v in (*s.first, *s.last)])
                kind = "P"
                p = None
            elif isinstance(s, Tube):
                a = np.array([xyz(v) for v in s.path])
                kind = "T"
                p = (np.array([r.si for r in s.radii]), s.closed)
            elif isinstance(s, (Revolution, Cylinder, Bolt)):
                a = np.array([xyz(s.start), xyz(s.end)])
                if isinstance(s, Revolution):
                    kind = "R"
                    p = np.array([(r.si, d.si) for r, d in s.profile])
                else:
                    kind = "C"
                    p = s.diameter.si / 2 if isinstance(s, Bolt) else s.radius.si
            else:
                raise ValueError(s)
            parts.append((key, item.group, item.name, kind, a, p))

        bounds = []
        for _mk, _g, _n, k, a, p in parts:
            pad = {
                "C": p,
                "T": max(p[0]) if k == "T" else 0,
                "R": np.max(p[:, 0]) if k == "R" else 0,
            }.get(k, 0)
            bounds.append((a.min(0) - pad, a.max(0) + pad))
        bounds = np.array(bounds)

        self.parts = parts
        self.bounds = bounds

    def save(self):
        self.c.save()

    def line(self, x, y, X, Y, pen=0.18, dash=None):
        self.c.saveState()
        self.c.setLineWidth(pen)
        if dash:
            self.c.setDash(dash)
        self.c.line(x, y, X, Y)
        self.c.restoreState()

    def rect(self, x, y, w, h, pen=0.18, blank=False):
        self.c.saveState()
        self.c.setLineWidth(pen)
        self.c.setFillGray(1)
        self.c.rect(x, y, w, h, stroke=1, fill=int(blank))
        self.c.restoreState()

    def text(self, x, y, s, h=2.5, a="l", bold=False, rotation=0, erase=False):
        s = str(s)
        font = "Helvetica-Bold" if bold else "Helvetica"
        z = h / 0.716
        w = pm.stringWidth(s, font, z)
        x0 = {"l": 0, "r": -w, "c": -w / 2}[a]
        self.c.saveState()
        self.c.translate(x, y)
        self.c.rotate(rotation)
        if erase:
            self.c.setFillGray(1)
            self.c.rect(x0 - 0.7, -0.8, w + 1.4, h + 1.6, fill=1, stroke=0)
        self.c.setFillGray(0)
        self.c.setFont(font, z)
        self.c.drawString(x0, 0, s)
        self.c.restoreState()

    def path(self, points, pen=0.22, closed=False, fill=None):
        self.c.saveState()
        self.c.setLineWidth(pen)
        p = self.c.beginPath()
        p.moveTo(*points[0])
        for xy in points[1:]:
            p.lineTo(*xy)
        if closed:
            p.close()
        if fill is not None:
            self.c.setFillGray(fill)
        self.c.drawPath(p, fill=int(fill is not None), stroke=1)
        self.c.restoreState()

    def circ(self, x, y, r, pen=0.22, fill=1):
        self.c.saveState()
        self.c.setLineWidth(pen)
        if fill is not None:
            self.c.setFillGray(fill)
        self.c.circle(x, y, r, fill=int(fill is not None), stroke=1)
        self.c.restoreState()

    def center(self, x, y, X, Y):
        self.line(x, y, X, Y, 0.13, [9, 1.7, 1.6, 1.7])

    def plus(self, x, y, r=4):
        self.line(x - r, y, x + r, y, 0.13)
        self.line(x, y - r, x, y + r, 0.13)

    def tip(self, x, y, u=0, size=3.4):
        self.c.saveState()
        self.c.translate(x, y)
        self.c.rotate(u)
        self.path([(0, 0), (size, 0.14 * size), (size, -0.14 * size)], 0.1, True, 0)
        self.c.restoreState()

    def dim(self, a, b, first, offset, label, vert=False, last=None, external=False):
        def point(x, y):
            return (y, x) if vert else (x, y)

        if last is None:
            last = first
        for x, h in [(a, first), (b, last)]:
            d = 1 if offset > h else -1
            if abs(offset - h) > 2:
                self.line(*point(x, h + d * 1.3), *point(x, offset + d * 1.8), 0.16)
        ang = 90 if vert else 0
        if external:
            self.line(*point(a - 6, offset), *point(b + 15, offset), 0.18)
            self.tip(*point(a, offset), ang + 180)
            self.tip(*point(b, offset), ang)
            self.text(
                *point(b + 9, offset + 1.3 if not vert else offset - 1.3),
                label,
                2.5,
                "c",
                rotation=ang,
            )
        else:
            self.line(*point(a, offset), *point(b, offset), 0.18)
            self.tip(*point(a, offset), ang)
            self.tip(*point(b, offset), 180 + ang)
            self.text(
                *point((a + b) / 2, offset + 1.35 if not vert else offset - 1.35),
                label,
                2.65,
                "c",
                rotation=ang,
                erase=True,
            )

    def leader(self, x, y, u, v, xend, *lines):
        r = 1 if xend > u else -1
        self.line(x, y, u, v, 0.2)
        self.line(u, v, xend, v, 0.2)
        self.tip(x, y, math.degrees(math.atan2(v - y, u - x)))
        for j, s in enumerate(lines):
            self.text(u + 1.8 * r, v + 1.4 - 4.9 * j, s, 2.55, "l" if r > 0 else "r", erase=True)

    def datum(self, x, y, lab, x0):
        d = 1 if x > x0 else -1
        self.line(x0, y, x + d * 27, y, 0.16)
        self.path([(x, y), (x - 2.2, y + 3.6), (x + 2.2, y + 3.6)], 0.18, True, 1)
        self.text(x + d * 3.6, y + 1.3, lab, 2.65, "l" if d > 0 else "r", erase=True)

    def title(self, x, y, t, sc, w):
        self.text(x, y, t, 3.7, "c", True)
        self.line(x - w / 2, y - 1.4, x + w / 2, y - 1.4, 0.36)
        self.text(x, y - 6.6, "SCALE  1:" + str(sc), 2.55, "c")

    def label(self, x, y, k):
        self.circ(x, y, 5.2, 0.28)
        self.text(x, y - 1.6, k, 3.2, "c", True)

    def table(self, x, y, widths, rows, h=7.6):
        self.rect(x, y - h * len(rows), sum(widths), len(rows) * h, 0.35)
        for dx in np.cumsum(widths)[:-1]:
            self.line(x + dx, y, x + dx, y - len(rows) * h)
        for i, row in enumerate(rows):
            if i:
                self.line(x, y - h * i, x + sum(widths), y - h * i, 0.32 if i == 1 else 0.14)
            for j, s in enumerate(row):
                self.text(
                    x + sum(widths[:j]) + widths[j] / 2,
                    y - h * (i + 0.5) - 1.19,
                    s,
                    2.4,
                    "c",
                    not i,
                )

    def notes(self, x, y, items):
        self.text(x, y, "NOTES", 3.4, "l", True)
        self.line(x, y - 1.3, x + 17, y - 1.3, 0.35)
        for i, r in enumerate(items, 1):
            y -= 7.7
            self.text(x, y, str(i) + ".", 2.55)
            for j, s in enumerate(r.split("|")):
                if j:
                    y -= 4.65
                self.text(x + 6, y, s, 2.55)

    def sheet(self, k, name, scale, group):
        self.c.bookmarkPage(str(k))
        self.c.addOutlineEntry(name, str(k))
        self.c.scale(mm, mm)
        self.c.setLineJoin(1)
        self.c.setLineCap(1)
        self.rect(20, 10, 811, 574, 0.6)
        for j in range(12):
            x = 20 + 811 / 12 * j
            for y, d in [(584, 1), (10, -1)]:
                self.line(x, y, x, y + d * 4, 0.24)
                self.text(x + 811 / 24, y + d * 4.7 - 1.25, str(j + 1), 2.5, "c")
        for j, ch in enumerate("ABCDEFGH"):
            y = 584 - 574 / 8 * j
            for x, d in [(20, -1), (831, 1)]:
                self.line(x, y, x + d * 4, y, 0.24)
                self.text(x + 5 * d, y - 574 / 16 - 1.35, ch, 2.6, "c")
        for y in (584, 10):
            self.line(425.5, y - 4, 425.5, y + 4, 0.5)
        for x in (20, 831):
            self.line(x - 4, 297, x + 4, 297, 0.5)
        self.rect(641, 10, 190, 57, 0.48)
        for y in [22, 37, 51]:
            self.line(641, y, 831, y, 0.35)
        for x in [692, 749, 777, 802]:
            self.line(x, 10, x, 22, 0.25)
        self.line(697, 37, 697, 51, 0.35)
        self.line(744, 51, 744, 67, 0.33)
        self.text(645, 41, "OPENLINE", 6, "l", True)
        self.text(701, 45.8, self.project, 3.1, "l", True)
        self.text(701, 39.8, self.title_block, 2.9)
        self.text(645, 27.3, name, 4, "l", True)
        for x, lab, value in [
            (644, "DRAWING No.", f"{self.prefix}-{group}-{k:02}"),
            (695, "SCALE  AT  A1", scale),
            (752, "REVISION", self.revision),
            (780, "SHEET", f"{k} / {self.count}"),
            (805, "FORMAT", "A1"),
        ]:
            self.text(x, 18.3, lab, 1.95)
            self.text(x, 12.1, value, 3.2, "l", True)
        self.text(645, 61.8, "ISSUE  /  DESIGN DEVELOPMENT", 2.5, "l", True)
        self.text(645, 55.2, "22 DEC 2026     UNCHECKED", 2.65)
        self.text(749, 61.8, "PRELIMINARY", 2.85, "l", True)
        self.text(749, 55.2, "NOT FOR CONSTRUCTION", 3.2, "l", True)
        self.text(828, 71, "DO NOT SCALE DRAWING", 2.4, "r", True)

    def bar(self, x, y, sc, length):
        width = length * 1000 / sc
        for i in range(5):
            self.rect(x + width * i / 5, y, width / 5, 2, 0.2)
            if i % 2 == 0:
                self.c.rect(x + width * i / 5, y, width / 5, 2, stroke=0, fill=1)
        for j in (0, 1, 5):
            self.text(
                x + j * width / 5,
                y + 3.7,
                f"{length * j / 5:g}" + (" m" if j == 5 else ""),
                2.35,
                "c",
            )
        self.text(x + width / 2, y - 5.1, "1:" + str(sc), 2.4, "c")

    def view(self, plane, cx, cy, sc, clip, only=None, skip=(), depth=None, select=None):
        parts, bounds = self.parts, self.bounds
        horiz, vert, normal, sgn = {"F": (0, 2, 1, -1), "S": (1, 2, 0, 1), "P": (0, 1, 2, 1)}[plane]
        x, y, X, Y = clip
        scale = 1000 / sc
        mask = (
            (bounds[:, 1, horiz] >= (x - cx) / scale)
            & (bounds[:, 0, horiz] <= (X - cx) / scale)
            & (bounds[:, 1, vert] >= (y - cy) / scale)
            & (bounds[:, 0, vert] <= (Y - cy) / scale)
        )
        if depth is not None:
            mask &= (bounds[:, 1, normal] >= depth[0]) & (bounds[:, 0, normal] <= depth[1])
        self.c.saveState()
        cpath = self.c.beginPath()
        cpath.rect(x, y, X - x, Y - y)
        self.c.clipPath(cpath, stroke=0)

        def project(v):
            return v[..., [horiz, vert]] * scale + [cx, cy]

        def stroke(a, r, closed, pen):
            t = max(pen * 1.45, r * 2 * scale)
            self.c.saveState()
            if np.max(np.ptp(a, axis=0)) < 1e-4:
                self.circ(*a[0], t / 2, pen)
                self.c.restoreState()
                return
            self.path(a, t + pen, closed)
            if t > pen * 1.7:
                self.c.setStrokeGray(1)
                self.path(a, t - pen, closed)
            self.c.restoreState()

        def prism(q, pen):
            if np.linalg.matrix_rank(q - q[0], tol=1e-6) == 2:
                outer = q[ConvexHull(q).vertices]
                self.path(outer, pen, True, 1)
            else:
                self.line(*q.min(0), *q.max(0), pen)

        def zorder(i):
            _mk, _g, _n, _k, a, _p = parts[i]
            return a[:, normal].mean() * sgn

        for i in sorted(np.where(mask)[0], key=zorder):
            mk, g, n, k, a, p = parts[i]
            if (
                (only is not None and g not in only)
                or g in skip
                or (select and not select(mk, g, n, k, a))
            ):
                continue
            if n == "wire stub" and plane == "F":
                continue
            if sc >= 50 and g in ("Armour", "Bolts", "StepBolts", "Reinforcement"):
                continue
            if sc >= 15 and g in ("Bolts", "StepBolts", "Armour"):
                continue
            if sc >= 8 and g == "Armour" and plane != "F":
                continue
            pen = 0.22 if sc >= 50 else 0.28 if sc >= 15 else 0.33
            if n in (
                "gusset",
                "angle cleat",
                "sleeve",
                "bolt",
                "step bolt",
                "disc",
                "armour rod",
                "link pin",
            ):
                pen = 0.14 if sc >= 50 else 0.18 if sc >= 15 else 0.21
            if n in ("chord", "drilled pier"):
                pen += 0.09
            q = project(a)
            if k == "P":
                h = len(q) // 2
                if np.allclose(q[:h], q[h:], rtol=0, atol=0.001):
                    self.path(q[:h], pen, True, 1)
                else:
                    prism(q, pen)
            elif k == "T":
                if g == "Armour" and plane == "F":
                    continue
                if np.ptp(p[0]) < 1e-9:
                    stroke(q, p[0][0], p[1], pen)
                else:
                    # Project the actual section rings. Stroke the outer envelope
                    # once, then suppress the interior edges of each swept patch.
                    first, second = section_axes(a, p[0], p[1])
                    angles = np.linspace(0, math.tau, 48, endpoint=False)[:, None]
                    rings = project(
                        a[:, None, :]
                        + first[:, None, :] * np.cos(angles)
                        + second[:, None, :] * np.sin(angles)
                    )
                    outline = self.c.beginPath()
                    for lower, upper in pairwise(rings):
                        points = np.vstack((lower, upper))
                        ring = points[ConvexHull(points).vertices]
                        outline.moveTo(*ring[0])
                        for vertex in ring[1:]:
                            outline.lineTo(*vertex)
                        outline.close()
                    self.c.saveState()
                    self.c.setFillGray(1)
                    self.c.setLineWidth(2 * pen)
                    self.c.drawPath(outline, stroke=1, fill=0)
                    self.c.drawPath(outline, stroke=0, fill=1, fillMode=1)
                    self.c.restoreState()
            elif k in ("C", "R"):
                delta = a[1] - a[0]
                length = np.linalg.norm(delta)
                if length < 1e-8:
                    continue
                ax = delta / length
                along = ax[[horiz, vert]]
                b = np.linalg.norm(along)
                if b < 1e-6:
                    self.circ(*q[0], (p if k == "C" else max(p[:, 0])) * scale, pen)
                    continue
                across = np.array([-along[1], along[0]]) / b
                if k == "C":
                    body = np.vstack([q + p * across * scale, (q - p * across * scale)[::-1]])
                    self.path(body, pen, True, 1)
                else:
                    cross = p
                    pos = q[0] + cross[:, 1, None] * along * scale
                    off = cross[:, 0, None] * across * scale
                    if cross[:, 0].min() > 1e-7:
                        prism(np.vstack((pos + off, pos - off)), pen)
                    else:
                        self.path(np.vstack((pos + off, (pos - off)[::-1])), pen, True, 1)
        self.c.restoreState()

    def grade(self, x, y, X):
        self.line(x, y, X, y, 0.38)
        for k in np.arange(x + 4, X, 6):
            self.line(k, y, k - 3, y - 3, 0.14)

    def arrow(self, x, y, d, tag):
        self.line(x, y, x + 26 * d[0], y + 26 * d[1], 0.35)
        self.tip(x + 26 * d[0], y + 26 * d[1], math.degrees(math.atan2(-d[1], -d[0])), 5)
        self.text(x + 30 * d[0], y + 30 * d[1] - 1.2, tag, 2.55, "l" if d[0] > 0 else "c", True)
