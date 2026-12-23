"""Bound a structural rating with complete equilibrium and resistance checks."""

import math
from collections import Counter
from collections.abc import Callable
from typing import Any

from openline.limits.results import Check, Checks, Status
from openline.records import Missing, Record
from openline.units import Quantity


class Rating[Q: Quantity[Any]](Record):
    """Passing bound, next failed trial and governing checks on both sides."""

    capacity: Q
    failed: Q
    governing: Check
    failure: Check
    evaluations: int


def structural[Q: Quantity[Any]](
    evaluate: Callable[[Q], Checks | tuple[Checks, ...]], *, lower: Q, upper: Q, tolerance: Q
) -> Rating[Q]:
    """Bisect one monotone pass-to-fail bracket, rebuilding all cases on every trial.

    Use a single physical variable such as wind speed, ice thickness, span or
    tension. Keep the structure, case names and design limits fixed.
    The active rules can change as members go from tension to compression.
    """
    if type(lower) is not type(upper) or type(lower) is not type(tolerance):
        raise TypeError("use one physical dimension for a rating")
    if not 0 <= lower.si < upper.si < math.inf or not 0 < tolerance.si < math.inf:
        raise ValueError("specify an increasing nonnegative bracket and positive tolerance")
    count = 0
    scope = None

    def trial(value: Q) -> Check:
        nonlocal count, scope
        count += 1
        result = evaluate(value)
        groups = (result,) if isinstance(result, Checks) else result
        if not groups or any(
            not g.responses or g.missing or g.status == Status.INAPPLICABLE for g in groups
        ):
            raise Missing(f"incomplete structural assessment at {value}")
        if any(g.source is not groups[0].source for g in groups):
            raise ValueError("combine checks for the same response or study")
        if any(g._evaluated is not None and g.checks != g._evaluated for g in groups):
            raise Missing(f"incomplete rule coverage at {value}")
        cases = frozenset(r.case.name for r in groups[0].responses)
        if any({c.case for c in g.checks} != cases for g in groups):
            raise Missing(f"incomplete case coverage at {value}")
        # Compare design inputs and evaluated items. A changing force sign may
        # legitimately change which equations apply at the same member.
        coverage = (
            groups[0].structure,
            cases,
            tuple(
                (
                    g.basis,
                    frozenset((c.case, c.kind, c.mark) for c in g.checks),
                    # A custom assessment has no design record of conditional rules.
                    Counter((c.case, c.kind, c.mark, c.rule, c.clause) for c in g.checks)
                    if g._evaluated is None
                    else None,
                )
                for g in groups
            ),
        )
        if scope is None:
            scope = coverage
        elif coverage != scope:
            raise Missing(f"structural rating coverage changed at {value}")
        return max(
            (c for g in groups for c in g.checks if c.utilization is not None),
            key=lambda c: (c.status == Status.FAIL, c.utilization or 0.0),
        )

    good, bad = trial(lower), trial(upper)
    if good.status != Status.PASS or bad.status != Status.FAIL:
        raise ValueError("a structural rating needs a passing lower and failing upper trial")
    while upper.si - lower.si > tolerance.si:
        mid = lower + (upper - lower) * 0.5
        if mid in (lower, upper):
            raise ValueError("tolerance below floating point resolution")
        row = trial(mid)
        if row.status == Status.PASS:
            lower, good = mid, row
        else:
            upper, bad = mid, row
    return Rating(capacity=lower, failed=upper, governing=good, failure=bad, evaluations=count)
