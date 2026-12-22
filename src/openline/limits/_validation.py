"""Shared validation of project limits and design inputs."""

import math
from collections.abc import Callable, Collection
from typing import Any

from openline import units as u


def positive(unit: type[u.Quantity[Any]], *items: u.Quantity[Any] | None) -> None:
    for item in items:
        if item is not None and (not isinstance(item, unit) or not 0 < item.si < math.inf):
            raise ValueError(f"expected a positive finite {unit.__name__.lower()}")


def fraction(value: float) -> None:
    if isinstance(value, bool) or not 0 < value < math.inf:
        raise ValueError("expected a positive finite ratio")


def index[K, V](items: tuple[V, ...], key: Callable[[V], K], valid: Collection[K]) -> dict[K, V]:
    selections: dict[K, V] = {}
    for item in items:
        mark = key(item)
        if mark not in valid:
            raise ValueError(f"unknown selection {mark}")
        if mark in selections:
            raise ValueError(f"duplicate selection {mark}")
        selections[mark] = item
    return selections
