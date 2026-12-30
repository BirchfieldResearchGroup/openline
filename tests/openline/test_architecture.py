"""Keep the engineering library independent of presentation and repository scripts."""

import ast
import subprocess
import sys
from collections.abc import Iterator
from importlib.util import resolve_name
from pathlib import Path


def _imports(path: Path, src: Path) -> Iterator[tuple[int, str]]:
    package = ".".join(path.parent.relative_to(src).parts)
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            module = resolve_name("." * node.level + (node.module or ""), package)
            for alias in node.names:
                yield node.lineno, f"{module}.{alias.name}"
        elif isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name


def test_library_boundaries(root: Path) -> None:
    src = root / "src"
    library = src / "openline"
    for path in library.rglob("*.py"):
        domain = path.relative_to(library).with_suffix("").parts[0]
        for line, name in _imports(path, src):
            where = f"{path.relative_to(root)}:{line} imports {name}"
            package, *parts = name.split(".")
            assert package not in {"tools", "examples", "openline_sphinx", "tests"}, where
            if package != "openline" or not parts or parts[0] == domain:
                continue
            assert not any(part.startswith("_") for part in parts), where
            if domain != "drawing":
                assert parts[0] != "drawing", where


def test_line_calculations_import_without_drawing_or_cad_packages() -> None:
    subprocess.run(
        [
            sys.executable,
            "-c",
            """import sys
from openline import electrical, geometry, mechanical, ratings, structures
assert not {'openline.drawing', 'OCP', 'ezdxf', 'matplotlib', 'mitsuba'} & sys.modules.keys()
""",
        ],
        check=True,
    )


def test_conductor_queries_do_not_build_structure_models() -> None:
    subprocess.run(
        [
            sys.executable,
            "-c",
            """import sys
from openline import catalog
from openline.conductors import Conductor
first=catalog.of(Conductor)[0]
assert catalog.resolve(catalog.reference(first)) is first
assert "openline.catalog.structures.tower" not in sys.modules
""",
        ],
        check=True,
    )
