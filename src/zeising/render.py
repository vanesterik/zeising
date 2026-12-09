"""SVG files for each logo and a self-contained grid page for all nine."""

from html import escape

from zeising.fibonacci import CANVAS
from zeising.geometry import build, shape_path, to_svg_d
from zeising.recipe import Logo, leaf_shapes

Cell = tuple[Logo, str, str]  # logo, logo SVG, construction SVG

_SVG_OPEN = (
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CANVAS} {CANVAS}" '
    'width="{size}" height="{size}" role="img" aria-label="{label}">'
)


def _svg(logo: Logo, body: str, size: int = CANVAS) -> str:
    return _SVG_OPEN.format(size=size, label=escape(logo.name)) + body + "</svg>"


def logo_svg(logo: Logo, color: str = "#111") -> str:
    """The mark as a single filled path."""
    d = to_svg_d(build(logo))
    return _svg(logo, f'<path d="{d}" fill="{escape(color)}" fill-rule="evenodd"/>')


def construction_svg(logo: Logo, color: str = "#111") -> str:
    """The mark over faint outlines of the Fibonacci shapes it was built from."""
    guides = "".join(
        f'<path d="{to_svg_d(shape_path(shape))}" fill="none" stroke="{escape(color)}" '
        'stroke-width="0.5" opacity="0.35"/>'
        for shape in leaf_shapes(logo.root)
    )
    mark = (
        f'<path d="{to_svg_d(build(logo))}" fill="{escape(color)}" '
        'fill-rule="evenodd" opacity="0.85"/>'
    )
    return _svg(logo, guides + mark)


_STYLE = """
:root { color-scheme: light; --ink: #1a1a1a; --muted: #6b6b6b; --line: #e6e4df; }
* { box-sizing: border-box; }
body { margin: 0; padding: 40px 24px 64px; background: #faf9f6; color: var(--ink);
  font: 15px/1.5 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 960px; margin: 0 auto; }
header { display: flex; justify-content: space-between; align-items: baseline; gap: 16px;
  margin-bottom: 28px; flex-wrap: wrap; }
h1 { font-size: 22px; font-weight: 600; margin: 0; letter-spacing: -0.01em; }
h2 { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.08em;
  color: var(--muted); margin: 28px 0 10px; }
label.toggle { font-size: 13px; color: var(--muted); cursor: pointer; user-select: none; }
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
.cell { background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 20px 16px 16px;
  display: flex; flex-direction: column; align-items: center; gap: 10px; }
.cell svg { width: 100%; max-width: 180px; height: auto; aspect-ratio: 1; }
.cell .name { font-weight: 600; font-size: 14px; }
.cell .why { font-size: 13px; color: var(--muted); text-align: center; margin: 0; }
.construction { display: none; }
#construct:checked ~ main .mark { display: none; }
#construct:checked ~ main .construction { display: block; }
#construct { position: absolute; opacity: 0; }
#construct:focus-visible + main label.toggle { outline: 2px solid var(--ink); }
@media (max-width: 640px) { .grid { gap: 10px; } .cell { padding: 12px 8px; } }
"""


def _cell(cell: Cell) -> str:
    logo, mark, construction = cell
    why = f'<p class="why">{escape(logo.rationale)}</p>' if logo.rationale else ""
    return (
        '<div class="cell">'
        f'<div class="mark">{mark}</div><div class="construction">{construction}</div>'
        f'<div class="name">{escape(logo.name)}</div>{why}</div>'
    )


def grid_html(title: str, cells: list[Cell], row_labels: list[str] | None) -> str:
    """One page with nine cells in reading order, grouped into labelled rows when given."""
    if row_labels:
        per_row = len(cells) // len(row_labels)
        body = "".join(
            f"<section><h2>{escape(label)}</h2><div class=\"grid\">"
            + "".join(_cell(c) for c in cells[i * per_row:(i + 1) * per_row])
            + "</div></section>"
            for i, label in enumerate(row_labels)
        )
    else:
        body = '<div class="grid">' + "".join(_cell(c) for c in cells) + "</div>"
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}</title><style>{_STYLE}</style></head><body>"
        '<input type="checkbox" id="construct">'
        f"<main><header><h1>{escape(title)}</h1>"
        '<label class="toggle" for="construct">Show Fibonacci construction</label></header>'
        f"{body}</main></body></html>"
    )
