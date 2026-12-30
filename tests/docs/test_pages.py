"""The generated pages: one per catalog module and per design, one per example script, each
written where it changed and every other file of its tree removed."""

import ast
from pathlib import Path

import pytest

from openline import catalog
from openline.catalog.conductors.astm import b231, b232
from openline.conductors import Conductor
from openline_sphinx import pages
from openline_sphinx.presentation.conductors import grids, nominal


def argument(page: str, directive: str) -> str:
    """What a page gives a directive: ``conductors.astm.b232`` of ``openline:catalog``."""
    return page.split(f"{{{directive}}} ")[1].partition("\n")[0]


TREES = {
    "conductors": pages.conductor_pages,
    "structures": pages.structure_pages,
    "hardware": pages.hardware_pages,
}


@pytest.mark.parametrize("collection", TREES)
def test_each_catalog_module_has_a_table_and_each_design_a_specification(collection: str) -> None:
    written = TREES[collection]()
    tables = [argument(p, "openline:catalog") for p in written.values() if "openline:catalog" in p]
    assert sorted(tables) == sorted(tuple(g.key for g in catalog.groups(collection)))
    specifications = [page for page in written.values() if "openline:spec" in page]
    assert sorted(argument(page, "openline:spec") for page in specifications) == sorted(
        f"{module}.{name}" for module in tables for name in catalog.group(module).entries
    )
    for page in specifications:  # an orphan, described, titled by its design's title
        assert page.startswith("---\norphan: true\nmyst:\n  html_meta:\n    description: ")
        title, details = pages.named(catalog.resolve(argument(page, "openline:spec")))
        assert f"\n# {title}\n" in page
        assert ", ".join(details) in page
        assert ":catalog:\n" in page


def test_each_example_has_a_page_titled_by_its_docstring(root: Path, tmp_path: Path) -> None:
    examples = root / "examples"
    written = pages.example_pages(examples, tmp_path)
    scripts = sorted(p for p in examples.glob("*/*.py") if p.name != "__init__.py")
    assert sorted(written) == sorted(
        [f"{script.parent.name}/{script.stem}.md" for script in scripts]
        + [f"{readme.parent.name}/index.md" for readme in examples.glob("*/README.md")]
    )  # each script listed in its group's README
    for script in scripts:
        page = written[f"{script.parent.name}/{script.stem}.md"]
        docstring = ast.get_docstring(ast.parse(script.read_text(encoding="utf-8")))
        assert docstring
        assert page.startswith("---\nmyst:\n  html_meta:\n    description: ")
        assert f"\n# {docstring.splitlines()[0]}\n" in page
        path = tmp_path / script.parent.name / argument(page, "openline:example")
        assert path.resolve() == script.resolve()


def test_writing_rewrites_what_changed_and_removes_the_rest(tmp_path: Path) -> None:
    given = {"standard/index.md": "# Standard\n", "standard/drake.md": "# Drake\n"}
    pages.write(tmp_path, given)
    written = {path: path.stat().st_mtime_ns for path in tmp_path.rglob("*.md")}
    pages.write(tmp_path, given)
    assert {path: path.stat().st_mtime_ns for path in written} == written

    (tmp_path / "standard" / "notes.md").write_text("Not generated", encoding="utf-8")
    pages.write(tmp_path, {"index.md": "# Conductors\n"})
    assert [path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*")] == ["index.md"]


def test_a_catalog_group_refuses_a_second_class() -> None:
    from openline.catalog._group import Group

    with pytest.raises(ValueError, match="must list designs of one class"):
        Group("test.b232", type(b232.DRAKE), __file__, {"ARBUTUS": b231.ARBUTUS})


@pytest.mark.parametrize("module", tuple(g.key for g in catalog.groups("conductors")))
def test_a_standard_lists_conductors_by_code_word_then_by_each_way_of_sizing(module: str) -> None:
    # Each conductor once: those known by a code word, then a table for each way the rest are
    # sized, kcmil apart from mm², each table by size, as a standard's tables order them.
    listed = {
        name: design
        for name, design in catalog.group(module).entries.items()
        if isinstance(design, Conductor)
    }
    found = grids(list(listed.items()))
    assert sorted(constant for grid in found for constant, _ in grid.rows) == sorted(listed)
    kinds = [
        {
            "named" if listed[c].code_words else type(listed[c].designation).__name__
            for c, _ in grid.rows
        }
        for grid in found
    ]
    assert all(len(kind) == 1 for kind in kinds)
    assert all("named" not in kind for kind in kinds[1:])  # code words first
    for grid in found:
        sizes = [nominal(listed[constant].designation) for constant, _ in grid.rows]
        assert sizes == sorted(sizes)
