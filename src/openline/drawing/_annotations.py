"""Shared linework and type for engineering sheets."""

from html import escape

_INK = "#18384b"
_TEAL = "#00746d"
_AMBER = "#b4491e"
_RULE = "#c7d6dd"
_MUTED = "#476578"


def _text(
    x: float,
    y: float,
    label: str,
    *,
    color: str = _INK,
    size: int = 17,
    align: str = "start",
    bold: bool = False,
) -> str:
    weight = "bold" if bold else "normal"
    return (
        f'<text x="{x:g}" y="{y:g}" text-anchor="{align}" '
        f'style="fill:{color};font-size:{size}px;font-weight:{weight}">'
        f"{escape(label)}</text>"
    )


def _rule(x: float, y: float, w: float, h: float = 0, color: str = _RULE) -> str:
    return f'<path d="M{x:g},{y:g}l{w:g},{h:g}" stroke="{color}"/>'


def _trace(points: list[tuple[float, float]], color: str, title: str, width: float = 2) -> str:
    path = "L".join(f"{x:.3f},{y:.3f}" for x, y in points)
    return (
        f'<path d="M{path}" fill="none" stroke="{color}" '
        f'stroke-width="{width:g}" stroke-linejoin="round">'
        f"<title>{escape(title)}</title></path>"
    )


def _number(value: float) -> str:
    return f"{value:.4g}" if abs(value) >= 1e-8 else "0"
