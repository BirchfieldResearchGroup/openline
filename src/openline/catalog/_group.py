"""An immutable catalog table and its exact entry keys."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from openline.records import Design


@dataclass(frozen=True, slots=True)
class Group[T: Design]:
    key: str
    cls: type[T]
    source: str
    entries: Mapping[str, T]
    aliases: Mapping[str, str] = field(default_factory=dict)
    resources: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if any(type(value) is not self.cls for value in self.entries.values()):
            raise ValueError(f"{self.key} must list designs of one class")
        if any(
            alias in self.entries or target not in self.entries
            for alias, target in self.aliases.items()
        ):
            raise ValueError(f"{self.key} has an invalid alias")
        object.__setattr__(self, "entries", MappingProxyType(dict(self.entries)))
        object.__setattr__(self, "aliases", MappingProxyType(dict(self.aliases)))

    def __getitem__(self, key: str) -> T:
        return self.entries[self.aliases.get(key, key)]

    def keys_for(self, key: str) -> tuple[str, ...]:
        """Canonical key and all alternate references for an entry."""
        canonical = self.aliases.get(key, key)
        if canonical not in self.entries:
            raise KeyError(key)
        return (canonical, *(k for k, target in self.aliases.items() if target == canonical))
