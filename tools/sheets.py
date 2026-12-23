"""Issue the coordinated P06 drawing set from the proposed Patagotitan assembly."""

import argparse
import math
from collections import Counter
from pathlib import Path

import numpy as np
from drafting import A1

from openline import drawing, geometry, units
from openline.catalog.structures.tower import PATAGOTITAN as tower
from openline.structures._spatial import xyz


def number(value):
    return f"{value:,.0f}".replace(",", " ")


class Patagotitan(A1):
    def __init__(self, target):
        super().__init__(
            geometry.assemble(tower),
            target,
            project="765 kV TRANSMISSION LINE",
            title="PATAGOTITAN   /   SUSPENSION STRUCTURE",
            prefix="PT-765",
            revision="P06",
            count=5,
        )

    def coordinates(self):
        for group, keys, items in (("PHASE", "ABC", tower.phases), ("SHIELD", "12", tower.shields)):
            for key, support in zip(keys, items, strict=True):
                p = support.point
                yield (
                    key,
                    group,
                    number(p.across.si * 1000),
                    number(p.along.si * 1000),
                    f"{p.height.si:+.3f}",
                )

    def gaps(self):
        for phase in "ABC":

            def marks(name, label=phase):
                return tuple(
                    c.mark for c in tower.components.values() if c.name == name and c.phase == label
                )

            ends = marks("insulated stay")
            yield (
                phase,
                *(
                    f"{geometry.separation(tower, ends, marks(n)).gap.to(units.mm):.2f}"
                    for n in ("disc", "grading ring")
                ),
            )

    def ga(self):
        counts = Counter(c.name for c in tower.components.values())
        self.sheet(1, "GENERAL ARRANGEMENT", "1:100   1:200", "GA")
        x = 235
        y = 64
        side = 535

        def front(a, b):
            return (x + a * 10, y + b * 10)

        def level(z):
            return y + 10 * z

        for o in (x, side):
            self.center(o, 35, o, 547)
            for s in (-1, 1):
                u = o + 55 * s
                self.center(u, 41, u, 96)
            self.grade(o - 78, y, o + 78)
        self.view("F", x, y, 100, (42, 38, 427, 544))
        self.view("S", side, y, 100, (457, 38, 613, 544))
        for X in (x - 137.16, x, x + 137.16):
            z = level(32.685422)
            if x != X:
                self.center(X, z - 22, X, 454)
            self.center(X - 10, z, X + 10, z)

            for j in range(6):
                u = j * math.pi / 3
                self.circ(X + 3.81 * math.cos(u), z + 3.81 * math.sin(u), 0.24, 0.1, 0)
        self.dim(x - 137.16, x, 368, 364, "13 716")
        self.dim(x, x + 137.16, 368, 364, "13 716")
        self.dim(x - 137.16, x + 137.16, 368, 337, "27 432", last=368)
        for X, ch in zip([x - 137.16, x, x + 137.16], "ABC", strict=True):
            self.label(X, 351, ch)
        for a in (-1, 1):
            u = x + 110 * a
            self.center(u, 529, u, 551)
            u = x + 182.652 * a
            self.line(u, 464, u, 471, 0.18)
        self.dim(x - 110, x + 110, 539, 552, "22 000   SHIELD WIRE CENTRES")
        self.dim(x - 182.652, x + 182.652, 472, 570, "36 530   OVERALL")
        self.dim(y, level(22.5), x - 57, 126, "22 500", True, last=x - 18)
        self.dim(level(22.5), level(39.4), x - 18, 46, "16 900", True, last=x - 183)
        self.dim(y, level(39.4), x - 79, 32, "39 400", True, last=x - 183)
        self.dim(y, level(47.18), side + 78, 623, "47 180    SHIELD CLAMP", True, last=side)
        for o in [x, side]:
            self.dim(o - 55, o + 55, y - 21, 34, "11 000")
        for z, a in [
            (47.18, side),
            (39.4, side + 13),
            (32.685422, side + 7),
            (22.5, side + 17),
            (0.0, side + 63),
            (-2.2, side + 62),
        ]:
            self.datum(601 if z <= 0 else 595, level(z), f"{z:+.3f}", a)
        self.leader(*front(-3.919, 9.7), 163, 187, 100, "LEG SPLICE  J0001", "SEE SHEET 04")
        self.leader(*front(5.5, 0.42), 318, 105, 385, "PIER LAYOUT", "SEE SHEET 03")
        self.leader(*front(1.63, 22.5), 300, 315, 356, "WAIST")
        self.leader(*front(13.716, 32.685), 395, 411, 441, "SUSPENSION", "SEE SHEET 02")
        self.leader(*front(-11, 47.18), 94, 534, 51, "SHIELD  1")
        self.leader(*front(11, 47.18), 375, 534, 416, "SHIELD  2")
        self.title(x, 24, "TRANSVERSE ELEVATION    /    LOOKING ALONG LINE", 100, 135)
        self.title(side, 24, "LONGITUDINAL ELEVATION", 100, 71)
        self.bar(49, 38, 100, 5)
        u = 728
        v = 508
        self.view(
            "P",
            u,
            v,
            200,
            (631, 469, 825, 550),
            depth=(39.26, 48),
            skip=("Stays", "Hardware", "Conductors"),
        )
        self.center(632, v, 824, v)
        self.center(u, 464, u, 550)
        for i in (-1, 1):
            self.center(u + 55 * i, v - 38, u + 55 * i, v + 38)
            self.center(u + 68.58 * i, v - 19, u + 68.58 * i, v + 19)
        self.arrow(656, 535, (0, 1), "+Y")
        self.arrow(656, 535, (1, 0), "+X")
        self.dim(u - 55, u + 55, 543, 557, "22 000")
        self.title(u, 455, "CROSSARM PLAN", 200, 50)
        self.text(643, 423, "ATTACHMENT COORDINATES", 3.4, "l", True)
        self.table(
            643,
            416,
            [40, 39, 31, 36, 34],
            [
                ("POINT", "SERVICE", "X  (mm)", "Y  (mm)", "EL  (m)"),
                *self.coordinates(),
            ],
            9,
        )
        self.text(643, 342, "ERECTION SCHEDULE", 3.4, "l", True)
        self.table(
            643,
            335,
            [23, 106, 26, 25],
            [
                ("ITEM", "DESCRIPTION", "UNIT", "QTY"),
                ("01", "EQUAL ANGLE MEMBERS", "EA", number(len(tower.pieces))),
                (
                    "02",
                    "STRUCTURAL BOLTS",
                    "EA",
                    number(sum(len(j.bolts) for j in tower.connections)),
                ),
                ("03", "V-STRING ASSEMBLIES", "SET", "3"),
                ("04", "SUSPENSION DISCS", "EA", number(counts["disc"])),
                ("05", "INSULATED STAYS", "EA", number(counts["insulated stay"])),
                ("06", "CONDUCTOR CLAMPS", "EA", number(counts["clamp"])),
                ("07", "DRILLED PIERS", "EA", number(counts["drilled pier"])),
            ],
            9,
        )
        self.notes(
            643,
            238,
            [
                "DIMENSIONS IN MILLIMETRES. ELEVATIONS IN METRES.|DATUM  0.000  IS THE MODEL "
                "GROUND PLANE.",
                "ORIGIN AT TOWER CENTRE. X IS TRANSVERSE TO LINE.|Y INCREASES ALONG THE LINE. "
                "Z IS POSITIVE UP.",
                "PHASE COORDINATES LOCATE THE CENTRE OF EACH BUNDLE.|SHIELD COORDINATES LOCATE "
                "THE CLAMP CENTRE.",
                "BOLT HEADS, ARMOUR RODS AND SMALL FITTINGS OMITTED|AT GENERAL ARRANGEMENT "
                "SCALE. WIRE ENDS ARE LOCAL.",
                "PROPOSED ARRANGEMENT FOR DESIGN REVIEW. CONFIRM SITE|LOADS, LINE ANGLE, "
                "CLEARANCES AND FOUNDATION DESIGN|BEFORE RELEASE.",
            ],
        )
        self.text(643, 145, "DRAWING REGISTER", 3.4, "l", True)
        self.table(
            643,
            138,
            [51, 129],
            [
                ("DRAWING No.", "TITLE"),
                ("PT-765-GA-01", "GENERAL ARRANGEMENT"),
                ("PT-765-DT-02", "SUSPENSION AND STAY FITTINGS"),
                ("PT-765-FD-03", "FOUNDATION SETTING OUT"),
                ("PT-765-PL-04", "LEG SPLICE COVER PLATES"),
                ("PT-765-ST-05", "STAY TERMINAL SECTIONS"),
            ],
            9,
        )
        self.bar(650, 77, 200, 10)
        self.c.showPage()

    def dt(
        self,
    ):
        self.sheet(2, "SUSPENSION AND STAY FITTINGS", "1:20   1:10", "DT")
        X = 274
        Y = 154
        z0 = 32.685422059

        def front(x, z):
            return (X + 50 * x, Y + (z - z0) * 50)

        pin = front(0, 39.2)[1]
        deck = pin + 10
        self.center(X, 105, X, 545)
        for q in (-1, 1):
            x = X + q * 4.37922965 * 50
            self.center(x, pin - 13, x, 537)
            self.line(*front(0.3 * q, 33.585422059), x, pin, 0.14, [9, 2, 2, 2])
        self.view(
            "F",
            X,
            Y - z0 * 50,
            20,
            (36, 117, 513, 520),
            only=("Stays", "Hardware", "Insulators", "Bridge", "Gussets"),
            depth=(-1.44, 1.44),
        )
        for a in (-1, 1):
            self.plus(*front(a * 4.37922965, 39.2), 4)
            self.plus(*front(0.3 * a, 33.585422059), 3)
            h = X + a * 109.48
            self.center(h, deck - 13, h, 532)
        self.dim(X - 218.9615, X + 218.9615, 523, 561, "8 758.5    UPPER PIN CENTRES")
        self.dim(X - 109.48, X, 524, 540, "2 189.6")
        self.dim(X, X + 109.48, 524, 540, "2 189.6")
        self.text(X, 568, "PHASE B", 2.9, "c", True, erase=True)
        self.dim(Y + 45, pin, X - 17, 49, "5 614.6   BETWEEN PIN LEVELS", True, last=X - 219)
        self.dim(Y, Y + 45, X - 32, 49, "900", True, last=X - 22)
        self.dim(Y, deck, X + 31, 515, "6 714.6   TO BRIDGE DATUM", True, last=510)
        for i in range(6):
            t = i * math.pi / 3
            x = X + 19.05 * math.cos(t)
            y = Y + 19.05 * math.sin(t)
            self.circ(x, y, 0.675, 0.17, 0)
            self.plus(x, y, 2.1)
        self.center(X - 43, Y, X + 44, Y)
        self.dim(X - 19.05, X + 19.05, Y - 3, Y - 42, "762")
        self.leader(*front(-3.96, 38.68), 101, 465, 170, "ADJUSTABLE LINK")
        self.leader(*front(-2.75, 36.96), 104, 347, 60, "35 DISCS", "170 PITCH")
        self.leader(*front(2.44, 36.53), 441, 312, 489, "Ø280 DISC")
        self.leader(*front(1.51, 37.35), 337, 422, 279, "INSULATED STAY", "Ø240 HOUSING")
        self.leader(*front(2.19, 39.4), 406, 470, 459, "UPPER SHOE")
        self.leader(*front(-0.512, 33.877), 209, 233, 125, "GRADING RING  660 PCD", "Ø60 TUBE")
        self.leader(*front(0.57, 32.685), 341, 129, 450, "BUNDLE SHIELD RING")
        self.leader(*front(-0.381, 32.685), 202, 132, 143, "6 TERN CONDUCTORS", "381 PITCH")
        self.leader(*front(0.3, 33.5854), 347, 196, 434, "LOWER PIN", "DETAIL  A  AND  B")
        self.leader(*front(-0.46, 34.25), 185, 273, 128, "CRANKED TERMINAL")
        self.title(X, 95, "CENTRE PHASE    /    TRANSVERSE ELEVATION", 20, 124)
        self.bar(64, 110, 20, 1)
        self.text(37, 77, "SUSPENSION SCHEDULE    /    ONE PHASE", 3.1, "l", True)
        self.table(
            37,
            71,
            [24, 70, 27, 80],
            [
                ("REF", "ITEM", "QTY", "SIZE  (mm)"),
                ("1", "V-STRING LEG", "2", "35 PITCHES AT 170"),
                ("2", "GLASS DISC", "70", "Ø280"),
                ("3", "INSULATED STAY", "4", "Ø210 CORE, 20 WALL"),
                ("4", "LOWER TERMINAL", "4", "Ø188 MAX"),
                ("5", "ARMOUR ROD", "72", "12 PER CONDUCTOR"),
            ],
            8.4,
        )
        self.notes(
            259,
            77,
            [
                "DIMENSIONS IN MILLIMETRES. CENTRE PHASE SHOWN.|OUTER STAY ANCHORS DIFFER. "
                "REFER TO MODEL FOR A AND C.",
                "A AND B SHOW THE LOWER CONNECTION. DISC STACK TRIMMED|FOR CLARITY. A PAIR OF "
                "STAYS SUPERIMPOSES IN ELEVATION.",
                "FOR TERMINAL SECTIONS REFER TO ST-05. CONFIRM LOCAL FIT,|MOVEMENT AND "
                "ELECTRICAL CLEARANCE BEFORE ISSUE.",
            ],
        )
        # Enlarged side and plan of the negative-X pair.
        u = 679
        v = 365

        def eligible(m, g, n, k, a):
            return (
                m in ("stay-B-1", "stay-B-2")
                if g == "Stays"
                else (
                    n not in ("bundle shield ring", "yoke neck", "bundle yoke", "yoke pin")
                    and a[:, 0].mean() <= 0.002
                    and (n != "disc" or a[:, 2].mean() < 34.45)
                )
            )

        groups = ("Hardware", "Stays", "Insulators")
        self.center(u, 317, u, 564)
        self.view(
            "S",
            u,
            v - 100 * 33.585422059,
            10,
            (575, 337, 781, 525),
            only=groups,
            depth=(-1.5, 0.04),
            select=eligible,
        )
        self.center(u - 84, v, u + 82, v)
        for q in (-1, 1):
            self.center(u + q * 50, v + 9, u + q * 50, v + 69)
        self.dim(u - 50, u + 50, v + 40, 553, "1 000   OFFSET CENTRES")
        self.dim(u - 33, u + 33, v + 31, 539, "660   RING PCD")
        self.dim(v - 7.6, v + 40, u - 51, 577, "476", True, last=u - 51)
        self.leader(u - 50, v + 17, 594, 428, 539, "Ø188 MAX")
        self.leader(u + 33, v + 29.1, 751, 452, 814, "Ø60 RING TUBE")
        self.leader(u + 29.65, v + 84.7, 752, 488, 816, "TAPER TO STAY")
        self.leader(u + 10, v - 7.6, 742, 337, 818, "YOKE CONNECTION")
        self.title(u, 312, "A    /    END VIEW OF LOWER FITTINGS", 10, 101)
        v = 186
        u = 704
        self.center(u - 127, v, u + 51, v)
        self.center(u, v - 69, u, v + 71)
        self.view(
            "P",
            u,
            v,
            10,
            (570, 118, 748, 258),
            only=groups,
            depth=(33.47, 34.52),
            select=lambda m, g, n, k, a: (
                eligible(m, g, n, k, a) and (g != "Stays" or k == "T") and n != "disc"
            ),
        )
        for sign in (-1, 1):
            self.center(u - 71, v + sign * 50, u + 18, v + sign * 50)
        for p0 in [-0.3, -0.105]:
            self.center(u + 100 * p0, v - 64, u + 100 * p0, v + 64)
        self.dim(u - 30, u - 10.5, v - 10, 119, "195")
        self.dim(u - 10.5, u, 119, 104, "105", external=True)
        self.dim(v - 50, v, u + 13, 741, "500", True)
        self.dim(v, v + 50, u + 13, 741, "500", True)
        self.dim(v - 33, v + 33, u - 52, 590, "660", True)
        self.leader(u - 23, v + 50, 646, 263, 565, "STAY  B-2")
        self.leader(u - 23, v - 50, 645, 122, 570, "STAY  B-1")
        self.leader(u - 77, v, 606, 212, 541, "GRADING RING")
        self.leader(u - 30, v, 766, 204, 811, "PIN AXIS")
        self.leader(u - 10.5, v - 18, 762, 137, 817, "Ø156 AT SEAT")
        self.title(674, 87, "B    /    LOWER TERMINALS IN PLAN", 10, 95)
        self.text(466, 76, "MINIMUM STATIC SURFACE GAP  (mm)", 3, "l", True)
        self.table(
            466,
            70,
            [36, 57, 59],
            [
                ("PHASE", "STAY TO DISC", "STAY TO RING"),
                *self.gaps(),
            ],
            8.4,
        )
        self.text(466, 29, "UNDEFLECTED MODEL. NO ALLOWANCE FOR TOLERANCES.", 2.35)
        self.text(466, 23, "THESE DISTANCES ARE NOT ELECTRICAL RATINGS.", 2.35)
        self.c.showPage()

    def fd(
        self,
    ):
        self.sheet(3, "FOUNDATION SETTING OUT", "1:50   1:10", "FD")
        x = 200
        y = 412
        self.view("P", x, y, 50, (50, 270, 350, 555), only=("Grounding", "Foundations"))
        for dy in (-110, 0, 110):
            self.center(49, y + dy, 352, y + dy)
        for dx in (-110, 0, 110):
            self.center(x + dx, 276, x + dx, 546)
        self.line(90, 302, 310, 522, 0.15, [3, 2])
        self.line(90, 522, 310, 302, 0.15, [3, 2])
        for i, (dx, dy) in enumerate([(-110, -110), (-110, 110), (110, -110), (110, 110)], 1):
            a = x + dx
            b = y + dy
            inside = 1 if dx < 0 else -1
            self.circ(a, b, 13.6, 0.49, None)
            self.plus(a, b, 4)
            self.text(a + inside * 27, b + 7, "P" + str(i), 3.2, "c", True)
            self.text(a + inside * 27, b - 8, f"J{3 * i - 1:04}", 2.55, "c")
            self.text(a - 7, b + (-25.5 if dy < 0 else 21.0), "E" + str(i), 2.4, "r")
        self.label(x, y, "O")
        self.text(241, 455, "15 556.3   DIAGONAL", 2.6, "c", rotation=45, erase=True)
        self.dim(90, 200, 537, 552, "5 500")
        self.dim(200, 310, 537, 552, "5 500")
        self.dim(90, 310, 537, 568, "11 000")
        self.dim(302, 412, 73, 57, "5 500", True)
        self.dim(412, 522, 73, 57, "5 500", True)
        self.dim(302, 522, 73, 40, "11 000", True)
        self.dim(412, 522, 330, 345, "5 500", True)
        self.dim(302, 412, 330, 345, "5 500", True)
        self.arrow(258, 477, (0, 1), "+Y")
        self.arrow(258, 477, (1, 0), "+X")
        self.title(x, 259, "PIER CENTRES    /    PLAN", 50, 66)
        # Lower transverse framing at negative Y.
        y = 95
        self.center(200, 39, 200, 235)
        self.grade(55, y, 345)
        self.view(
            "F",
            200,
            y,
            50,
            (50, 44, 350, 232),
            only=(
                "BodyBracing",
                "Legs",
                "Foundations",
                "Gussets",
                "Reinforcement",
                "Grounding",
                "AntiClimb",
            ),
            depth=(-7, -2),
        )
        for j in [-1, 1]:
            a = 200 + 110 * j
            self.center(a, 43, a, 125)
            self.text(
                a + 16 * j, 108, "P1" if j == -1 else "P3", 2.8, "r" if j == -1 else "l", True
            )
        self.dim(90, 310, 51, 38, "11 000")
        self.dim(51, 95, 75, 48, "2 200", True)
        self.title(200, 23, "PIERS  P1  AND  P3    /    TRANSVERSE ELEVATION", 50, 128)
        self.datum(341, 95, "0.000", 325)
        self.datum(341, 51, "-2.200", 325)
        # P1 viewed along negative X. Display the embedded part dashed.
        xx = 544
        yy = 362
        self.view(
            "S",
            xx + 550,
            yy,
            10,
            (397, yy + 42, 640, 551),
            only=("Grounding", "Legs"),
            depth=(-6, -5),
        )
        self.view(
            "S", xx + 550, yy, 10, (387, yy - 54, 640, yy + 42), only=("Grounding",), depth=(-6, -5)
        )
        self.grade(391, yy, 646)
        self.rect(xx - 68, yy - 220, 136, 262, 0.53, True)
        self.center(xx, yy - 231, xx, yy + 196)
        for i in (-1, 1):
            self.line(
                xx + i * 10,
                yy,
                xx + i * 10 + 42 * (5.5 - 3.91866667) / 9.7,
                yy + 42,
                0.18,
                [3.5, 1.8],
            )
        self.plus(xx, yy, 3.5)
        self.line(xx - 68, yy, xx + 68, yy, 0.14, [9, 1.6, 1.6, 1.6])
        for xk, yk in [
            (xx - 18, yy - 24),
            (xx + 26, yy - 131),
            (xx - 46, yy - 146),
            (xx + 34, yy - 52),
            (xx - 29, yy - 190),
            (xx + 12, yy - 92),
            (xx + 39, yy - 189),
            (xx - 35, yy - 60),
            (xx - 6, yy - 110),
        ]:
            self.path([(xk - 2, yk), (xk + 1.5, yk - 1.8), (xk + 2.1, yk + 1.6)], 0.14, True)
            self.circ(xk + 6, yk + 6, 0.53, 0.12, None)
            self.circ(xk - 4, yk - 3, 0.24, 0.13, 0)
        self.datum(625, yy + 42, "+0.420", 612)
        self.datum(625, yy, "0.000", 612)
        self.datum(625, yy - 220, "-2.200", 612)
        self.dim(xx - 68, xx + 68, yy - 220, 121, "Ø1 360")
        self.dim(yy - 220, yy, xx - 68, 450, "2 200   EMBEDMENT", True)
        self.dim(yy, yy + 42, xx - 68, 450, "420", True)
        self.dim(yy - 220, yy + 42, xx + 68, 660, "2 620", True)
        self.dim(xx - 123, xx, yy - 47, yy - 79, "1 230", last=yy - 75)
        self.dim(317, 376, 420, 398, "590", True)
        self.leader(421, 330, 399, 283, 373, "Ø19  E1")
        self.leader(564, 441, 599, 461, 653, "LEG  LE001")
        self.leader(544 + 17.4, 522, 599, 551, 660, "BOND PLATE")
        self.leader(526, 405, 461, 454, 386, "BONDING LEAD")
        self.leader(581, 217, 624, 190, 651, "P1")
        self.title(xx, 97, "P1    /    LONGITUDINAL ELEVATION", 10, 94)
        self.bar(416, 51, 10, 1)
        self.text(682, 559, "SETTING OUT COORDINATES  (mm)", 3.15, "l", True)
        self.table(
            682,
            550,
            [30, 35, 36, 41],
            [
                ("PIER", "X", "Y", "JOINT"),
                ("P1", "-5 500", "-5 500", "J0002"),
                ("P2", "-5 500", "+5 500", "J0005"),
                ("P3", "+5 500", "-5 500", "J0008"),
                ("P4", "+5 500", "+5 500", "J0011"),
            ],
            9.4,
        )
        self.text(682, 482, "ROD CENTRES  (mm)", 3.15, "l", True)
        self.table(
            682,
            474,
            [30, 35, 36, 41],
            [
                ("ROD", "X", "Y", "PIER"),
                ("E1", "-5 384.8", "-6 730", "P1"),
                ("E2", "-5 384.8", "+6 730", "P2"),
                ("E3", "+5 468.8", "-6 730", "P3"),
                ("E4", "+5 468.8", "+6 730", "P4"),
            ],
            9.4,
        )
        self.notes(
            682,
            400,
            [
                "DIMENSIONS IN MILLIMETRES. ELEVATIONS IN|METRES FROM PROPOSED GROUND LEVEL.",
                "USE PIER CENTRES FOR SETTING OUT. THE|11 200 NOMINAL BASE IS NOT THE GRID "
                "SPACING.",
                "ORIGIN O IS THE STRUCTURE CENTRE. VERIFY|BOTH DIAGONALS AND THE LINE BEARING.",
                "GROUND ROD EXTENTS ARE MODELLED FROM|EL -0.450 TO +0.140. VERIFY ELECTRODE "
                "SYSTEM|AGAINST SOIL AND FAULT STUDIES.",
                "PROPOSED GEOMETRY ONLY. NO SITE SURVEY,|REINFORCEMENT CAGE, ANCHORAGE "
                "OR|CONSTRUCTION TOLERANCES ARE SPECIFIED.",
                "CONFIRM SOIL RESISTANCE, WATER TABLE,|EMBEDMENT AND LOAD COMBINATIONS "
                "BEFORE|DETAILED FOUNDATION DESIGN.",
            ],
        )
        self.text(682, 263, "PIER GEOMETRY    /    ALL FOUR", 3.15, "l", True)
        self.table(
            682,
            255,
            [85, 57],
            [
                ("PARAMETER", "NOMINAL"),
                ("DIAMETER", "1 360 mm"),
                ("PROJECTION", "420 mm"),
                ("EMBEDMENT", "2 200 mm"),
                ("TOE LEVEL", "-2.200 m"),
                ("GROSS VOLUME PER PIER", "3.806 m³"),
            ],
            9.4,
        )
        self.bar(689, 126, 50, 5)
        self.c.showPage()

    def pl(
        self,
    ):
        self.sheet(4, "LEG SPLICE COVER PLATES", "1:2", "PL")

        j = next(j for j in tower.connections if j.mark == "J0001")
        for index, base in enumerate([455, 329, 203, 77]):
            part = tower.components["splice-plate-" + str(index + 1)]
            p = part.shapes[0]
            a, b, _e, d = map(xyz, p.first)
            xDir = b - a
            yDir = d - a
            L = np.linalg.norm(xDir)
            B = np.linalg.norm(yDir)
            xDir /= L
            yDir /= B
            pts = []
            for h in j.holes:
                if h.part != part.mark:
                    continue
                m = (xyz(h.start) + xyz(h.end)) / 2 - a
                pts.append(
                    (
                        round(m @ xDir * 1000, 3),
                        round(m @ yDir * 1000, 3),
                        round(h.diameter.si * 1000, 3),
                    )
                )
            cols = sorted(set(i[0] for i in pts))
            rows = sorted(set(i[1] for i in pts))
            w = round(B * 1e3)
            length = round(L * 1e3)
            if length != 1220 or len(pts) != 16 or any(p[2] != 26 for p in pts):
                raise ValueError(f"revise splice annotations for {part.mark}")
            if not math.isclose(np.linalg.norm(xyz(p.last[0]) - a) * 1000, 16):
                raise ValueError(f"revise plate thickness for {part.mark}")
            x = 41
            top = base + w * 0.5
            end = x + length * 0.5
            self.rect(x, base, length * 0.5, w * 0.5, 0.5)
            for r in rows:
                self.center(x - 4, base + r / 2, end + 5, base + r / 2)
            for u in cols:
                self.center(x + u / 2, base - 4, x + u / 2, top + 3.5)
            self.center(x + 305, base - 6, x + 305, top + 5)
            for u, v, diam in pts:
                self.circ(x + u / 2, base + v / 2, diam / 4, 0.35, None)
                self.plus(x + u / 2, base + v / 2, 1.5)
            for i, q in enumerate(cols):
                if i in (1, 2, 5, 6):
                    self.line(x + q / 2, top + 4, x + q / 2, top + 13, 0.16)
            for a, b in zip(
                [0, cols[0], cols[3], cols[4], cols[7]],
                [cols[0], cols[3], cols[4], cols[7], 1220],
                strict=True,
            ):
                self.dim(
                    x + a / 2,
                    x + b / 2,
                    top + 2,
                    top + 11,
                    "3 x 90 = 270" if b - a == 270 else f"{b - a:g}",
                )
            self.dim(x, end, top + 1, top + 24, "1 220")
            for a, b in zip([0, *rows], [*rows, w], strict=True):
                self.dim(base + a / 2, base + b / 2, end, 665, f"{b - a:g}", True)
            self.dim(base, top, end, 678, str(w), True)
            self.label(x + 253, base + w * 0.25, str(index + 1))
            txt = "OUTSIDE" if index % 2 == 0 else "INSIDE"
            flat = "A" if index < 2 else "B"
            self.text(
                x + 264,
                base + w * 0.25 - 1.7,
                f"FLAT {flat}    /    {txt} COVER",
                3.35,
                "l",
                True,
                erase=True,
            )
            self.leader(
                x + cols[3] / 2 + 4.596,
                base + rows[1] / 2 + 4.596,
                x + cols[3] / 2 + 22,
                base + rows[1] / 2 + 12,
                x + cols[3] / 2 + 71,
                "16 HOLES  Ø26",
            )
        self.text(696, 564, "PLATE SCHEDULE   /   J0001", 3.15, "l", True)
        self.table(
            696,
            556,
            [19, 27, 56, 26],
            [
                ("REF", "FLAT", "SIZE  (mm)", "QTY"),
                ("1", "A", "1220 x 183 x 16", "1"),
                ("2", "A", "1220 x 160 x 16", "1"),
                ("3", "B", "1220 x 183 x 16", "1"),
                ("4", "B", "1220 x 160 x 16", "1"),
            ],
            9,
        )
        self.text(696, 488, "FASTENER SCHEDULE", 3.15, "l", True)
        self.table(
            696,
            480,
            [72, 56],
            [
                ("ITEM", "VALUE"),
                ("BOLT", "M24 x 3"),
                ("GRIP", "57 mm"),
                ("HOLE", "Ø26 mm"),
                ("BOLTS PER SPLICE", "32"),
            ],
            9,
        )
        self.notes(
            696,
            412,
            [
                "DIMENSIONS IN MILLIMETRES.|PLATES DRAWN IN THEIR OWN PLANE.",
                "APPLIES TO THE J0001 CONNECTION|OF LE001 AND LE002 AT EL +9.700.",
                "REFERENCES 1 TO 4 ARE MODEL PARTS|SPLICE-PLATE-1 TO SPLICE-PLATE-4.",
                "MATCH THE TOP LONG EDGES IN EACH|PAIR. HOLES ALIGN THROUGH THE TWO|COVERS AND "
                "25 mm ANGLE LEG.",
                "FLAT B HOLE GROUPS SHIFT BY 45 mm|AWAY FROM THE SPLICE CENTRELINE|RELATIVE TO "
                "FLAT A.",
                "PROPOSED MATERIAL FOR COVERS|AND BOLTS, 350 MPa YIELD AND|450 MPa ULTIMATE. "
                "GRADE, FINISH|AND INSTALLATION TO BE VERIFIED.",
                "CHECK SLEEVE CLEARANCE, BEARING,|WRENCH ACCESS AND REQUIRED|TOLERANCES BEFORE "
                "SHOP RELEASE.",
            ],
        )
        self.text(696, 226, "ADJOINING MEMBERS", 3.15, "l", True)
        self.table(
            696,
            218,
            [37, 91],
            [("MARK", "ANGLE  (mm)"), ("LE001", "203 x 203 x 25"), ("LE002", "225 x 225 x 25")],
            9.4,
        )
        self.bar(702, 126, 2, 0.2)
        self.title(346, 42, "DEVELOPED VIEWS    /    DRILLING PATTERNS AT J0001", 2, 141)
        self.text(
            41, 23, "VIEWED NORMAL TO EACH COVER. LONGITUDINAL CENTRE AT 610 FROM EITHER END.", 2.65
        )
        self.c.showPage()

    def stay(self):
        """Dimension the selected part at full CAD fidelity, including its hidden edges."""
        self.sheet(5, "STAY TERMINAL SECTIONS", "1:4   1:2", "ST")
        item = tower.components["stay-B-1"]
        barrel, lower, upper = item.shapes
        end, shoe = item.attachment.ends
        scene = drawing.scene(tower, tolerance=units.mm(0.15)).select(mark=item.mark)
        front = scene.project("front", cut=units.mm(-350))
        side = scene.project("side")
        z = barrel.start.height.to(units.mm)

        def plot(view, bounds, origin, sc, *, section=False):
            x, y, w, h = bounds
            self.c.saveState()
            clip = self.c.beginPath()
            clip.rect(x, y, w, h)
            self.c.clipPath(clip, stroke=0)
            for edges, weight, dash in (
                [(view.section, 0.55, [])]
                if section
                else [(view.hidden, 0.18, [3, 1]), (view.visible, 0.38, [])]
            ):
                self.c.setDash(dash)
                for edge in edges:
                    points = [
                        (x + w / 2 + (a - origin[0]) / sc, y + h / 2 + (b - origin[1]) / sc)
                        for a, b in edge
                    ]
                    if len(points) > 1:
                        self.path(points, weight)
            self.c.restoreState()

        self.text(38, 563, "B-1     /     LOWER TERMINAL AND INSULATING HOUSING", 4.2, "l", True)
        plot(front, (45, 209, 250, 330), (-350, z + 1250), 4)
        plot(side, (318, 209, 235, 330), (-250, z + 1250), 4)
        self.title(168, 196, "FRONT ELEVATION", 4, 72)
        self.title(436, 196, "RIGHT ELEVATION", 4, 72)
        self.dim(170 + (350 - 230) / 4, 170 + (350 - 105) / 4, 279, 233, "125")
        self.dim(435.5 + (250 - 500) / 4, 435.5 + (250 - 31) / 4, 264, 234, "469")
        self.dim(374 + (824 - 1250) / 4, 374 + (1300 - 1250) / 4, 475, 536, "476", True)
        self.leader(222, 280, 174, 252, 66, "SEAT FACE")
        self.leader(122, 482, 170, 510, 255, "HOUSING")
        self.leader(369, 411, 424, 457, 519, "TAPERED END")
        self.center(410.5, 224, 410.5, 299)
        self.text(407, 302, "C", 3, "c", True)
        self.text(407, 218, "C", 3, "c", True)
        self.line(30, 182, 563, 182, 0.25)
        self.text(39, 166, "C-C    /    CUT AT Y = -350", 3.6, "l", True)
        plot(front, (44, 45, 140, 111), (-105, z + 824), 2, section=True)
        # Hatch the material cut by the C-C plane, clipped to its outline.
        self.c.saveState()
        clip = self.c.beginPath()
        clip.rect(44, 45, 140, 111)
        self.c.clipPath(clip, stroke=0)
        clip = self.c.beginPath()
        for edge in front.section:
            clip.moveTo(114 + (edge[0][0] + 105) / 2, 100.5 + (edge[0][1] - z - 824) / 2)
            for a, b in edge[1:]:
                clip.lineTo(114 + (a + 105) / 2, 100.5 + (b - z - 824) / 2)
            clip.close()
        self.c.clipPath(clip, stroke=0)
        for a in range(-80, 170, 4):
            self.line(a, 44, a + 125, 169, 0.15)
        self.c.restoreState()
        self.center(61, 100.5, 167, 100.5)
        self.center(114, 49, 114, 152)
        self.title(114, 31, "SECTION C-C", 2, 64)
        self.text(210, 164, "TERMINAL DATUMS", 3.3, "l", True)
        self.table(
            210,
            155,
            [65, 51, 51, 51, 51],
            [
                ("POINT", "X", "Y", "Z", "DIAMETER"),
                *(
                    (
                        label,
                        *(f"{v:.1f}" for v in xyz(lower.path[k]) * 1000),
                        number(2 * lower.radii[k].to(units.mm)),
                    )
                    for label, k in (
                        ("SEAT", 0),
                        ("BEND 1", 1),
                        ("BEND 2", 2),
                        ("ELBOW", 3),
                        ("NECK", -1),
                    )
                ),
            ],
            11,
        )
        self.notes(
            210,
            76,
            [
                "COORDINATES IN MILLIMETRES FROM STRUCTURE ORIGIN.|DIAMETERS AT THE INDICATED "
                "PATH STATIONS.",
                "PROJECTED FROM STAY-B-1. UPPER LENGTH OMITTED.|HIDDEN EDGES DASHED. SECTION "
                "NORMAL TO THE LINE.",
            ],
        )
        self.line(565, 80, 565, 564, 0.25)
        self.text(581, 557, "END CONNECTIONS", 3.6, "l", True)
        self.table(
            581,
            547,
            [91, 62, 62],
            [
                ("ITEM  (mm)", "LOWER", "UPPER"),
                *(
                    (
                        label,
                        number(getattr(end, k).to(units.mm)),
                        number(getattr(shoe, k).to(units.mm)),
                    )
                    for label, k in (
                        ("PIN DIAMETER", "pin"),
                        ("LUG THICKNESS", "bearing"),
                        ("WELD THROAT", "throat"),
                    )
                ),
            ],
            11,
        )
        self.text(581, 468, "UPPER SHOE    /    FRONT", 3.5, "l", True)
        x, _y, h = xyz(upper.path[-1]) * 1000
        plot(front, (581, 277, 231, 175), (x, h - 110), 2)
        self.title(696, 261, "BRIDGE END", 2, 67)
        self.notes(
            582,
            237,
            [
                "DIMENSIONS IN MILLIMETRES. STAY-B-1 SHOWN. CHECK EACH ANCHOR|AGAINST ITS "
                "MARKED LOCATION BEFORE DETAILING.",
                "END DATA ARE PROPOSED ANALYSIS INPUTS. PIN AND LUG DETAILS,|WELD PREPARATION "
                "AND TOLERANCES REQUIRE SHOP DESIGN.",
                "TERMINAL PATHS TRANSFER THE AXIAL FORCE WITH LOCAL BENDING.|VERIFY STRESS "
                "CONCENTRATIONS AND END ARTICULATION.",
                "CONFIRM REQUIRED DRY ARC AND WET FLASHOVER PERFORMANCE|WITH THE SUPPLIER. SEE "
                "DT-02 FOR INSTALLED GAPS.",
            ],
        )
        self.bar(582, 109, 2, 0.2)
        self.c.showPage()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=Path("dist/structural/Patagotitan-A1.pdf"))
    args = cli.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheets = Patagotitan(args.out)
    sheets.ga()
    sheets.dt()
    sheets.fd()
    sheets.pl()
    sheets.stay()
    sheets.save()
    print(args.out)
