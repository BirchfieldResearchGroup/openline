"""Principal-axis bending and interaction within one unbraced panel."""

from __future__ import annotations

import math
from itertools import product

from openline import units as u
from openline.materials import Material
from openline.mechanical.results import Forces, MemberResult, Segment
from openline.records import Record
from openline.structures.schedule import Piece

from .._validation import fraction, positive
from ..results import Check, Inputs, Value


class Bending(Record):
    """Principal-axis design data, always major then minor, for one unbraced panel."""

    moments: tuple[u.Moment, u.Moment] | None = None
    """Section 3.14 allowable moments. Omission affirms full effectiveness and lateral support."""
    lengths: tuple[u.Length, u.Length] | None = None
    """Effective lengths for Euler amplification in compression."""
    direct: bool = False
    """Permit a project interaction using solved second-order moments without amplification."""
    cm: tuple[float, float] | None = None
    """Section 3.12 moment coefficients for the cases being checked."""

    def __post_init__(self) -> None:
        if type(self.direct) is not bool:
            raise ValueError("specify whether direct checks are allowed")
        for pair in (self.moments, self.lengths, self.cm):
            if pair is not None and len(pair) != 2:
                raise ValueError("give both principal axes, major then minor")
        if self.moments is not None:
            positive(u.Moment, *self.moments)
        if self.lengths is not None:
            positive(u.Length, *self.lengths)
        if self.cm is not None:
            for c in self.cm:
                fraction(c)
                if c > 1:
                    raise ValueError("Cm cannot exceed 1")


class Cut(Record, kw_only=False):
    segment: Segment
    station: u.Length

    @property
    def forces(self) -> Forces:
        return self.segment.at(self.station)


def end_cuts(member: MemberResult) -> tuple[Cut, ...]:
    return tuple(Cut(s, x) for s in member.segments for x in (s.start, s.end))


class Panel(Record):
    """One design panel, independent of the analysis mesh."""

    case: str
    result: MemberResult
    angle: float

    def row(
        self,
        rule: str,
        clause: str,
        demand: Value | None = None,
        resistance: Value | None = None,
        *,
        cut: Cut | None = None,
        reason: str | None = None,
        inputs: Inputs = (),
        applicable: bool = True,
        strict: bool = False,
    ) -> Check:
        return Check(
            kind="member",
            mark=self.result.mark,
            case=self.case,
            rule=rule,
            clause=clause,
            demand=demand,
            resistance=resistance,
            reason=reason,
            applicable=applicable,
            strict=strict,
            station=cut.station if cut else None,
            forces=cut.forces if cut else None,
            side=("before" if cut.station == cut.segment.end else "after") if cut else None,
            inputs=inputs,
        )

    def axes(self, cut: Cut) -> tuple[float, float]:
        c, s = math.cos(self.angle), math.sin(self.angle)
        f = cut.forces
        return (c * f.moment_y.si + s * f.moment_z.si, -s * f.moment_y.si + c * f.moment_z.si)

    def peaks(self, *, ends: bool = False) -> tuple[Cut, Cut]:
        if ends:
            cuts = end_cuts(self.result)
            cuts = (cuts[0], cuts[-1])
        else:
            c, s = math.cos(self.angle), math.sin(self.angle)
            cuts = tuple(
                Cut(segment, x)
                for segment in self.result.segments
                for y, z in ((c, s), (-s, c))
                for x in segment.extrema(moment_y=y, moment_z=z)
            )
        return (
            max(cuts, key=lambda p: abs(self.axes(p)[0])),
            max(cuts, key=lambda p: abs(self.axes(p)[1])),
        )

    def interaction(self, moments: tuple[u.Moment, u.Moment], limit: u.Force | None) -> Check:
        # The absolute moment sum is the maximum of four linear projections.
        # Find their exact stationary points on each side of any point load.
        c, s = math.cos(self.angle), math.sin(self.angle)
        ma, mb = (m.si for m in moments)
        inv = 1 / limit.si if limit else 0.0

        def ratio(p: Cut) -> float:
            a, b = self.axes(p)
            return max(0.0, p.forces.axial.si) * inv + abs(a) / ma + abs(b) / mb

        candidates: dict[Cut, None] = {}
        for seg in self.result.segments:
            for sign_a, sign_b in product((-1, 1), repeat=2):
                a, b = sign_a / ma, sign_b / mb
                for x in seg.extrema(axial=inv, moment_y=c * a - s * b, moment_z=s * a + c * b):
                    candidates[Cut(seg, x)] = None
            if seg.first.axial.si * seg.last.axial.si < 0:
                factor = seg.first.axial.si / (seg.first.axial.si - seg.last.axial.si)
                candidates[Cut(seg, seg.start + (seg.end - seg.start) * factor)] = None
        cut = max((p for p in candidates if not limit or p.forces.axial.si >= 0), key=ratio)
        inputs: Inputs = (("Major resistance", moments[0]), ("Minor resistance", moments[1]))
        if limit:
            inputs = (*inputs, ("Tension resistance", limit))
        return self.row(
            "Tension and bending" if limit else "Biaxial bending",
            "3.13-1" if limit else "3.14",
            ratio(cut),
            1.0,
            cut=cut,
            inputs=inputs,
        )

    def compression(
        self,
        cut: Cut,
        limit: u.Force,
        moments: tuple[u.Moment, u.Moment],
        bend: Bending,
        piece: Piece,
        grade: type[Material],
        second_order: bool,
    ) -> list[Check]:
        p = -cut.forces.axial
        ma, mb = (m.si for m in moments)
        py = u.n(piece.section.area.si * grade.yield_strength.si)
        base: Inputs = (
            ("Compression", p),
            ("Axial station", cut.station),
            ("Major resistance", moments[0]),
            ("Minor resistance", moments[1]),
        )
        ends = self.peaks(ends=True)
        a, b = abs(self.axes(ends[0])[0]), abs(self.axes(ends[1])[1])
        # Section 3.12 prescribes the two panel peaks separately. Report their
        # stations, never a fictitious simultaneous cut assembled from them.
        rows = [
            self.row(
                "Compression and end moments",
                "3.12-2",
                p.si / py.si + a / ma + b / mb,
                1.0,
                inputs=(
                    *base,
                    ("Yield load", py),
                    ("Major end moment", u.n_m(a)),
                    ("Major station", ends[0].station),
                    ("Minor end moment", u.n_m(b)),
                    ("Minor station", ends[1].station),
                ),
            )
        ]
        direct = second_order and bend.direct
        if (
            (second_order and not direct)
            or bend.lengths is None
            or (bend.cm is None and not direct)
        ):
            why = (
                "Amplification requires first-order moments"
                if second_order and not direct
                else "Specify both effective lengths and moment coefficients"
            )
            rows.append(self.row("Compression and bending", "3.12-1", reason=why))
            return rows
        inertia = piece.section.principal
        ea, eb = (
            math.pi**2 * grade.modulus.si * i.si / length.si**2
            for i, length in zip((inertia.major, inertia.minor), bend.lengths, strict=True)
        )
        peaks = self.peaks()
        a, b = abs(self.axes(peaks[0])[0]), abs(self.axes(peaks[1])[1])
        ca, cb = bend.cm or (1.0, 1.0)
        inputs: Inputs = (
            *base,
            ("Axial resistance", limit),
            ("Major Euler load", u.n(ea)),
            ("Minor Euler load", u.n(eb)),
            *((("Major Cm", ca), ("Minor Cm", cb)) if not direct else ()),
            ("Major moment", u.n_m(a)),
            ("Major station", peaks[0].station),
            ("Minor moment", u.n_m(b)),
            ("Minor station", peaks[1].station),
        )
        if direct:
            rows.append(
                self.row(
                    "Euler stability",
                    "Project elastic limit",
                    p,
                    u.n(min(ea, eb)),
                    cut=cut,
                    inputs=inputs,
                    strict=True,
                )
            )
            rows.append(
                self.row(
                    "Compression and bending",
                    "Project direct second-order interaction",
                    p.si / limit.si + a / ma + b / mb,
                    1.0,
                    inputs=inputs,
                )
            )
        elif p.si >= min(ea, eb):
            rows.append(
                self.row(
                    "Euler stability",
                    "3.12-1",
                    p,
                    u.n(min(ea, eb)),
                    cut=cut,
                    inputs=inputs,
                    strict=True,
                )
            )
            rows.append(
                self.row(
                    "Compression and bending",
                    "3.12-1",
                    reason="Compression reaches the Euler load. Amplification is undefined.",
                )
            )
        else:
            ratio = p.si / limit.si + ca * a / ma / (1 - p.si / ea) + cb * b / mb / (1 - p.si / eb)
            rows.append(self.row("Compression and bending", "3.12-1", ratio, 1.0, inputs=inputs))
        return rows
