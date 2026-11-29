"""One journal style for example figures, inline SVG, and vector downloads."""

import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from io import BytesIO, StringIO
from pathlib import Path
from typing import NamedTuple

import openline

STYLE_FILE = Path(openline.__file__).with_name("gallery.mplstyle")


class Plot(NamedTuple):
    svg: str
    pdf: bytes


@contextmanager
def drawing() -> Iterator[list[Plot]]:
    """Capture each example figure as SVG and PDF, in the documentation's style."""
    found: list[Plot] = []
    try:
        import matplotlib
    except ImportError:
        yield found
        return
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    with (
        plt.style.context("openline.gallery"),
        warnings.catch_warnings(),
    ):
        warnings.filterwarnings("ignore", message=".*cannot be shown", category=UserWarning)
        try:
            yield found
            for number in plt.get_fignums():
                figure = plt.figure(number)
                title = figure.get_label() or "Example figure"
                drawn = StringIO()
                figure.savefig(drawn, format="svg", metadata={"Date": None, "Title": title})
                markup = drawn.getvalue()
                svg = markup[markup.index("<svg") :]
                pdf = BytesIO()
                figure.savefig(
                    pdf,
                    format="pdf",
                    metadata={"CreationDate": None, "ModDate": None, "Title": title},
                )
                found.append(Plot(svg, pdf.getvalue()))
        finally:
            plt.close("all")
