"""Responsive SVG wrappers and interactive controls for documentation figures."""

from html import escape

from openline.drawing._svg import number

LABEL = 14  # a label's size on screen, in pixels, at any width (figures.js keeps it)
WIDTH = 760  # the width a figure is drawn for, in pixels, where no script sizes its labels


def svg(
    kind: str,
    box: tuple[float, float, float, float],
    title: str,
    description: str,
    body: str,
    *,
    interactive: bool,
) -> str:
    """A figure's svg: ``ol-<kind>``, scaled to its container, its labels sized for its width
    until figures.js sizes them for the screen. Its title and description name it to a reader as
    an attribute, not text, so that what searches and crawlers read of a page is its own."""
    left, top, width, height = box
    label = LABEL * width / WIDTH
    name = f"{title}. {description}" if description else title
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="ol-diagram ol-{kind}"'
        f' viewBox="{number(left)} {number(top)} {number(width)} {number(height)}"'
        f' style="--ol-label-size:{label:.3g}px" role="{"group" if interactive else "img"}"'
        f' aria-label="{escape(name, True)}">{body}</svg>'
    )


def controls(interactive: bool, label: str) -> str:
    """What makes a part of an interactive figure a button, named for a reader."""
    if not interactive:
        return ""
    return f' role="button" tabindex="0" aria-pressed="false" aria-label="{escape(label, True)}"'
