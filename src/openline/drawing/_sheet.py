"""Standalone SVG sheets with optional raster export."""

from dataclasses import dataclass, field
from html import escape
from os import PathLike
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Drawing:
    """A self-contained drawing. Display it with ``svg()`` or write it with ``save(path)``."""

    title: str
    """The subject and view."""
    _source: str = field(repr=False)

    def svg(self) -> str:
        """SVG text, ready for a file or an HTML document."""
        return self._source

    def save(self, path: str | PathLike[str]) -> None:
        """Write an SVG or PNG, chosen by extension. PNG requires ``openline[drawing]``."""
        target = Path(path)
        match target.suffix.lower():
            case ".svg":
                target.write_text(self.svg(), encoding="utf-8", newline="\n")
            case ".png":
                try:
                    from resvg_py import svg_to_bytes
                except ModuleNotFoundError as exc:
                    raise ImportError("PNG output requires openline[drawing]") from exc
                target.write_bytes(svg_to_bytes(svg_string=self.svg(), zoom=2))
            case _:
                raise ValueError("use a .svg or .png file extension")


def sheet(
    subject: str, view: str, width: float, height: float, body: str, description: str
) -> Drawing:
    """A white sheet with a title strip above the drawing, dimensions in drawing units."""
    title = f"{subject}, {view.lower()}"
    total = height + 122
    # Leave the page's own SVG and text styles alone when this is embedded in HTML.
    source = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" height="{total:g}" '
        f'viewBox="0 0 {width:g} {total:g}" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title><desc>{escape(description)}</desc>"
        "<style>"
        '.ol-sheet text{font-family:Arial,"DejaVu Sans",sans-serif;fill:#18384b}'
        ".ol-sheet .ol-subtitle{fill:#00746d;font-size:18px;letter-spacing:1px}"
        ".ol-sheet .ol-label,.ol-sheet .ol-dimension text"
        "{font-size:18px;text-anchor:middle;paint-order:stroke;stroke:white;stroke-width:4}"
        ".ol-sheet .ol-view{font-weight:bold}"
        ".ol-sheet .ol-dimension path,.ol-sheet .ol-rule{stroke:#648494;fill:none}"
        ".ol-sheet .ol-hatch{stroke:#a0b8c4;fill:none}"
        ".ol-sheet .ol-ink{stroke:#294e64;fill:none;stroke-linejoin:round}"
        ".ol-sheet .ol-disc{stroke:#04766e;fill:#a6e0d6}"
        ".ol-sheet .ol-conductor{fill:#b34c12}"
        ".ol-sheet .ol-dot{stroke:#18384b;fill:white;stroke-width:1.5}"
        '.ol-sheet [data-ol-wire="phase"] .ol-dot{stroke:white;fill:#b34c12}'
        ".ol-sheet .ol-hit,.ol-sheet .ol-ring{display:none}"
        "</style>"
        '<rect width="100%" height="100%" fill="white"/>'
        '<g class="ol-sheet">'
        f'<text x="40" y="57" font-size="32" font-weight="bold">{escape(subject)}</text>'
        f'<text class="ol-subtitle" x="{width - 40:g}" y="55" text-anchor="end">'
        f"{escape(view.upper())}</text>"
        f'<path d="M40,82H{width - 40:g}" stroke="#b8ccd2"/>'
        f'<g transform="translate(0,100)">{body}</g></g></svg>'
    )
    return Drawing(title, source)
