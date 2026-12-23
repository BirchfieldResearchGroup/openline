"""A portable calculation book with the unabridged design schedules."""

from collections.abc import Iterable
from csv import writer
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from openline.mechanical.results import Response
from openline.structures._spatial import xyz
from openline.structures.schedule import Revolution, Stay
from openline.structures.sections import Pipe

from . import Report, _write


def _table(path: Path, columns: str, rows: Iterable[tuple[object, ...]]) -> None:
    with path.open("w", encoding="utf8", newline="") as stream:
        out = writer(stream)
        out.writerow(columns.split("|"))
        out.writerows(rows)


def save(report: Report, target: Path) -> None:
    source = report._source
    tower = source.structure
    results = (source,) if isinstance(source, Response) else source.responses
    with TemporaryDirectory(dir=target.parent) as folder:
        root = Path(folder)
        _write.html(report, root / "report.html")
        _write.csv(report, root / "tables.csv")
        for i, drawing in enumerate(report.drawings, 1):
            drawing.save(root / f"sheet-{i:02}.svg")
        _table(
            root / "checks.csv",
            "Case|Kind|Mark|Rule|Clause|Status|Demand|Resistance|Ratio|"
            "Station m|Side|Inputs|Reason",
            (
                (
                    c.case,
                    c.kind,
                    c.mark,
                    c.rule,
                    c.clause,
                    c.status,
                    c.demand,
                    c.resistance,
                    c.utilization,
                    c.station.si if c.station is not None else None,
                    c.side,
                    ", ".join(f"{k}={v}" for k, v in c.inputs),
                    c.reason,
                )
                for group in report._checks
                for c in group.checks
            ),
        )
        _table(
            root / "drilling.csv",
            "Joint|Bolt|Part|Diameter m|Start X m|Start Y m|Start Z m|End X m|End Y m|End Z m",
            (
                (j.mark, h.bolt, h.part, h.diameter.si, *xyz(h.start), *xyz(h.end))
                for j in tower.connections
                for h in j.holes
            ),
        )
        _table(
            root / "welds.csv",
            "Joint|Member|Run|Throat m|Length m|Start X m|Start Y m|Start Z m|"
            "End X m|End Y m|End Z m",
            (
                (
                    j.mark,
                    i.member,
                    n,
                    line.throat.si,
                    line.start.distance(line.end),
                    *xyz(line.start),
                    *xyz(line.end),
                )
                for j in tower.connections
                for i in j.members
                for n, line in enumerate(i.welds, 1)
            ),
        )
        _table(
            root / "reinforcement.csv",
            "Joint|Member|Mark|Diameter m|Wall m|Length m",
            (
                (
                    j.mark,
                    i.member,
                    i.reinforcement,
                    s.section.diameter.si,
                    s.section.thickness.si,
                    s.start.distance(s.end),
                )
                for j in tower.connections
                for i in j.members
                if i.reinforcement
                for s in tower.components[i.reinforcement].shapes
                if isinstance(s, Revolution) and isinstance(s.section, Pipe)
            ),
        )
        _table(
            root / "cores.csv",
            "Stay|Anchor|Stiffness N/m|Diameter m|Wall m|Inertia m4",
            (
                (
                    c.mark,
                    a.joint,
                    a.stiffness.si,
                    a.core.diameter.si,
                    a.core.thickness.si if isinstance(a.core, Pipe) else None,
                    a.core.inertia.y.si,
                )
                for c in tower.components.values()
                if isinstance(a := c.attachment, Stay) and a.core
            ),
        )
        _table(
            root / "stays.csv",
            "Case|Stay|Anchor|Axial N|Extension m|Swing rad|Across N|Along N|Up N",
            (
                (
                    r.case.name,
                    b.mark,
                    b.reaction.joint,
                    b.axial.si,
                    b.extension.si,
                    s.swing.si,
                    b.reaction.across.si,
                    b.reaction.along.si,
                    b.reaction.up.si,
                )
                for r in results
                for s in r.supports
                for b in s.stays
            ),
        )
        _table(
            root / "components.csv",
            "Mark|Name|Owner|Mass override kg|Area m2|Attachment",
            (
                (
                    c.mark,
                    c.name,
                    c.owner.name,
                    c.mass.si if c.mass else None,
                    c.area.si if c.area is not None else None,
                    c.attachment,
                )
                for c in tower.components.values()
            ),
        )
        with ZipFile(root / "book.zip", "w", ZIP_DEFLATED) as archive:
            for path in sorted(root.iterdir()):
                if path.suffix != ".zip":
                    archive.write(path, path.name)
        (root / "book.zip").replace(target)
