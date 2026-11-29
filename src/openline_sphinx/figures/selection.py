"""A table cell that selects the same point in its specification's diagram."""

from typing import Any

from docutils import nodes
from sphinx.application import Sphinx


class Selection(nodes.Inline, nodes.TextElement):
    """A point label; the figure controller adds its button when a diagram is present."""


def visit_html(writer: Any, node: Selection) -> None:
    attrs = {"data-ol-key": node["key"]} if node["key"] else {}
    if choice := node.get("choice"):
        attrs |= {"data-ol-option": choice.axis, "data-ol-value": choice.key}
    writer.body.append(
        writer.starttag(node, "span", "", CLASS="ol-selection" if node["key"] else "", **attrs)
    )


def depart_html(writer: Any, _node: Selection) -> None:
    writer.body.append("</span>")


def text(_writer: Any, _node: Selection) -> None:
    pass


def setup(app: Sphinx) -> None:
    app.add_node(
        Selection,
        html=(visit_html, depart_html),
        latex=(text, text),
        text=(text, text),
        man=(text, text),
        texinfo=(text, text),
    )
