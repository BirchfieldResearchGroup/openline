"""Equilibrium and stability of scheduled structures."""

from collections.abc import Iterable
from typing import Any

from openline.records import Missing
from openline.structures import Structure, Tower

from ._loading import resolve
from ._structural.model import Model, compile_model, issues
from ._structural.recovery import mode, recover
from ._structural.solve import mechanisms, solve
from ._structural.stability import critical, vibration
from .loads import Combination, LoadCase
from .results import Buckling, Envelope, Mode, Readiness, Response


def _model(structure: Structure[Any], divisions: int) -> Model:
    if not isinstance(structure, Tower):
        raise Missing("structural analysis needs scheduled members and explicit connections")
    if problems := issues(structure):
        raise Missing(", ".join(problems))
    return compile_model(structure, divisions)


def readiness(structure: Structure[Any], case: LoadCase | Combination | None = None) -> Readiness:
    """Check required properties, load paths and the unloaded elastic stiffness."""
    if not isinstance(structure, Tower):
        return Readiness(issues=("structure needs scheduled members and explicit connections",))
    problems = issues(structure)
    if case:
        try:
            resolve(structure, case)
        except Missing as exc:
            problems.append(str(exc))
    if problems:
        return Readiness(issues=tuple(problems))
    try:
        model = compile_model(structure)
    except Missing as exc:
        return Readiness(issues=(str(exc),))
    shapes = tuple(mode(model, d) for d in mechanisms(model))
    return Readiness(
        issues=(f"{len(shapes)} independent mechanisms",) if shapes else (), mechanisms=shapes
    )


def analyze(
    structure: Structure[Any],
    case: LoadCase | Combination,
    *,
    order: int = 1,
    divisions: int = 1,
    steps: int = 1,
) -> Response:
    """Solve a case, optionally in equal load increments for nonlinear response.

    Order 2 includes moderate rotations and second-order axial strain.
    Divisions refine each flexural interval between physical attachments.
    """
    model = _model(structure, divisions)
    return recover(model, case, order, solve(model, resolve(model.tower, case), order, steps))


def envelope(responses: Iterable[Response]) -> Envelope:
    """Collect signed extremes and the cases producing them."""
    return Envelope(responses=tuple(responses))


def modes(structure: Structure[Any], *, count: int = 6, divisions: int = 1) -> tuple[Mode, ...]:
    """Lowest free vibration modes of the unloaded structure, using its takeoff."""
    return vibration(_model(structure, divisions), count)


def buckling(response: Response, *, count: int = 6) -> Buckling:
    """Positive elastic buckling factors for proportional loading of this first-order state."""
    return critical(_model(response.structure, response.divisions), response, count)
