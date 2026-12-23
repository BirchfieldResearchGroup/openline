"""Structural calculation reports from the same case, check and drawing records."""

from dataclasses import dataclass
from os import PathLike
from pathlib import Path

from openline.drawing import Drawing
from openline.limits.results import Checks
from openline.mechanical.results import Buckling, Mode, Response, Study

from ._tables import Table, tables

__all__ = ["Report", "structural"]


@dataclass(frozen=True, slots=True)
class Report:
    """Calculation tables and their accompanying sheets."""

    title: str
    revision: str
    drawings: tuple[Drawing, ...]
    _tables: tuple[Table, ...]
    _source: Study | Response
    _checks: tuple[Checks, ...]

    def save(self, path: str | PathLike[str]) -> None:
        """Write HTML, PDF, CSV or ZIP. PDF requires openline[reports]."""
        from . import _write

        target = Path(path)
        match target.suffix.lower():
            case ".html":
                _write.html(self, target)
            case ".csv":
                _write.csv(self, target)
            case ".pdf":
                _write.pdf(self, target)
            case ".zip":
                from ._archive import save

                save(self, target)
            case _:
                raise ValueError("use a .html, .pdf, .csv or .zip file extension")


def structural(
    source: Study | Response,
    *checks: Checks,
    title: str | None = None,
    revision: str = "",
    basis: str = "",
    assumptions: tuple[str, ...] = (),
    drawings: tuple[Drawing, ...] = (),
    summary: bool = False,
    buckling: Buckling | None = None,
    modes: tuple[Mode, ...] = (),
) -> Report:
    """Keep every case, including unsuccessful cases, with its inputs and checks.

    Supply checks on the same study or response. A pass applies only to the
    specified rules. Set summary=True for governing checks, missing inputs
    and analysis outcomes without the detailed schedules and cut tables.
    """
    if any(group.source != source for group in checks):
        raise ValueError("report checks must use the same response or study")
    if buckling and buckling.response not in (
        source.responses if isinstance(source, Study) else (source,)
    ):
        raise ValueError("buckling must use a response in this report")
    if any(shape.structure != source.structure or shape.frequency is None for shape in modes):
        raise ValueError("include only vibration modes of this structure")
    if isinstance(assumptions, str) or not all(
        isinstance(s, str) and s.strip() for s in assumptions
    ):
        raise ValueError("give each assumption as a separate statement")
    name = title or source.structure.name
    return Report(
        name,
        revision,
        drawings,
        tuple(
            t
            for t in tables(
                source, checks, name, revision, basis, assumptions, buckling, modes, summary
            )
            if t.rows
        ),
        source,
        checks,
    )
