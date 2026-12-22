"""Portable calculation book. Only PDF rendering imports optional libraries."""

from csv import writer
from html import escape
from io import BytesIO
from itertools import zip_longest
from pathlib import Path
from textwrap import wrap

from . import Report


def csv(report: Report, target: Path) -> None:
    """Long format preserves the table, row and field of every value."""
    with target.open("w", encoding="utf-8", newline="") as stream:
        out = writer(stream)
        out.writerow(("Table", "Row", "Field", "Value"))
        for t in report._tables:
            for n, row in enumerate(t.rows, 1):
                for key, value in zip(t.columns, row, strict=True):
                    out.writerow((t.title, n, key, value))


_STYLE = """
body{font:15px/1.5 system-ui,sans-serif;color:#18384b;max-width:1120px;margin:auto;padding:3vw}
h1{font-size:2.3em;margin:0;line-height:1.1} h2{font-size:1.3em;margin:2.2em 0 .6em}
header{padding:1.5em 0;border-top:6px solid #00746d} small{color:#00746d;letter-spacing:.12em}
section{overflow:auto} table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
td,th{text-align:left;padding:.58em .75em;vertical-align:top;border-bottom:1px solid #dae5e9}
th{color:#fff;background:#244b60;white-space:nowrap} td{overflow-wrap:anywhere;min-width:4em}
tr:nth-child(even){background:#f3f7f8} .pass{color:#00665e;font-weight:600}
.fail,.failed,.incomplete,.missing{color:#a53c12;font-weight:600}
svg{width:100%;height:auto} figure{margin:2em 0;break-inside:avoid}
@media print{body{font-size:9pt;padding:0} h2{break-after:avoid} tr{break-inside:avoid}
section{overflow:visible} th{white-space:normal;color:#18384b} td{min-width:0}}
"""


def html(report: Report, target: Path) -> None:
    title = escape(report.title)
    with target.open("w", encoding="utf-8", newline="\n") as stream:
        emit = stream.write
        emit(
            f'<!doctype html><html lang="en"><meta charset="utf-8"><title>{title}</title>'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<style>{_STYLE}</style><body><header><small>OPENLINE / STRUCTURAL ANALYSIS</small>"
            f"<h1>{title}</h1></header>"
        )
        for i, t in enumerate(report._tables):
            emit(f"<h2>{escape(t.title)}</h2><section><table><thead><tr>")
            for key in t.columns:
                emit(f'<th scope="col">{escape(key)}</th>')
            emit("</tr></thead><tbody>")
            for row in t.rows:
                emit("<tr>")
                for value in row:
                    css = (
                        value
                        if value in {"pass", "fail", "failed", "incomplete", "missing"}
                        else ""
                    )
                    emit(f'<td class="{css}">{escape(value)}</td>')
                emit("</tr>")
            emit("</tbody></table></section>")
            if i == 1:
                for picture in report.drawings:
                    emit(f"<figure>{picture.svg()}</figure>")
        emit("</body></html>")


def pdf(report: Report, target: Path) -> None:
    """Paginate wrapped rows and repeat headings on landscape A4 pages."""
    try:
        from matplotlib import rc_context
        from matplotlib.backends.backend_pdf import PdfPages
        from matplotlib.figure import Figure
        from matplotlib.image import imread
        from resvg_py import svg_to_bytes
    except ModuleNotFoundError as exc:
        raise ImportError("PDF output requires openline[reports]") from exc

    width, height = 842, 595
    ink, accent = "#18384b", "#00746d"
    # Reports have fixed page coordinates, independent of plotting styles.
    with (
        rc_context(
            {
                "figure.constrained_layout.use": False,
                "figure.autolayout": False,
                "text.usetex": False,
                "savefig.bbox": None,
                "savefig.facecolor": "white",
            }
        ),
        PdfPages(
            target, metadata={"Title": report.title, "Creator": "OpenLine", "CreationDate": None}
        ) as book,
    ):
        page = 0

        def start() -> Figure:
            nonlocal page
            page += 1
            fig = Figure(figsize=(width / 72, height / 72), facecolor="white")
            fig.text(
                0.04,
                0.94,
                "OPENLINE   /   STRUCTURAL ANALYSIS",
                size=10,
                color=accent,
                weight="bold",
            )
            fig.text(
                0.96, 0.94, report.title[:62], size=12, ha="right", color=ink, parse_math=False
            )
            fig.text(0.04, 0.04, report.revision[:85], size=9, color=ink, parse_math=False)
            fig.text(0.96, 0.04, f"{page}", size=9, ha="right", color=ink)
            return fig

        fig = start()
        y = 539
        for table_number, t in enumerate(report._tables):
            # Allocate 150 monospaced characters across columns, capping long cells.
            sizes = [max(map(len, col)) for col in zip(t.columns, *t.rows, strict=True)]
            widths = [min(12, max(4, n)) for n in sizes]
            while sum(widths) < 150 - 2 * len(widths):
                k = max(range(len(sizes)), key=lambda i: sizes[i] - widths[i])
                if widths[k] >= sizes[k]:
                    break
                widths[k] += 1

            def lines(row: tuple[str, ...], widths: list[int] = widths) -> list[str]:
                chunks = [
                    wrap(cell, n, break_on_hyphens=False) or [""]
                    for cell, n in zip(row, widths, strict=True)
                ]
                return [
                    "  ".join(v.ljust(n) for v, n in zip(line, widths, strict=True))
                    for line in zip_longest(*chunks, fillvalue="")
                ]

            heading = lines(t.columns)
            need_title = True
            for row in t.rows:
                body = lines(row)
                while body:
                    if y < 48 + min(len(body), 12) * 11 + (
                        39 + 11 * len(heading) if need_title else 0
                    ):
                        book.savefig(fig)
                        fig = start()
                        y = 539
                        need_title = True
                    if need_title:
                        fig.text(
                            0.04, y / height, t.title, color=ink, size=13, weight="bold", va="top"
                        )
                        y -= 22
                        fig.text(
                            0.04,
                            y / height,
                            "\n".join(heading),
                            family="monospace",
                            color=accent,
                            size=8.4,
                            va="top",
                            weight="bold",
                            parse_math=False,
                        )
                        y -= 11 * len(heading) + 5
                        need_title = False
                    n = max(1, (y - 43) // 11)
                    fig.text(
                        0.04,
                        y / height,
                        "\n".join(body[:n]),
                        family="monospace",
                        size=8.4,
                        va="top",
                        color="#a53c12"
                        if any(s in row for s in ("fail", "failed", "missing", "incomplete"))
                        else ink,
                        parse_math=False,
                    )
                    y -= 11 * len(body[:n]) + 4
                    body = body[n:]
            y -= 14
            if table_number == 1 and report.drawings:
                book.savefig(fig)
                for picture in report.drawings:
                    fig = start()
                    raw = svg_to_bytes(svg_string=picture.svg(), width=1800)
                    ax = fig.add_axes((0.04, 0.08, 0.92, 0.82))
                    ax.imshow(imread(BytesIO(raw), format="png"))
                    ax.set_axis_off()
                    book.savefig(fig, dpi=160)
                fig = start()
                y = 539
        book.savefig(fig)
