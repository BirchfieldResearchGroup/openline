"""Sphinx directives for catalog tables, specifications, examples, references, and validation."""

import ast
import hashlib
import os
import runpy
from pathlib import Path
from textwrap import dedent
from typing import Any, ClassVar
from urllib.parse import urlparse

from docutils import nodes
from docutils.parsers.rst import directives
from sphinx import addnodes
from sphinx.util.docutils import SphinxDirective
from sphinx.util.typing import OptionSpec

from openline import catalog
from openline.drawing import Drawing, Scene
from openline.records import Design

from . import depends, figures, plots, provenance, tables, validation
from .presentation import presenter
from .tables import Cell, facts, link, note, table, target

MONTHS = (  # as IEEE abbreviates them
    "Jan.", "Feb.", "Mar.", "Apr.", "May", "Jun.", "Jul.", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."
)  # fmt: skip


class CatalogDirective(SphinxDirective):
    required_arguments = 1

    def design(self, reference: str) -> tuple[str, Design]:
        group, _, _ = reference.rpartition(".")
        try:
            family = catalog.group(group)
            depends.note(self.env, family.source, *family.resources)
            return group, catalog.resolve(reference)
        except ValueError as error:
            raise self.error(str(error)) from error


class Catalog(CatalogDirective):
    """Render a catalog table. ``:links:`` requires specification pages for its designs."""

    option_spec: ClassVar[OptionSpec] = {"links": directives.flag}

    def run(self) -> list[nodes.Node]:
        reference = self.arguments[0]
        family = catalog.group(reference)
        depends.note(self.env, family.source, *family.resources)
        listed = list(family.entries.items())
        if not listed:
            raise self.error(f"No designs in catalog module {reference!r}")
        anchor = target([tables.label(reference)])
        self.state.document.note_explicit_target(anchor)
        body = nodes.container()
        for grid in presenter(listed[0][1]).grids(listed):
            rows: list[list[Cell]] = []
            for name, given in grid.rows:
                cells: list[Cell] = list(given)
                if "links" in self.options:
                    cells[0] = link(given[0], f"{reference}.{name}", self.env.docname)
                rows.append(cells)
            made = table(grid.headers, rows, numeric=grid.numeric)
            if grid.title:
                made.insert(0, nodes.title(text=grid.title))
            body += made
        return [anchor, body]


class Spec(CatalogDirective):
    """Render a specification with a shared target for all aliases, and the design's figures.

    ``:catalog:`` links the first field back to the catalog table.
    """

    option_spec: ClassVar[OptionSpec] = {"catalog": directives.flag}

    def run(self) -> list[nodes.Node]:
        reference = self.arguments[0]
        module_ref, value = self.design(reference)
        name = reference.rsplit(".", 1)[1]
        aliases = [
            tables.label(f"{module_ref}.{key}") for key in catalog.group(module_ref).keys_for(name)
        ]
        anchor = target(aliases)
        self.state.document.note_explicit_target(anchor)

        body = nodes.container(classes=["openline-spec"])
        body += figures.request(self, reference)
        sheet = presenter(value).sheet(value)
        rows: list[tuple[str, Cell]] = list(sheet.facts)
        if "catalog" in self.options:
            rows[0] = (rows[0][0], link(str(rows[0][1]), module_ref, self.env.docname))
        body += facts(rows)
        for given in sheet.blocks:
            body += tables.block(given, self.env.docname)
        return [anchor, body]


class Diagram(CatalogDirective):
    """A catalog design's figures alone: ``openline:diagram:: conductors.astm.b232.DRAKE``."""

    def run(self) -> list[nodes.Node]:
        reference = self.arguments[0]
        self.design(reference)
        found = figures.request(self, reference)
        if not found:
            raise self.error(f"No drawing for {reference}")
        return list(found)


class Example(SphinxDirective):
    """Display a script, its named results and its figures. The path is relative to the
    page."""

    required_arguments = 1

    def run(self) -> list[nodes.Node]:
        _, path = self.env.relfn2path(self.arguments[0], self.env.docname)
        depends.note(self.env, path, plots.STYLE_FILE)
        try:
            code = Path(path).read_text(encoding="utf-8")
            with plots.drawing() as drawn:
                values = runpy.run_path(path, run_name="__main__")
            shown = example_code(without_docstring(code), values)
        except Exception as error:
            raise self.error(f"{self.arguments[0]} failed: {error!r}") from error
        shown.append(
            nodes.paragraph(
                "",
                "",
                addnodes.download_reference(
                    "",
                    "Download complete example",
                    reftarget=self.arguments[0],
                ),
            )
        )
        views = {key: value for key, value in values.items() if isinstance(value, Drawing | Scene)}
        if drawn or views:
            key = hashlib.sha256(f"{self.env.docname}:{path}".encode()).hexdigest()[:12]
            directory = Path(self.env.doctreedir) / "plots" / key
            directory.mkdir(parents=True, exist_ok=True)
            # A download's target is relative to its page: Sphinx reads a leading "/" as the
            # documentation's root, so an absolute path on POSIX would not be found.
            page = Path(self.env.srcdir, self.env.docname).parent
            for name, view in views.items():
                extension = "glb" if isinstance(view, Scene) else "svg"
                artifact = directory / f"{Path(path).stem}-{name}.{extension}"
                view.save(artifact)
                uri = Path(os.path.relpath(artifact, page)).as_posix()
                if isinstance(view, Drawing):
                    # Keep large diagrams outside the example page.
                    shown.append(nodes.image(uri=uri, alt=view.title))
                    title = view.title
                else:
                    title = name.replace("_", " ").capitalize()
                shown.append(
                    nodes.paragraph(
                        "",
                        "",
                        addnodes.download_reference(
                            "", f"{title} ({extension.upper()})", reftarget=uri
                        ),
                    )
                )
            for index, figure in enumerate(drawn, start=1):
                shown.append(
                    nodes.raw(
                        "", f'<figure class="openline-plot">{figure.svg}</figure>', format="html"
                    )
                )
                downloads = nodes.paragraph()
                for extension, content in (("svg", figure.svg.encode()), ("pdf", figure.pdf)):
                    artifact = directory / f"{Path(path).stem}-{index}.{extension}"
                    artifact.write_bytes(content)
                    if downloads.children:
                        downloads += nodes.Text(" or ")
                    downloads += addnodes.download_reference(
                        "",
                        extension.upper(),
                        reftarget=Path(os.path.relpath(artifact, page)).as_posix(),
                    )
                shown.append(downloads)
        return shown


def without_docstring(code: str) -> str:
    """A script's code after its docstring, which its page gives as prose."""
    module = ast.parse(code)
    if ast.get_docstring(module) is None:
        return code
    return "\n".join(code.splitlines()[module.body[0].end_lineno or 0 :])


def display_value(value: object) -> str:
    """Keep quantity units and show raw numbers to five significant digits."""
    return format(value, ".5g") if isinstance(value, (float, complex)) else str(value)


def example_result(selection: str, values: dict[str, Any]) -> nodes.Element:
    """Render named values or the rows of a named table."""
    fields, *headers = (part.strip() for part in selection.split("|"))
    if headers:
        rows = [[display_value(item) for item in row] for row in values[fields]]
        if any(len(row) != len(headers) for row in rows):
            raise ValueError(f"{fields} needs one value per result column")
        return table([(header, "") for header in headers], rows)

    names = [field.strip() for field in fields.split(",")]
    return facts(
        [(name.replace("_", " ").capitalize(), display_value(values[name])) for name in names]
    )


def example_code(code: str, values: dict[str, Any]) -> list[nodes.Node]:
    """Show calculation code, with optional Setup and Plot script regions collapsed in HTML.

    The complete script is always executed and available to download. Other builders retain
    every region as ordinary code. Markers are Python comments, not a second example source.
    """
    regions: list[tuple[str, list[str]]] = [("Calculation", [])]
    outputs: list[nodes.Node] = []
    for line in code.splitlines():
        marker = line.lstrip()
        if marker.startswith("# Results: "):
            outputs.append(example_result(marker.removeprefix("# Results: "), values))
        elif marker in ("# %% Setup", "# %% Calculation", "# %% Plot"):
            regions.append((marker.removeprefix("# %% "), []))
        else:
            regions[-1][1].append(line)
    shown: list[nodes.Node] = []
    for name, lines in regions:
        text = dedent("\n".join(lines)).strip()
        if not text:
            continue
        if name != "Calculation":
            shown.append(nodes.raw("", f"<details><summary>{name}</summary>", format="html"))
        shown.append(
            nodes.literal_block(text, text, language="python", classes=["openline-example"])
        )
        if name != "Calculation":
            shown.append(nodes.raw("", "</details>", format="html"))
    return [*shown, *outputs]


class SourcesDirective(SphinxDirective):
    """Base directive for documents in ``openline_sources``."""

    def documents(self) -> tuple[provenance.Document, ...]:
        folder = self.config.openline_sources
        if not folder:
            raise self.error("Set openline_sources relative to the documentation source directory")
        root = (Path(self.env.srcdir) / folder).resolve()
        found = provenance.documents(root)
        if not found:
            raise self.error(f"No documents in {root}")
        depends.note(self.env, *(path for document in found for path in document.files))
        return found


class References(SourcesDirective):
    """List transcribed and cited documents in IEEE reference format."""

    def run(self) -> list[nodes.Node]:
        listing = nodes.enumerated_list(classes=["openline-references"])
        for document in self.documents():
            if document.used:
                listing += nodes.list_item("", nodes.paragraph("", "", *citation(document)))
        return [listing]


def citation(document: provenance.Document) -> list[nodes.Node]:
    """Format an IEEE reference with publication details or a web access date. A document
    with no public address is cited without a link."""
    found: list[nodes.Node] = []
    if document.url:
        address = urlparse(document.url)
        if address.netloc == "doi.org":
            found = [nodes.Text(" doi: "), web(document.url, address.path[1:]), nodes.Text(".")]
        else:
            online = nodes.Text(" [Online]. Available: ")
            found = [online, web(document.url, address.netloc), nodes.Text(".")]
    if document.published:
        (publication,) = document.published
        return [
            nodes.Text(f"{document.publisher}, "),
            nodes.emphasis(text=document.title),
            nodes.Text(f", {publication.designation}, {publication.year}."),
            *found,
        ]
    retrieved = document.retrieved
    accessed = f"{MONTHS[retrieved.month - 1]} {retrieved.day}, {retrieved.year}"
    return [
        nodes.Text(f"{document.publisher}, \u201c{document.title}.\u201d"),
        *found,
        nodes.Text(f" Accessed: {accessed}."),
    ]


def web(url: str, text: str) -> nodes.reference:
    """A link to a page on the web."""
    return nodes.reference("", text, refuri=url)


class Validation(SourcesDirective):
    """How near openline's calculations come to what listings print: each check summarized
    (``summary``), or the 95th percentile of each standard's differences (``standards``)."""

    option_spec: ClassVar[OptionSpec] = {
        "view": lambda text: directives.choice(text, ("summary", "standards"))
    }

    def run(self) -> list[nodes.Node]:
        found = compared(self.documents())
        if self.options.get("view", "summary") == "standards":
            return standards(found)
        return summary(found, self.env.docname)


_COMPARED: dict[tuple[tuple[str, int], ...], validation.Compared] = {}


def compared(found: tuple[provenance.Document, ...]) -> validation.Compared:
    """Every check's comparisons, calculated once for the documents as they stand."""
    stamp = tuple(sorted((str(p), p.stat().st_mtime_ns) for d in found for p in d.files))
    if stamp not in _COMPARED:
        _COMPARED.clear()
        _COMPARED[stamp] = validation.comparisons(found)
    return _COMPARED[stamp]


def percent(fraction: float) -> str:
    """A fraction as a percentage to two places: ``0.38``."""
    return f"{100 * fraction:.2f}"


def summary(found: validation.Compared, docname: str) -> list[nodes.Node]:
    """Each check: its comparisons, their median and 95th percentile, its bound, and the
    largest, linked to its conductor."""
    rows: list[list[Cell]] = []
    for check, comparisons in found:
        given = validation.summary(comparisons)
        worst = validation.largest(comparisons)
        largest: Cell = percent(given.largest)
        if worst.design is not None:  # the conductor's name on hover
            linked = link(percent(given.largest), catalog.reference(worst.design), docname)
            largest = nodes.abbreviation("", "", linked, explanation=worst.design.title)
        rows.append(
            [
                check.label,
                str(given.compared),
                signed(100 * given.median),
                percent(given.percentile),
                f"{100 * check.bound:.1f}",
                largest,
            ]
        )
    headers = [
        ("Value", ""),
        ("Compared", ""),
        ("Median", "%"),
        ("95th percentile", "%"),
        ("Bound", "%"),
        ("Largest", "%"),
    ]
    return [
        table(headers, rows, numeric={1, 2, 3, 4, 5}),
        note(
            "Relative difference: openline's ÷ the listing's\u2212 1; positive where openline's is "
            "higher. Construction compares the catalog's wires with each listing's; the rest, what "
            "openline calculates with what the listing reports. Largest links to its conductor. "
            "AC resistance, GMR and ampacity leave out cores that magnetize."
        ),
    ]


def standards(found: validation.Compared) -> list[nodes.Node]:
    """Each standard's 95th percentile of each value, its listings beneath, marked where it
    passes the value's bound."""
    rows: list[list[Cell]] = []
    for standard, row in validation.by_standard(found).items():
        cells: list[Cell] = [standard]
        for column, _ in validation.STANDARDS:
            if column not in row:
                cells.append("")
                continue
            given, bound = row[column]
            cell = nodes.inline()
            over = ["over"] if given.percentile > bound else []
            cell += nodes.inline(text=percent(given.percentile), classes=over)
            cell += nodes.inline(text=str(given.compared), classes=["count"])
            cells.append(cell)
        rows.append(cells)
    headers = [("Standard", ""), *((column, "%") for column, _ in validation.STANDARDS)]
    return [
        table(headers, rows, numeric=set(range(1, len(validation.STANDARDS) + 1))),
        note("95th percentile, listings beneath. Red: past the value's bound."),
    ]


def signed(percent: float) -> str:
    """A percentage to two places, with its sign: ``+0.26``; ``0.00`` where it rounds to none."""
    rounded = round(percent, 2)
    return f"{rounded:+.2f}" if rounded else "0.00"
