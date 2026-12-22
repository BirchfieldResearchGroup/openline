"""Failures shared by the structural, wire and equipment equations."""

from openline.records import Missing

from .results import Issue, Readiness


class Instability(ValueError):
    """A mechanism, singular stiffness, or loss of elastic stability."""


class Nonconvergence(ArithmeticError):
    """The requested equilibrium has not been reached."""


class Unresolved(Missing):
    """Keep the physical locations when an action cannot be resolved."""

    def __init__(self, issues: list[Issue]) -> None:
        self.issues = tuple(issues)
        super().__init__(str(Readiness(issues=self.issues)))
