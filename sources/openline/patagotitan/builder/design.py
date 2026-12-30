"""Proposed design schedules, indexed independently of the drawing captions."""

import json
from functools import cache
from pathlib import Path
from typing import Any

table = Path(__file__).resolve().parents[1] / "design.json"


@cache
def read_design() -> dict[str, Any]:
    """Read all proposed schedules from the same revision."""
    data: dict[str, Any] = json.loads(table.read_text(encoding="utf8"))
    return data
