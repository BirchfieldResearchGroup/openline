"""Equilibrium and stability of scheduled structures."""

from collections.abc import Iterable
from typing import Any

from openline.records import Missing
from openline.structures import Structure, Tower

from ._errors import Instability, Nonconvergence, Unresolved
from ._loading import resolve
from ._structural.model import Model, compile_model, inspect_model
from ._structural.recovery import mode, recover
from ._structural.solve import mechanisms, solve, validate
from ._structural.stability import critical, vibration
from .loads import Combination, LoadCase
from .results import Buckling, CaseResult, Envelope, Issue, Mode, Readiness, Response, Study


def _model(structure: Structure[Any], divisions: int) -> Model:
    if not isinstance(structure, Tower):
        raise Missing("structural analysis needs scheduled members and explicit connections")
    problems, ends = inspect_model(structure)
    if problems:
        raise Unresolved(problems)
    return compile_model(structure, ends, divisions)


def readiness(
    structure: Structure[Any],
    case: LoadCase | Combination | None = None,
    *,
    order: int = 1,
    divisions: int = 1,
) -> Readiness:
    """Check inputs and unloaded stiffness. Loaded stability requires a solve."""
    if type(order) is not int or order not in (1, 2):
        raise ValueError("use first or second order")
    if not isinstance(structure, Tower):
        return Readiness(
            issues=(Issue(reason="structure needs scheduled members and explicit connections"),)
        )
    problems, ends = inspect_model(structure)
    loading = None
    if case:
        try:
            loading = resolve(structure, case)
        except Unresolved as exc:
            problems.extend(exc.issues)
        except (Missing, Instability, Nonconvergence) as exc:
            problems.append(Issue(reason=str(exc)))
    if problems:
        return Readiness(issues=tuple(problems))
    try:
        model = compile_model(structure, ends, divisions)
        if loading is not None:
            validate(model, loading, order)
    except Missing as exc:
        return Readiness(issues=(Issue(reason=str(exc)),))
    shapes = tuple(mode(model, d) for d in mechanisms(model))
    return Readiness(
        issues=(Issue(reason=f"{len(shapes)} independent mechanisms"),) if shapes else (),
        mechanisms=shapes,
    )


def analyze(
    structure: Structure[Any],
    case: LoadCase | Combination,
    *,
    order: int = 1,
    divisions: int = 1,
    steps: int = 1,
) -> Response:
    """Solve a case, with optional load increments for nonlinear response.

    Order 2 includes moderate rotations and second-order axial strain.
    Divisions refine each flexural interval between physical attachments.
    """
    return _analyze(_model(structure, divisions), case, order, steps)


def _analyze(model: Model, case: LoadCase | Combination, order: int, steps: int) -> Response:
    loading = resolve(model.tower, case)
    return recover(model, case, order, solve(model, loading, order, steps), loading)


def _issues(error: Exception) -> tuple[Issue, ...]:
    return error.issues if isinstance(error, Unresolved) else (Issue(reason=str(error)),)


def study(
    structure: Tower[Any],
    cases: Iterable[LoadCase | Combination],
    *,
    order: int = 1,
    divisions: int = 1,
    steps: int = 1,
) -> Study:
    """Compile a tower once. Solve each combination independently and retain all outcomes."""
    if not isinstance(structure, Tower):
        raise Missing("a structural study needs a tower with scheduled members")
    requests = tuple(cases)
    if not requests or any(not isinstance(c, (LoadCase, Combination)) for c in requests):
        raise ValueError("a study needs load cases or combinations")
    if len({c.name for c in requests}) != len(requests):
        raise ValueError("use distinct case names in a study")
    if type(order) is not int or order not in (1, 2):
        raise ValueError("use first or second order")
    if any(type(n) is not int or n < 1 for n in (divisions, steps)):
        raise ValueError("divisions and steps must be positive integers")
    outcomes: list[CaseResult] = []
    try:
        model = _model(structure, divisions)
    except ValueError as error:
        model_issues = _issues(error)
        for case in requests:
            # Unavailable steel properties must not hide independent load errors.
            issues = model_issues
            try:
                resolve(structure, case)
            except (ValueError, Nonconvergence) as load_error:
                issues += _issues(load_error)
            outcomes.append(
                CaseResult(
                    case=case,
                    status="incomplete",
                    issues=issues,
                    reason=str(Readiness(issues=issues)),
                )
            )
    else:
        for case in requests:
            try:
                response = _analyze(model, case, order, steps)
            except (Instability, Nonconvergence) as error:
                outcomes.append(CaseResult(case=case, status="failed", reason=str(error)))
            except ValueError as error:
                outcomes.append(
                    CaseResult(
                        case=case, status="incomplete", reason=str(error), issues=_issues(error)
                    )
                )
            else:
                outcomes.append(CaseResult(case=case, status="solved", response=response))
    return Study(
        structure=structure, cases=tuple(outcomes), order=order, divisions=divisions, steps=steps
    )


def envelope(responses: Iterable[Response]) -> Envelope:
    """Collect signed extremes and the cases producing them."""
    return Envelope(responses=tuple(responses))


def modes(
    structure: Structure[Any],
    *,
    count: int = 6,
    divisions: int | None = None,
    preload: Response | None = None,
) -> tuple[Mode, ...]:
    """Tower modes with consistent member mass and optional initial stress.

    Include the condensed support tangent at preload. Wire inertia and local
    string modes are outside the tower mass model."""
    if divisions is None:
        divisions = preload.divisions if preload else 1
    return vibration(_model(structure, divisions), count, preload)


def buckling(response: Response, *, count: int = 6, preload: Response | None = None) -> Buckling:
    """Elastic factors on the reference member stresses with a fixed optional preload.

    Span and suspension stiffness is linearized at the solved positions and
    held fixed. Use a fresh equilibrium for each change of wind or line tension.
    """
    return critical(_model(response.structure, response.divisions), response, count, preload)
