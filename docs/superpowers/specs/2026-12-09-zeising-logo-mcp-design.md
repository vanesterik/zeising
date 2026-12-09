# Zeising: a design for a logo MCP server built on Fibonacci proportion

## Context

You want an MCP server you can register once and use from any project or Claude session. Given a description, it produces logos as SVG files and writes them to a folder chosen in the prompt. A first round gives nine versions, shown in a 3×3 grid as an artifact.

The idea comes from Adolf Zeising (1810–1876): beauty follows from proportion, and the golden section underlies it. So every logo is built only from circles, triangles and squares, and every size comes from the Fibonacci sequence, the way the Apple logo is often drawn from Fibonacci-radius circles. The project folder is empty, so this starts from scratch.

## Decisions made together

- **The calling Claude session does the designing.** It reads the description and turns it into compositions. The server does the geometry, enforces the rules and renders. The server needs no API key and adds no cost.
- **The grid has one row per base shape.** Row 1 is mostly circles, row 2 mostly triangles, row 3 mostly squares, with three takes on the description per row.
- **Each logo is described as a shape recipe.** Claude sends a structured composition: shapes with Fibonacci sizes and offsets, combined with add and cut steps. The server checks it and draws it.

## Approaches considered

1. **Shape recipe** (chosen): rules always hold, and any combination is possible.
2. **Named constructions** (bite, crescent, nested…): more consistent results, but limited to whatever library the server ships.
3. **Raw SVG that the server checks**: the most freedom, but proportions can't be checked reliably in arbitrary SVG, so the Zeising rule erodes.

## Goals, non-goals and anti-goals

- **Goals:** usable from any MCP client over stdio. Each logo is checked against the rules and has true curves. Every run writes SVG files and an HTML grid page. A refine step explores variations of one chosen logo.
- **Non-goals:** the server does no AI interpretation of text and doesn't publish artifacts. Lettering and wordmarks are out, and so are raster exports (PNG can come later).
- **Anti-goals:** any size or offset that isn't Fibonacci, and polygon-approximated "circles" in the output.

## Design

### Recipe model (pydantic)

- **Units:** everything is measured in Fibonacci steps. `F(n)` for n = 1…12 gives 1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144. The canvas is 144×144 (F12).
- **`Shape`:** `kind` (`circle` | `triangle` | `square`) and `size`, a Fibonacci *value* from {1, 2, 3, 5, …, 144} (a refinement of the earlier "index" wording, because "size 5" reads more plainly than "index 5" and still enforces the rule; this is the radius for a circle and the side for the others). Then `at`, an offset `[x, y]` from canvas centre where each value is 0 or a signed Fibonacci value. Last, `rotation`, one of 0, 30, 45, 60, 90, 120, 180 (my call: angles that come from the shapes themselves).
- **`Node`:** either a shape, or `{op: union | difference | intersection, children: [Node…]}`.
- **`Logo`:** `name`, `base_shape` (which row it belongs to) and `root: Node`. An optional `rationale` holds one line from Claude on why it fits the description.
- **Validation:** sizes and offsets must be Fibonacci indices. The result must be non-empty and stay inside the canvas. A logo's `base_shape` must be the majority kind in its tree. Each error message names the node path, so Claude can correct it and retry.

### Geometry and rendering

- **`skia-pathops`** does the add and cut operations on true Bézier paths. A circle becomes 4 cubic arcs; triangles and squares are polygons, rotated about their centre.
- Each logo is written as `<name>.svg`: a single `<path>` filled with `color` (default `#111`), viewBox `0 0 144 144`.
- Each logo also gets `<name>.construction.svg`, which draws the source shapes as faint outlines behind the mark and shows the proportion at work. It's in the HTML grid behind a toggle.
- **`index.html`:** one self-contained 3×3 grid with the rows labelled Circle, Triangle and Square. Each cell shows the logo name, rationale and a construction toggle, with the SVGs inlined. The calling session can publish this file as an artifact.

### MCP tools (stdio)

- `generate_logos(description, logos: list[Logo] (exactly 9, 3 per base shape), output_dir, color?)` validates all nine, writes the files and returns the paths, the `index.html` path and any per-logo errors.
- `refine_logo(logo: Logo, variations: list[Logo] (8), output_dir, color?)` writes the same grid without rows by base shape: the chosen logo sits in the centre with eight variations around it.
- `fibonacci_rules()` is a read-only explanation of units, allowed values and an example recipe. This means any session can learn the format without docs. The same text is in the tool descriptions.
- A prompt resource called `design_brief` gives Claude guidance on turning a description into nine recipes: one row per base shape, and three takes that vary in character (solid, cut-out, composed).

### Project layout (uv, Python 3.12)

```
pyproject.toml          # deps: mcp, pydantic, skia-pathops; script entry `zeising`
src/zeising/fibonacci.py   # F(n), allowed values
src/zeising/recipe.py      # pydantic models + validation
src/zeising/geometry.py    # shape → path, boolean ops (skia-pathops)
src/zeising/render.py      # SVG, construction SVG, index.html
src/zeising/server.py      # MCP tools, run over stdio
tests/                     # pytest, test-first per module
README.md                  # install + `claude mcp add zeising -- uvx --from <path> zeising`
```

Verified on 2026-12-09: `mcp` is 2.3.0, and the server class is `MCPServer` (`from mcp.server import MCPServer`); `FastMCP` no longer exists. `skia-pathops` is 0.9.2, and its boolean ops keep cubic segments. Pin `mcp>=2.3,<3`. Load `python-patterns` while building.

### Left to the builder

The exact Bézier constant for circles (κ ≈ 0.5523), the CSS of the grid, and error wording.

## Verification

1. `uv run pytest` covers these cases:
   - Fibonacci validation rejects a size of 4.
   - A circle minus an offset circle gives a crescent whose path has arc segments.
   - A recipe that goes outside the canvas is rejected.
   - The nine logos split 3/3/3 by base shape.
2. `uv run zeising` starts. Register it with `claude mcp add zeising -- uv --directory /path/to/zeising run zeising`.
3. In a fresh Claude session, ask for nine logos for a sample description written to a scratch folder. Check that the SVGs open in a browser and that `index.html` shows the 3×3 grid with construction toggles. Then publish `index.html` as an artifact.
4. Run `refine_logo` on one result and check that the 9 variations are written.
