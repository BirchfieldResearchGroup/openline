"""The quickstart in README.md and docs/index.md runs and gives what its comments say."""

import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parents[2]


@pytest.mark.parametrize("page", ["README.md", "docs/index.md"])
def test_the_quickstart_gives_what_its_comments_say(page: str) -> None:
    (code,) = re.findall(r"```python\n(.*?)```", (ROOT / page).read_text(encoding="utf-8"), re.S)
    found: dict[str, Any] = {}
    exec(code, found)
    said = re.findall(r"^(\w+) = .*  # (.+)$", code, re.M)
    assert said
    assert [(name, str(found[name])) for name, _ in said] == said
