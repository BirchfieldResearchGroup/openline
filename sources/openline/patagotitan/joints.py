"""Capture the joint and fastener operations in the pinned lattice build.

Keep references to braces until placement assigns piece marks. The two sides
of a face identify the actual chord axes. A leg is the one exception where a
single side is made from two scheduled angles, split at the specified splice.
"""

from itertools import groupby

import numpy as np


class Joints:
    def __init__(self):
        self.rows = []

    def add(self, name, at, members, solids, bolts=(), *, groups=None):
        if groups is None:
            groups = [(bolts, [member for member, _ in members], solids)]
        self.rows.append((name, at, members, solids, groups))

    def records(self, parts):
        used = [n for *_, groups in self.rows for bolts, _, _ in groups for n in bolts]
        if sorted(used) != list(range(parts.counts["bolt"])):
            raise ValueError("a fastener is missing or used at more than one joint")
        for i, (name, at, members, solids, groups) in enumerate(self.rows, 1):
            yield [
                f"J{i:04d}",
                name,
                at,
                [[member["mark"], end] for member, end in members],
                [parts.solids[id(solid)] for solid in solids],
                [
                    [
                        [f"bolt-{n + 1}" for n in bolts],
                        [member["mark"] for member in pieces],
                        [parts.solids[id(solid)] for solid in items],
                    ]
                    for bolts, pieces, items in groups
                    if bolts
                ],
            ]


def lattice(source, joints):
    source_foundation = source.foundation

    class Survey(source.Lattice):
        def __init__(self, model):
            super().__init__(model)
            model.fasteners = self.bolts
            self.axes = {}
            self.legs = {}
            self.plan = []
            self.horizontals = {}
            self.plan_index = 0
            self.head_index = 0
            self.waist_index = 0
            model.footing_bolts = set()
            self.fork_heads = []
            self.bottom = []
            self.direct = None

        def _angle(self, q0, q1, u, v, b, t, group, role, wp):
            super()._angle(q0, q1, u, v, b, t, group, role, wp)
            member = self.m.members[-1]
            member["dimensions"] = [b, t]
            if role == "chord":
                self.axes[tuple(wp[0]), tuple(wp[1])] = member
                if group == "Fork" and wp[1][2] == self.m.p.z_bridge:
                    self.fork_heads.append(member)
                if group == "Bridge" and wp[0][2] == self.m.p.z_bridge:
                    self.bottom.append(member)

        def _place_brace(self, br):
            super()._place_brace(br)
            br["mark"] = self.m.members[-1]["mark"]

        def brace(self, n0, n1, *args):
            br = super().brace(n0, n1, *args)
            if br["group"] == "BodyBracing":
                # The first brace built on each face is its K-panel horizontal.
                sign = np.sign(n0.face.n[:2]).astype(int)
                self.horizontals.setdefault(tuple(sign), br)
            return br

        def _connect(self, node):
            if not node.ends:
                return
            a, b = len(self.m.solids), len(self.bolts)
            super()._connect(node)
            members = [(br, ("start", "end")[end]) for br, end, _ in node.ends]
            members.extend((br, "through") for br in node.thr)
            chord = None
            if node.chord:
                ((side, station),) = (key for key, n in node.face.nodes.items() if n is node)
                axis = getattr(node.face, side)
                key = tuple(axis[0]), tuple(axis[1])
                if key in self.legs:
                    lower, upper, split = self.legs[key]
                    chord = lower if station < split else upper
                else:
                    chord = self.axes[key]
                members.append((chord, "through"))
            plates = self.m.solids[a:]
            groups = list(self.brace_groups(node, chord, plates, b))
            joints.add("brace joint", node.pos, members, plates, groups=groups)

        def brace_groups(self, node, chord, plates, first):
            """The generator bolts brace ends first, then the chord, then through braces."""
            gusset = [plate for plate in plates if plate[2] == "gusset"]
            fillers = iter(plate for plate in plates if plate[2] == "filler plate")

            def on_chord(index):
                # Inside bolts start at the gusset (-t) or outer flange (0).
                # Outside bolts always include the flange in their grip.
                return chord is not None and self.bolts[index][2] >= 0

            for brace, *_ in node.ends:
                indices = range(first, first + brace["nb"])
                for flange, group in groupby(indices, on_chord):
                    yield list(group), [brace, chord] if flange else [brace], gusset
                first = indices.stop
            last = len(self.bolts) - 2 * len(node.thr)
            if first < last:
                if chord is None or not gusset:
                    raise ValueError("unexpected gusset-to-chord bolts")
                yield range(first, last), [chord], gusset
            for brace in node.thr:
                extra = [next(fillers)] if brace["layer"] == "out" and gusset else []
                yield [last, last + 1], [brace], gusset + extra
                last += 2

        def cross(self, inner, outer):
            super().cross(inner, outer)
            p, normal, *_ = self.bolts[-1]
            face = inner["n0"].face
            self.m.solid_cyl(p, p - normal * (face.t + face.tg), 0.026, "Gussets", "ring filler")
            joints.add(
                "crossing",
                p,
                [(inner, "through"), (outer, "through")],
                [self.m.solids[-1]],
                [len(self.bolts) - 1],
            )

        def splice(self, p0, p1, u, v, b, t, fraction, *args):
            a, k = len(self.m.solids), len(self.bolts)
            super().splice(p0, p1, u, v, b, t, fraction, *args)
            lower, upper = self.m.members[-2:]
            if upper["group"] == "Legs":
                self.legs[tuple(p0), tuple(p1)] = (lower, upper, fraction)
                name, members = "leg splice", [(lower, "end"), (upper, "start")]
            else:
                # The elbow plates are entirely above the bend on one continuous angle.
                name, members = "elbow plates", [(upper, "through")]
            joints.add(
                name,
                p0 + fraction * (p1 - p0),
                members,
                self.m.solids[a:],
                range(k, len(self.bolts)),
            )

        def strut(self, p0, p1, *args, **kwargs):
            a, k = len(self.m.solids), len(self.bolts)
            super().strut(p0, p1, *args, **kwargs)
            member = self.m.members[-1]
            if len(self.bolts) > k:
                for i, end in enumerate(("start", "end")):
                    joints.add(
                        "strut clip",
                        (p0, p1)[i],
                        [(member, end)],
                        [self.m.solids[a + 1 + i]],
                        [k + 2 * i, k + 2 * i + 1],
                    )
            elif len(self.plan) < 4:
                self.plan.append((member, k))

        def footing(self, model, params, at, *args):
            a, b, c = len(model.solids), len(self.bolts), len(model.fittings)
            source_foundation(model, self, params, at, *args)
            lower = model.members[-2]
            joints.add("footing", at, [(lower, "start")], model.solids[a:], [])
            bolts = range(b, len(self.bolts))
            model.footing_bolts.update(bolts)
            point = np.mean([self.bolts[k][0] for k in bolts], axis=0)
            parts = [mesh for mesh, *_ in model.fittings[c:]]
            joints.add("leg bond", point, [(lower, "through")], parts, bolts)

        def plate_solid(self, p, off, group, name, *args):
            super().plate_solid(p, off, group, name, *args)
            self.direct = None
            plate = self.m.solids[-1]
            if name == "hanger plate":
                # Each hanger beam has two channels. Its eight bolts are emitted
                # between the channel solids and the plate.
                a, b = self.m.solids[-3:-1]
                if a[2] != "hanger channel" or b[2] != "hanger channel":
                    raise ValueError("unexpected hanger geometry")
                k = len(self.bolts)
                joints.add(
                    "hanger", np.mean(p, axis=0) + off / 2, [], [a, b, plate], range(k - 8, k)
                )
                return
            if name not in ("plan gusset", "waist plate", "fork head plate"):
                return
            self.direct = []
            if name == "plan gusset":
                # Plan struts and their gussets share the same cyclic order.
                left, i = self.plan[self.plan_index - 1]
                right, j = self.plan[self.plan_index]
                self.plan_index += 1
                point = right["p0"]
                if not np.array_equal(point, left["p1"]):
                    raise ValueError("unexpected plan strut order")
                horizontal = self.horizontals[tuple(np.sign(point[:2]).astype(int))]
                members = [(left, "end"), (right, "start"), (horizontal, "through")]
                self.direct.extend([i + 2, i + 3, j, j + 1])
            elif name == "waist plate":
                # Center, left, right on each pair of waist horizontals.
                point = np.mean(p, axis=0) + off / 2
                end = ("through", "start", "end")[self.waist_index % 3]
                self.waist_index += 1
                members = [(member, end) for member in self.m.members[-2:]]
            else:
                # Upper fork chords and their head plates share the same loop order.
                fork = self.fork_heads[self.head_index]
                self.head_index += 1
                (bridge,) = (br for br in self.bottom[:2] if br["p0"][1] * off[1] > 0)
                point = fork["p1"]
                members = [(fork, "end"), (bridge, "through")]
            joints.add(name, point, members, [plate], self.direct)

        def bolt(self, *args):
            if self.direct is not None:
                self.direct.append(len(self.bolts))
            super().bolt(*args)

    return Survey
