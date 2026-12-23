"""Single source for the calculation book and machine-readable tables."""

import math
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, fields, replace
from enum import Enum
from itertools import batched

from openline import units as u
from openline.limits.results import Check, Checks, Group
from openline.lines import Line
from openline.mechanical.loads import Combination, Ice, Load, SpanLoad, Wind
from openline.mechanical.results import Buckling, CaseResult, Forces, Mode, Response, Study
from openline.records import Record
from openline.structures.supports import Support


@dataclass(frozen=True, slots=True)
class Table:
    title: str
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


def _value(x: object) -> str:
    if x is None:
        return ""
    if isinstance(x, Enum):
        return str(x.value)
    if isinstance(x, float):
        return f"{x:.10g}"
    if isinstance(x, Line):
        return f"{x.structure.name}, span {x.span}, datum {x.height}"
    if isinstance(x, Support):
        return ", ".join(x.joints) or str(x.point)
    if isinstance(x, tuple):
        return ", ".join(_value(item) for item in x)
    if isinstance(x, Record) and not isinstance(x, u.Quantity):
        return ", ".join(
            f"{f.name}={_value(v)}"
            for f in fields(x)
            if (v := getattr(x, f.name)) is not None and v != ()
        )
    return str(x)


def _table(title: str, columns: str, rows: Iterable[tuple[object, ...]]) -> Table:
    headers = tuple(columns.split("|"))
    data = tuple(tuple(_value(x) for x in row) for row in rows)
    if any(len(r) != len(headers) for r in data):
        raise ValueError(f"inconsistent columns in {title}")
    return Table(title, headers, data)


def _six(f: Load | Forces) -> tuple[float, ...]:
    if isinstance(f, Load):
        return tuple(
            q.si for q in (f.across, f.along, f.up, f.moment_across, f.moment_along, f.moment_up)
        )
    return tuple(q.si for q in (f.axial, f.shear_y, f.shear_z, f.torsion, f.moment_y, f.moment_z))


def _response(responses: tuple[Response, ...]) -> Iterator[Table]:
    global_actions = "Fx N|Fy N|Fz N|Mx N m|My N m|Mz N m"
    local = "N|Vy N|Vz N|T N m|My N m|Mz N m"
    yield _table(
        "Load steps",
        "Case|Fraction|Corrections|Force N|Moment N m|Residual",
        (
            (r.case.name, s.factor, s.iterations, s.force_error.si, s.moment_error.si, s.residual)
            for r in responses
            for s in r.history
        ),
    )
    yield _table(
        "Bearing actions on soil",
        "Case|Joint|Point|Axis|Motion m|Force N|Tangent N/m",
        (
            (
                r.case.name,
                state.joint,
                state.bearing.point,
                state.bearing.axis,
                state.displacement.si,
                state.force.si,
                state.tangent.si,
            )
            for r in responses
            for state in r.bearings
        ),
    )
    yield _table(
        "Joint loading",
        "Case|Joint|" + global_actions,
        ((r.case.name, f.joint, *_six(f)) for r in responses for f in r.loads),
    )
    yield _table(
        "Member loading",
        "Case|Member|Across N/m|Along N/m|Up N/m",
        (
            (r.case.name, q.member, q.across.si, q.along.si, q.up.si)
            for r in responses
            for q in r.distributed
        ),
    )
    yield _table(
        "Equipment loading",
        "Case|Member|Station m|Across N|Along N|Up N",
        (
            (r.case.name, f.member, f.station.si, f.across.si, f.along.si, f.up.si)
            for r in responses
            for f in r.concentrated
        ),
    )
    yield _table(
        "Joint movements",
        "Case|Joint|X m|Y m|Z m|Rx rad|Ry rad|Rz rad",
        (
            (
                r.case.name,
                d.joint,
                d.across.si,
                d.along.si,
                d.up.si,
                d.rotation_across.si,
                d.rotation_along.si,
                d.rotation_up.si,
            )
            for r in responses
            for d in r.displacements
        ),
    )
    yield _table(
        "Reactions on structure",
        "Case|Joint|" + global_actions,
        ((r.case.name, f.joint, *_six(f)) for r in responses for f in r.reactions),
    )
    yield _table(
        "Actions on foundations at joint datum",
        "Case|Joint|" + global_actions,
        (
            (r.case.name, f.joint, *_six(r.foundation(f.joint)))
            for r in responses
            for f in r.reactions
        ),
    )
    yield _table(
        "Wire supports",
        "Case|Pins|X m|Y m|Z m|Swing rad|Tensions N",
        (
            (
                r.case.name,
                s.support,
                s.position.across.si,
                s.position.along.si,
                s.position.height.si,
                s.swing.si,
                tuple(f.si for f in s.tensions),
            )
            for r in responses
            for s in r.supports
        ),
    )
    if any(s.stays for r in responses for s in r.supports):
        yield _table(
            "Stay actions",
            "Case|Stay|Anchor|Extension m|Axial N|Across N|Along N|Up N",
            (
                (
                    r.case.name,
                    b.mark,
                    b.reaction.joint,
                    b.extension.si,
                    b.axial.si,
                    *_six(b.reaction)[:3],
                )
                for r in responses
                for s in r.supports
                for b in s.stays
            ),
        )
    yield _table(
        "Wire pulls",
        "Case|Pins|Span|Across N|Along N|Up N",
        (
            (r.case.name, s.support, i, w.across.si, w.along.si, w.up.si)
            for r in responses
            for s in r.supports
            for i, w in enumerate(s.pulls, 1)
        ),
    )
    yield _table(
        "Support forces on mounts",
        "Case|Joint|" + global_actions,
        (
            (r.case.name, f.joint, *_six(f))
            for r in responses
            for s in r.supports
            for f in s.reactions
        ),
    )
    yield _table(
        "Joint actions on members",
        "Case|Joint|Member|" + global_actions,
        (
            (r.case.name, j.mark, t.member, *_six(t.load))
            for r in responses
            for j in r.connections
            for t in j.transfers
        ),
    )
    yield _table(
        "Member cuts in local axes",
        "Case|Member|Station m|Side|" + local,
        (
            (
                r.case.name,
                m.mark,
                x.si,
                "before" if x == s.end else "after" if x == s.start else "interior",
                *_six(s.at(x)),
            )
            for r in responses
            for m in r.members
            for s in m.segments
            for x in s.stations
        ),
    )


def _conductors(cases: tuple[CaseResult, ...]) -> Iterator[tuple[object, ...]]:
    for outcome in cases:
        request = outcome.case
        components = request.cases if isinstance(request, Combination) else ((1.0, request),)
        for _, component in components:
            for span in component.loads:
                if not isinstance(span, SpanLoad):
                    continue
                end = (outcome.name, component.name, span.end, span.line.span.si)
                for circuit in span.line.circuits:
                    for phase in circuit.phases:
                        support = span.termination(phase)
                        yield (
                            *end,
                            support,
                            phase.conductor.title,
                            phase.bundle.count,
                            phase.strung.tension.si,
                            phase.strung.temperature.to(u.celsius),
                            "Released" if support in span.released else "Held",
                        )
                for shield in span.line.shields:
                    yield (
                        *end,
                        shield.support,
                        shield.conductor.title,
                        1,
                        shield.strung.tension.si,
                        shield.strung.temperature.to(u.celsius),
                        "Released" if shield.support in span.released else "Held",
                    )


def _ratio(value: float) -> str:
    return "Zero resistance" if math.isinf(value) else f"{value:.5g}"


def _failures(group: Group) -> Iterator[tuple[object, ...]]:
    rows: dict[tuple[str, str], list[Check]] = {}
    for check in group.failed:
        rows.setdefault((check.kind, check.rule), []).append(check)
    for (kind, rule), items in rows.items():
        governing = max(items, key=lambda c: c.utilization or 0.0)
        yield (
            kind,
            rule,
            len(items),
            len({c.mark for c in items}),
            governing.case,
            governing.mark,
            governing.demand,
            governing.resistance,
        )


def _governing(checks: Group) -> Iterator[tuple[object, ...]]:
    """A failed or missing check stays visible beside each largest known ratio."""
    rows: dict[str, dict[str, list[Check]]] = {}
    for check in checks.checks:
        rows.setdefault(check.case, {}).setdefault(check.kind, []).append(check)
    for case, kinds in rows.items():
        for kind, items in kinds.items():
            group = Group(checks=tuple(items))
            worst = group.governing
            yield (
                case,
                kind,
                group.status,
                len(group.failed),
                len(group.missing),
                worst.mark if worst else None,
                dict(worst.inputs).get("Member") if worst else None,
                worst.rule if worst else None,
                _ratio(worst.utilization) if worst and worst.utilization is not None else None,
            )


def _missing(checks: Group, summary: bool) -> Iterator[tuple[object, ...]]:
    if summary:
        counts: dict[tuple[str, str, str], int] = {}
        for item in checks.missing:
            key3 = item.case, item.kind, item.rule
            counts[key3] = counts.get(key3, 0) + 1
        for (case, kind, rule), count in counts.items():
            yield (case, kind, f"{count} checks", rule, "See individual checks")
        return
    rows: dict[tuple[str, str, str, str | None], list[str]] = {}
    for check in checks.missing:
        if check.kind != "case":
            key = (check.case, check.kind, check.rule, check.reason)
            rows.setdefault(key, []).append(check.mark)
    for (case, kind, rule, reason), marks in rows.items():
        for batch in batched(marks, 8):
            yield (case, kind, batch, rule, reason)


def _weather(cases: tuple[CaseResult, ...]) -> Iterator[tuple[object, ...]]:
    """Group identical allowances without a single unbounded cell in the report."""
    for outcome in cases:
        request = outcome.case
        parts = request.cases if isinstance(request, Combination) else ((1.0, request),)
        for factor, case in parts:
            for i, load in enumerate(case.loads, 1):
                if not isinstance(load, Wind | Ice):
                    continue
                values: dict[float, list[str]] = {}
                for mark, value in load.areas if isinstance(load, Wind) else load.volumes:
                    values.setdefault(value.si, []).append(mark)
                for amount, marks in values.items():
                    for batch in batched(marks, 10):
                        yield (
                            outcome.name,
                            factor,
                            case.name,
                            i,
                            "m2" if isinstance(load, Wind) else "m3",
                            amount,
                            batch,
                        )


def tables(
    source: Study | Response,
    groups: tuple[Checks, ...],
    title: str,
    revision: str,
    basis: str,
    assumptions: tuple[str, ...],
    buckling: Buckling | None,
    modes: tuple[Mode, ...],
    summary: bool,
) -> Iterator[Table]:
    tower = source.structure
    if isinstance(source, Study):
        cases = source.cases
        responses = source.responses
    else:
        cases = (CaseResult(case=source.case, status="solved", response=source),)
        responses = (source,)
    # A study contributes the same unresolved case to every family of checks.
    checks = Group(
        checks=tuple(c for i, g in enumerate(groups) for c in g.checks if not i or c.kind != "case")
    )
    governing = checks.governing
    yield _table(
        "Calculation basis",
        "Item|Value",
        [
            ("Title", title),
            ("Structure", tower.name),
            ("Revision", revision or "Unspecified"),
            ("Basis", basis or "Unspecified"),
            ("Analysis order", source.order),
            ("Divisions", source.divisions),
            ("Equilibrium", f"{len(responses)} of {len(cases)} cases solved"),
            (
                "Requested checks",
                checks.status if groups else "No resistance or serviceability checks supplied",
            ),
            (
                "Largest evaluated ratio",
                (
                    f"{_ratio(governing.utilization)} / {governing.mark} / "
                    f"{governing.rule} / {governing.case}"
                )
                if governing and governing.utilization is not None
                else "None",
            ),
            ("Failed", len(checks.failed)),
            ("Missing", len(checks.missing)),
            (
                "Axes",
                "Global X across, Y along, Z up. Local x runs start to end. Tension is positive.",
            ),
            (
                "Scope",
                "Only listed checks are assessed. Actions in each row are simultaneous.",
            ),
            *(("Model assumption", s) for s in tower.assumptions),
            *(("Assumption", s) for s in assumptions),
        ],
    )
    yield _table(
        "Equilibrium",
        "Case|Outcome|Residual|Force N|Moment N m|Reason",
        (
            (
                c.name,
                c.status,
                r.residual if (r := c.response) else None,
                r.force_error.si if r else None,
                r.moment_error.si if r else None,
                c.reason,
            )
            for c in cases
        ),
    )
    yield _table(
        "Unresolved inputs",
        "Case|Mark|Joint|At|Support|Offset m|Reason",
        (
            (
                c.name,
                i.mark,
                i.joint,
                i.at,
                i.support,
                i.offset.si if i.offset is not None else None,
                i.reason,
            )
            for c in cases
            for i in c.issues
        ),
    )
    yield _table(
        "Failed checks by rule",
        "Kind|Rule|Failed|Marks|Case|Mark|Demand|Resistance",
        _failures(checks),
    )
    yield _table(
        "Governing checks by case",
        "Case|Kind|Status|Failed|Missing|Mark|Member|Rule|Ratio",
        _governing(checks),
    )
    yield _table(
        "Checks without a result",
        "Case|Kind|Marks|Rule|Reason",
        _missing(checks, summary),
    )
    if buckling:
        yield _table(
            "Elastic buckling",
            "Case|Fixed preload|Mode|Factor|Residual",
            (
                (
                    buckling.response.case.name,
                    buckling.preload.case.name if buckling.preload else "",
                    i,
                    f,
                    shape.residual,
                )
                for i, (f, shape) in enumerate(
                    zip(buckling.factors, buckling.modes, strict=True), 1
                )
            ),
        )
    yield _table(
        "Vibration and participating mass",
        "Mode|Preload|Frequency Hz|X kg|Y kg|Z kg|Residual",
        (
            (
                i,
                m.preload.case.name if m.preload else "",
                m.frequency.si if m.frequency else None,
                *(v.si for v in m.effective_mass),
                m.residual,
            )
            for i, m in enumerate(modes, 1)
            if m.effective_mass
        ),
    )
    if summary:
        return
    yield _table(
        "Load definitions",
        "Case|Factor|Source|ID|Action|Inputs",
        (
            (
                c.name,
                f,
                case.name,
                i,
                type(a).__name__,
                replace(a, areas=())
                if isinstance(a, Wind)
                else replace(a, volumes=())
                if isinstance(a, Ice)
                else a,
            )
            for c in cases
            for f, case in (c.case.cases if isinstance(c.case, Combination) else ((1.0, c.case),))
            for i, a in enumerate(case.loads, 1)
        ),
    )
    yield _table(
        "Component weather allowances", "Case|Factor|Source|ID|Unit|Per mark|Marks", _weather(cases)
    )
    yield _table(
        "Installed wires and bare stringing conditions",
        "Case|Source|End|Span m|Mounts|Conductor|Count|Pull N|Temp C|State",
        _conductors(cases),
    )
    yield _table(
        "Design checks",
        "ID|Case|Kind|Mark|Rule|Clause|Demand|Limit|Ratio|Status",
        (
            (
                n,
                c.case,
                c.kind,
                c.mark,
                c.rule,
                c.clause,
                c.demand,
                c.resistance,
                c.utilization,
                c.status,
            )
            for n, c in enumerate(checks.checks, 1)
        ),
    )
    yield _table(
        "Check details",
        "ID|Station m|Side|Inputs|Reason",
        (
            (
                n,
                c.station.si if c.station is not None else None,
                c.side,
                ", ".join(f"{k}={_value(v)}" for k, v in c.inputs),
                c.reason,
            )
            for n, c in enumerate(checks.checks, 1)
            if c.station is not None or c.inputs or c.reason
        ),
    )
    yield _table(
        "Concurrent check actions in N and N m",
        "ID|Axes|Fx|Fy|Fz|Mx|My|Mz",
        (
            (n, "Local" if c.forces else "Global", *_six(f))
            for n, c in enumerate(checks.checks, 1)
            if (f := c.forces or c.load) is not None
        ),
    )
    yield from _response(responses)
    yield _table(
        "Member schedule",
        "Mark|Group|Material|Section|Area m2|Length m|Behavior",
        (
            (
                p.mark,
                s.group,
                s.material.__name__,
                f"{type(p.section).__name__} ({_value(p.section)})",
                p.section.area.si,
                p.working_length.si,
                p.behavior,
            )
            for s in tower.schedules
            for p in s.pieces
        ),
    )
    yield _table(
        "Connections and ground",
        "Joint|X m|Y m|Z m|Members|Restraint|Springs",
        (
            (
                j.mark,
                j.point.across.si,
                j.point.along.si,
                j.point.height.si,
                tuple(i.member for i in j.members),
                j.restraint,
                j.springs,
            )
            for j in tower.connections
        ),
    )
