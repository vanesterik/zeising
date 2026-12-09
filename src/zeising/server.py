"""The zeising MCP server: Fibonacci-proportioned logos as SVG, over stdio."""

import os
import re
import unicodedata
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp.server import MCPServer

from zeising.fibonacci import CANVAS, FIB, ROTATIONS
from zeising.geometry import GeometryError
from zeising.recipe import Logo
from zeising.render import Cell, construction_svg, grid_html, logo_svg

ROWS = ("circle", "triangle", "square")
DEFAULT_COLOR = "#111"

EXAMPLE = """{
  "name": "Bitten Moon",
  "base_shape": "circle",
  "rationale": "A full form with one decisive cut: calm, but not static.",
  "root": {
    "op": "difference",
    "children": [
      {"kind": "circle", "size": 55},
      {"kind": "circle", "size": 21, "at": [55, -21]}
    ]
  }
}"""

RULES = f"""# Zeising logo rules

Adolf Zeising (1810-1876) held that beauty follows from proportion. Every logo here is built
only from circles, triangles and squares, measured in Fibonacci values.

- Canvas: {CANVAS}x{CANVAS}. Offsets `at: [x, y]` are measured from the centre ({CANVAS // 2}, {CANVAS // 2});
  y points down. Each offset value is 0 or a signed Fibonacci value.
- Sizes: one of {FIB}. A circle's size is its radius; a triangle's (equilateral, apex up) and a
  square's size is its side.
- Rotation: one of {ROTATIONS} degrees, clockwise, about the shape's own centre.
- Combine with `{{"op": "union" | "difference" | "intersection", "children": [...]}}` (2+ children,
  nestable). A difference is the first child minus all the others.
- `base_shape` is the grid row (circle, triangle or square) and must be the most used kind.
- The mark must stay inside the canvas and must not be empty.
- Proportion tip: neighbouring Fibonacci pairs (5/8, 8/13, 13/21, 21/34, 34/55) between parts
  approach the golden ratio.

Example logo:

```json
{EXAMPLE}
```
"""

mcp = MCPServer(
    "zeising",
    instructions=(
        "Designs logos from circles, triangles and squares in Fibonacci proportion. "
        "Read fibonacci_rules once, interpret the user's description yourself, then call "
        "generate_logos with nine recipes (three per base shape). Fix any returned errors and "
        "retry. Publish the returned index.html as an artifact when your client can. Use "
        "refine_logo to explore eight variations of a chosen logo."
    ),
)


def _resolve_dir(output_dir: str) -> Path:
    path = Path(output_dir).expanduser()
    if not path.is_absolute():
        raise ValueError(f"output_dir must be an absolute path (or start with ~), got {output_dir!r}")
    return path


def _slug(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")


def _slugs(logos: list[Logo]) -> list[str]:
    """File stems for each logo; names with no Latin letters fall back to logo-<n>."""
    return [_slug(logo.name) or f"logo-{i}" for i, logo in enumerate(logos, start=1)]


def _check_names(logos: list[Logo], slugs: list[str]) -> list[str]:
    clashes: dict[str, list[str]] = {}
    for logo, slug in zip(logos, slugs):
        clashes.setdefault(slug, []).append(logo.name)
    return [f"{slug}: names {names} share this file name; give them distinct names"
            for slug, names in clashes.items() if len(names) > 1]


def _render(logos: list[Logo], color: str) -> tuple[list[Cell], list[str]]:
    cells, errors = [], []
    for logo in logos:
        try:
            cells.append((logo, logo_svg(logo, color), construction_svg(logo, color)))
        except GeometryError as error:
            errors.append(str(error))
    return cells, errors


def _result(out_dir: Path | None = None, files: list[str] | None = None,
            errors: list[str] | None = None) -> dict:
    return {
        "output_dir": str(out_dir) if out_dir else "",
        "index_html": str(out_dir / "index.html") if out_dir and not errors else "",
        "files": files or [],
        "errors": errors or [],
    }


def _write(out_dir: Path, title: str, cells: list[Cell], slugs: list[str],
           row_labels: list[str] | None) -> dict:
    """Write everything to a temporary folder first, so a failure leaves no partial output."""
    contents: dict[str, str] = {}
    for (_, mark, construction), slug in zip(cells, slugs):
        contents[f"{slug}.svg"] = mark
        contents[f"{slug}.construction.svg"] = construction
    contents["index.html"] = grid_html(title, cells, row_labels)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=out_dir, prefix=".zeising-") as tmp:
            for name, text in contents.items():
                (Path(tmp) / name).write_text(text, encoding="utf-8")
            for name in contents:
                os.replace(Path(tmp) / name, out_dir / name)
    except OSError as error:
        return _result(out_dir, errors=[f"could not write to {out_dir}: {error}"])
    files = [str(out_dir / name) for name in contents if name != "index.html"]
    return _result(out_dir, files)


def _prepare(logos: list[Logo], output_dir: str, color: str
             ) -> tuple[Path | None, list[Cell], list[str], list[str]]:
    try:
        out_dir = _resolve_dir(output_dir)
    except ValueError as error:
        return None, [], [], [str(error)]
    slugs = _slugs(logos)
    errors = _check_names(logos, slugs)
    cells, render_errors = _render(logos, color)
    return out_dir, cells, slugs, errors + render_errors


def generate(description: str, logos: list[Logo], output_dir: str,
             color: str = DEFAULT_COLOR) -> dict:
    """Validate and write nine logos, one row per base shape. Writes nothing on any error."""
    counts = Counter(logo.base_shape for logo in logos)
    if len(logos) != 9 or any(counts[row] != 3 for row in ROWS):
        return _result(errors=[f"need exactly 3 logos per base shape (9 in all), got {dict(counts)}"])
    ordered = sorted(logos, key=lambda logo: ROWS.index(logo.base_shape))
    out_dir, cells, slugs, errors = _prepare(ordered, output_dir, color)
    if errors:
        return _result(out_dir, errors=errors)
    return _write(out_dir, description, cells, slugs, [row.capitalize() for row in ROWS])


def refine(logo: Logo, variations: list[Logo], output_dir: str,
           color: str = DEFAULT_COLOR) -> dict:
    """Write a chosen logo in the centre of eight variations. Writes nothing on any error."""
    if len(variations) != 8:
        return _result(errors=[f"need exactly 8 variations, got {len(variations)}"])
    ordered = [*variations[:4], logo, *variations[4:]]
    out_dir, cells, slugs, errors = _prepare(ordered, output_dir, color)
    if errors:
        return _result(out_dir, errors=errors)
    return _write(out_dir, f"Variations on {logo.name}", cells, slugs, None)


@mcp.tool()
def fibonacci_rules() -> str:
    """The recipe format and Fibonacci rules for logos, with an example. Read once before designing."""
    return RULES


@mcp.tool()
def generate_logos(description: str, logos: list[Logo], output_dir: str,
                   color: str = DEFAULT_COLOR) -> dict:
    """Render nine logos for a description: exactly three per base_shape (circle, triangle, square).

    Writes <name>.svg, <name>.construction.svg and a 3x3 index.html grid into output_dir
    (absolute path or ~; created if missing). Returns the written paths, or errors and writes
    nothing. See fibonacci_rules for the recipe format.
    """
    return generate(description, logos, output_dir, color)


@mcp.tool()
def refine_logo(logo: Logo, variations: list[Logo], output_dir: str,
                color: str = DEFAULT_COLOR) -> dict:
    """Render a chosen logo in the centre of a 3x3 grid with eight variations around it.

    Vary neighbouring Fibonacci sizes and offsets, rotations, and cut-outs. Same files and
    error behaviour as generate_logos.
    """
    return refine(logo, variations, output_dir, color)


@mcp.prompt()
def design_brief(description: str) -> str:
    """Guidance for turning a description into nine logo recipes."""
    return f"""Design nine logos for: {description}

1. Read the description for character: calm or energetic, precise or organic, heavy or light.
   Name the two or three qualities the mark must carry.
2. Call fibonacci_rules if you have not yet.
3. Make one row per base shape: three circle-led, three triangle-led, three square-led logos.
   Within each row, give three takes: a solid form, a form defined by a cut-out, and a
   composition of several parts.
4. Relate parts by neighbouring Fibonacci values (8/13, 13/21, 21/34, 34/55) so their ratio
   approaches the golden section. Keep marks large on the canvas (outer size 34-55 radius or
   89-144 side).
5. Give each logo a short distinct name and a one-line rationale tied to the description.
6. Call generate_logos with an absolute output_dir. If it returns errors, fix those logos and
   call again. Then publish index.html as an artifact if you can, and show the user the grid.
"""


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
