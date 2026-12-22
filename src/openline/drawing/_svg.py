"""Points and dimensions in SVG drawing units."""

from html import escape
from typing import NamedTuple


class XY(NamedTuple):
    """A point in a figure, its y downwards."""

    x: float
    y: float


def number(value: float) -> str:
    """A coordinate to a tenth of a unit, as briefly as it prints: ``12.3``, ``-4``."""
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def dimension(start: XY, end: XY, label: str, offset: float, *, vertical: bool = False) -> str:
    """A dimension between two points, drawn ``offset`` beyond them, its extension lines back to
    the points: above a horizontal one, or below where ``offset`` is negative; right of a
    vertical one, or left."""
    tick = 3
    beyond = tick if offset > 0 else -tick
    if not vertical and abs(start.y - end.y) < abs(start.x - end.x):
        y = min(start.y, end.y) - offset
        lines = (
            f"M{number(start.x)},{number(start.y)}V{number(y - beyond)}"
            f"M{number(end.x)},{number(end.y)}V{number(y - beyond)}"
            f"M{number(start.x)},{number(y)}H{number(end.x)}"
        )
        x, mark = (start.x + end.x) / 2, (start, end)
        text = f'x="{number(x)}" y="{number(y)}" dy="-0.5em"'
        ticks = "".join(
            f"M{number(p.x - tick)},{number(y + tick)}l{2 * tick},{-2 * tick}" for p in mark
        )
    else:
        x = max(start.x, end.x) + offset if offset > 0 else min(start.x, end.x) + offset
        lines = (
            f"M{number(start.x)},{number(start.y)}H{number(x + beyond)}"
            f"M{number(end.x)},{number(end.y)}H{number(x + beyond)}"
            f"M{number(x)},{number(start.y)}V{number(end.y)}"
        )
        middle = number((start.y + end.y) / 2)
        text = (
            f'x="{number(x)}" y="{middle}" dy="-0.5em" transform="rotate(-90,{number(x)},{middle})"'
        )
        ticks = "".join(
            f"M{number(x - tick)},{number(p.y + tick)}l{2 * tick},{-2 * tick}" for p in (start, end)
        )
    return (
        f'<g class="ol-dimension"><path d="{lines}{ticks}"/><text {text}>{escape(label)}</text></g>'
    )
