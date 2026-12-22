"""Shared repository paths and example models.

The tests mirror the code: ``openline/`` the library, ``docs/`` what readers see (the Sphinx
extension, figures, examples, and the validation of the catalog against its sources)."""

import runpy
from pathlib import Path

import pytest

from openline import drawing, geometry
from openline.catalog.structures.tower import PATAGOTITAN


@pytest.fixture(scope="session")
def root(pytestconfig: pytest.Config) -> Path:
    """The repository."""
    return pytestconfig.rootpath


@pytest.fixture(scope="session")
def sources(root: Path) -> Path:
    """The transcribed documents: ``sources/<publisher>/<document>/``."""
    return root / "sources"


@pytest.fixture(scope="session")
def tower_scene() -> drawing.Scene:
    return drawing.scene(PATAGOTITAN)


@pytest.fixture(scope="session")
def installed_span(root: Path) -> geometry.Assembly:
    model = runpy.run_path(str(root / "examples/lines/patagotitan.py"))["assembly"]
    assert isinstance(model, geometry.Assembly)
    return model
