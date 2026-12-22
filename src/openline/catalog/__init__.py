"""Exact references, lookup by engineering type, and name search across shipped designs."""

from functools import cache
from typing import Any

from openline.records import Design

from . import conductors, hardware, structures
from ._group import Group as Group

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

_TABLES: tuple[Group[Any], ...] = (
    conductors.astm.a460_30ehs.group,
    conductors.astm.a460_30hs.group,
    conductors.astm.a460_40hs.group,
    conductors.astm.a475_ehs.group,
    conductors.astm.a475_hs.group,
    conductors.astm.b231.group,
    conductors.astm.b232.group,
    conductors.astm.b399.group,
    conductors.astm.b416.group,
    conductors.astm.b524.group,
    conductors.astm.b549.group,
    conductors.astm.b778.group,
    conductors.astm.b779.group,
    conductors.astm.b779_aw.group,
    conductors.astm.b856.group,
    conductors.astm.b856_aw.group,
    conductors.astm.b857.group,
    conductors.astm.b857_aw.group,
    conductors.bs.bs_en50182_al3.group,
    conductors.csa.c49.group,
    conductors.csa.c61089.group,
    conductors.csa.c61089_a1.group,
    conductors.iec.a1.group,
    conductors.iec.a1_a2.group,
    conductors.iec.a1_a3.group,
    conductors.iec.a1_syz.group,
    conductors.iec.a2.group,
    conductors.iec.a2_syz.group,
    conductors.iec.a3.group,
    conductors.iec.a3_syz.group,
    hardware.composite_string.group,
    hardware.damper.group,
    hardware.disc_string.group,
    hardware.insulator_string.group,
    hardware.spacer.group,
    hardware.yoke.group,
    structures.frame.group,
    structures.pole.group,
    structures.tower.group,
)

_BY_KEY = {table.key: table for table in _TABLES}
if len(_BY_KEY) != len(_TABLES):
    raise ValueError("duplicate catalog table identifier")


def groups(collection: str) -> tuple[Group[Any], ...]:
    """Tables in a collection, in catalog order."""
    return tuple(table for table in _TABLES if table.key.partition(".")[0] == collection)


def group(key: str) -> Group[Any]:
    """A catalog table by its identifier."""
    try:
        return _BY_KEY[key]
    except KeyError:
        raise ValueError(f"Unknown catalog table: {key}") from None


def resolve(reference: str) -> Design:
    """A design by exact qualified key, including a documented alias."""
    prefix, _, key = reference.rpartition(".")
    try:
        value: Design = _BY_KEY[prefix][key]
    except KeyError:
        raise ValueError(f"Unknown design: {reference}") from None
    return value


@cache
def _references() -> dict[int, str]:
    return {
        id(value): f"{table.key}.{key}" for table in _TABLES for key, value in table.entries.items()
    }


def reference(design: Design) -> str:
    """The exact catalog key of a listed object. Custom designs have no catalog key."""
    try:
        return _references()[id(design)]
    except KeyError:
        raise ValueError("Design does not belong to the catalog") from None


@cache
def _ordered(collection: str) -> tuple[Design, ...]:
    members = (value for table in groups(collection) for value in table.entries.values())
    return tuple(sorted(members, key=lambda design: design.order))


def of[T: Design](cls: type[T]) -> tuple[T, ...]:
    """All catalog instances of a type in their collection's design order."""
    return tuple(
        design
        for collection in ("conductors", "hardware", "structures")
        if any(issubclass(table.cls, cls) for table in groups(collection))
        for design in _ordered(collection)
        if isinstance(design, cls)
    )


def named[T: Design](word: str, cls: type[T]) -> tuple[T, ...]:
    """All designs of a type known by this word, ignoring case."""
    folded = word.casefold()
    return tuple(design for design in of(cls) if any(n.casefold() == folded for n in design.names))
