"""Exact references, lookup by engineering type, and name search across shipped designs."""

from functools import cache
from importlib import import_module
from typing import TYPE_CHECKING, Any

from openline.conductors import Conductor
from openline.hardware import Hardware
from openline.records import Design
from openline.structures import Structure

from ._group import Group as Group

if TYPE_CHECKING:
    from . import conductors, hardware, structures


_FAMILIES: dict[str, type[Design]] = {
    "conductors": Conductor,
    "hardware": Hardware,
    "structures": Structure,
}


def __getattr__(name: str) -> Any:
    if name in _FAMILIES:
        return import_module(f".{name}", __name__)
    raise AttributeError(name)


__all__ = [
    "Group",
    "conductors",
    "group",
    "groups",
    "hardware",
    "named",
    "of",
    "reference",
    "resolve",
    "structures",
]


@cache
def _tables(collection: str) -> dict[str, Group[Any]]:
    if collection not in _FAMILIES:
        return {}
    tables = import_module(f".{collection}", __name__).tables
    by_key = {table.key: table for table in tables}
    if len(by_key) != len(tables):
        raise ValueError("duplicate catalog table identifier")
    return by_key


def groups(collection: str) -> tuple[Group[Any], ...]:
    """Tables in a collection, in catalog order."""
    return tuple(_tables(collection).values())


def group(key: str) -> Group[Any]:
    """A catalog table by its identifier."""
    try:
        return _tables(key.partition(".")[0])[key]
    except KeyError:
        raise ValueError(f"Unknown catalog table: {key}") from None


def resolve(reference: str) -> Design:
    """A design by exact qualified key, including a documented alias."""
    prefix, _, key = reference.rpartition(".")
    try:
        value: Design = _tables(prefix.partition(".")[0])[prefix][key]
    except KeyError:
        raise ValueError(f"Unknown design: {reference}") from None
    return value


@cache
def _references(collection: str) -> dict[int, str]:
    return {
        id(value): f"{table.key}.{key}"
        for table in _tables(collection).values()
        for key, value in table.entries.items()
    }


def reference(design: Design) -> str:
    """The exact catalog key of a listed object. Custom designs have no catalog key."""
    for name, cls in _FAMILIES.items():
        if isinstance(design, cls) and (key := _references(name).get(id(design))):
            return key
    raise ValueError("Design does not belong to the catalog")


@cache
def _ordered(collection: str) -> tuple[Design, ...]:
    members = (value for table in groups(collection) for value in table.entries.values())
    return tuple(sorted(members, key=lambda design: design.order))


def of[T: Design](cls: type[T]) -> tuple[T, ...]:
    """All catalog instances of a type in their collection's design order."""
    return tuple(
        design
        for collection, family in _FAMILIES.items()
        if issubclass(family, cls) or issubclass(cls, family)
        for design in _ordered(collection)
        if isinstance(design, cls)
    )


def named[T: Design](word: str, cls: type[T]) -> tuple[T, ...]:
    """All designs of a type known by this word, ignoring case."""
    folded = word.casefold()
    return tuple(design for design in of(cls) if any(n.casefold() == folded for n in design.names))
