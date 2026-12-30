"""Catalog structures."""

from . import frame, pole, tower

__all__ = ["frame", "pole", "tower"]


tables = (
    frame.group,
    pole.group,
    tower.group,
)
