# Zeising Logo MCP Server Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a stdio MCP server that turns Fibonacci-proportioned shape recipes (circle, triangle, square, combined with union, difference and intersection) into SVG logos and a 3×3 HTML grid in a folder the caller chooses.

**Architecture:** The calling Claude session designs nine recipes. The server validates them with pydantic, builds true Bézier geometry with `skia-pathops`, and renders one SVG, one construction SVG and one `index.html` per run. The modules form a chain: `fibonacci` → `recipe` → `geometry` → `render` → `server`. Each module is pure except `server`, which writes files.

**Tech Stack:** Python 3.12, uv, `mcp>=2.3,<3` (`MCPServer`), `pydantic>=2`, `skia-pathops>=0.9`, pytest.

**Spec:** `docs/superpowers/specs/2026-12-09-zeising-logo-mcp-design.md`

## Global Constraints

- The canvas is 144×144 (`viewBox="0 0 144 144"`), and the origin of offsets is the canvas centre (72, 72). SVG y points down, so no flip is applied.
- Allowed sizes are `FIB = (1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144)`. Allowed offsets per axis are 0 or ±FIB.
- Allowed rotations are `(0, 30, 45, 60, 90, 120, 180)` degrees, clockwise in SVG space, about the shape's own centre.
- A circle is 4 cubic arcs with κ = 0.5522847498. Polygon approximation of circles is never allowed.
- The default fill is `#111`.
- A first round is exactly 9 logos, 3 per `base_shape`, with row order circle, triangle, square. A refine round is 1 chosen logo plus exactly 8 variations, with the chosen logo in the centre cell.
- The server never calls an LLM and never publishes artifacts.
- Import the server class as `from mcp.server import MCPServer` (FastMCP doesn't exist in mcp 2.x).
- Load the `python-patterns` skill before writing code.

## Review Focus

1. **A relative or `~` `output_dir`.** The server's working directory isn't the caller's project. Expand `~`, reject relative paths with a clear message, and create missing folders. *(Task 4 test.)*
2. **Logo names with spaces, slashes or `..`.** Slugify them for filenames so nothing can be written outside `output_dir`, and reject two names that slugify to the same thing. *(Task 4 test.)*
3. **A difference or intersection that leaves nothing,** for example a big circle minus a bigger one. Reject it as empty and name the logo. *(Task 2 test.)*
4. **HTML in a description, name or rationale** (`<script>`, `&`). Escape it in `index.html`. *(Task 3 test.)*
5. **An op node with fewer than 2 children.** Reject it at validation, with the node path in the message. *(Task 1 test.)*

---

### Task 1: Project scaffold, Fibonacci units and recipe model

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `src/zeising/__init__.py`, `src/zeising/fibonacci.py`, `src/zeising/recipe.py`
- Test: `tests/test_recipe.py`

**Interfaces:**
- Produces:
  - `fibonacci.FIB: tuple[int, ...]`, `fibonacci.OFFSETS: frozenset[int]` (0 and ±FIB), `fibonacci.ROTATIONS: tuple[int, ...]` and `fibonacci.CANVAS = 144`.
  - `recipe.Kind = Literal["circle", "triangle", "square"]`.
  - `recipe.Shape(kind: Kind, size: int, at: tuple[int, int] = (0, 0), rotation: int = 0)`.
  - `recipe.Op(op: Literal["union", "difference", "intersection"], children: list[Node])`, where `children` has at least 2 items. In a difference, the first child minus the union of the others.
  - `recipe.Node = Shape | Op` (a discriminated union: `Shape` has `kind`, `Op` has `op`).
  - `recipe.Logo(name: str, base_shape: Kind, root: Node, rationale: str = "")`.
  - `recipe.leaf_shapes(node: Node) -> list[Shape]`.

**Steps:**

- [ ] **Step 1: Scaffold the project.** Run `git init` (if it hasn't been run), then `uv init --package --name zeising --python 3.12`. Then run `uv add "mcp>=2.3,<3" "pydantic>=2" "skia-pathops>=0.9"` and `uv add --dev pytest`. Add `[project.scripts] zeising = "zeising.server:main"`, and make `.gitignore` cover `.venv/`, `__pycache__/` and `out/`.
- [ ] **Step 2: Write failing tests in `tests/test_recipe.py`.**
  - `test_rejects_non_fibonacci_size`: `Shape(kind="circle", size=4)` raises `ValidationError`, and the message contains `"4"`.
  - `test_rejects_non_fibonacci_offset`: `at=(4, 0)` raises.
  - `test_accepts_negative_fibonacci_offset`: `at=(-8, 13)` passes.
  - `test_rejects_rotation_outside_set`: `rotation=15` raises.
  - `test_op_needs_two_children`: `Logo.model_validate` of a `union` with one child raises, and `"children"` is in the error's `loc`.
  - `test_base_shape_must_be_majority`: a logo with `base_shape="square"` built from 2 circles and 1 square raises. With `base_shape="circle"` it passes. A tie between `base_shape` and another kind passes.
  - `test_logo_parses_nested_json`: a JSON dict for a circle minus an offset circle parses, and `leaf_shapes` returns 2 shapes.
- [ ] **Step 3: Run `uv run pytest tests/test_recipe.py -v`.** Expected: FAIL with an import error.
- [ ] **Step 4: Implement `fibonacci.py` and `recipe.py`.** Use `field_validator`s for size, offset and rotation, and say in each error which values are allowed. Use a `model_validator(mode="after")` on `Logo` for the majority rule: the count for `base_shape` must be ≥ every other kind's count. Each `Field(description=...)` explains the unit, because these descriptions end up in the MCP tool schema Claude reads.
- [ ] **Step 5: Run `uv run pytest -v`.** Expected: all pass.
- [ ] **Step 6: Commit** with the message `feat: add Fibonacci units and recipe model`.

### Task 2: Geometry with true curves

**Files:**
- Create: `src/zeising/geometry.py`
- Test: `tests/test_geometry.py`

**Interfaces:**
- Consumes: `recipe.Shape`, `recipe.Op`, `recipe.Node`, `recipe.Logo` and `fibonacci.CANVAS` (Task 1).
- Produces:
  - `class GeometryError(ValueError)`.
  - `shape_path(shape: Shape) -> pathops.Path`, in canvas coordinates.
  - `build(logo: Logo) -> pathops.Path`. It raises `GeometryError` naming `logo.name` when the result is empty (area < 1) or its bounds fall outside `[0, 144]`.
  - `to_svg_d(path: pathops.Path) -> str`, from iterating `(PathVerb, points)`: `M`, `L`, `C`, `Q` and `Z`, with coordinates rounded to 3 decimals.

**Steps:**

- [ ] **Step 1: Write failing tests.**
  - `test_circle_is_cubic`: the verbs of a centred circle with size 8 are only MOVE, CUBIC and CLOSE, and `bounds == (64, 64, 80, 80)` (to 1e-6).
  - `test_square_bounds`: a square with size 34 at `(13, 0)` has bounds `(68, 55, 102, 89)`.
  - `test_triangle_centroid_and_apex_up`: an equilateral triangle with side 34 at rotation 0, with its centroid at (72, 72), has its lowest y-value (the apex) at the top-middle x = 72.
  - `test_rotation_45_square`: the bounds width of a square with size 8 at rotation 45 ≈ 8·√2.
  - `test_crescent_keeps_curves`: circle 55 minus circle 55 at (21, -13). The result has CUBIC verbs, a positive area, and an area less than the full circle's.
  - `test_empty_difference_rejected`: circle 8 minus circle 13 raises `GeometryError`, and the message contains the logo name.
  - `test_out_of_canvas_rejected`: circle 55 at (89, 0) raises `GeometryError`.
  - `test_svg_d_format`: `to_svg_d` of a square starts with `"M"` and ends with `"Z"`.
- [ ] **Step 2: Run `uv run pytest tests/test_geometry.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement.** Build the shape points about (0, 0), rotate them, then translate to `(72 + at.x, 72 + at.y)`. For the circle, use the κ arcs; for polygons, use `moveTo`, `lineTo` and `close`. Fold the op children with `pathops.op(a, b, PathOp.UNION | DIFFERENCE | INTERSECTION)`. For a difference, union the second and later children first. Use `path.bounds` and `path.area` for the checks.
- [ ] **Step 4: Run `uv run pytest -v`.** Expected: all pass.
- [ ] **Step 5: Commit** with the message `feat: build logo geometry with boolean ops on Bézier paths`.

### Task 3: SVG and grid rendering

**Files:**
- Create: `src/zeising/render.py`
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: `geometry.build`, `geometry.shape_path`, `geometry.to_svg_d` and `recipe.leaf_shapes` (Tasks 1 and 2).
- Produces:
  - `logo_svg(logo: Logo, color: str = "#111") -> str`: a single `<path>` with `viewBox 0 0 144 144`.
  - `construction_svg(logo: Logo, color: str = "#111") -> str`: each leaf shape as a faint outline (`fill="none"`, stroke 0.5, opacity 0.35), with the mark on top at opacity 0.85.
  - `Cell = tuple[Logo, str, str]`, holding the logo, the logo SVG and the construction SVG.
  - `grid_html(title: str, cells: list[Cell], row_labels: list[str] | None) -> str`: 9 cells in reading order, inlined SVGs, and one self-contained HTML file with no external assets.

**Steps:**

- [ ] **Step 1: Write failing tests.**
  - `test_logo_svg_single_path`: the output parses with `xml.etree.ElementTree`, has exactly 1 `path`, and `fill="#111"`.
  - `test_color_applied`: with `color="#c0392b"`, the fill matches.
  - `test_construction_has_guides`: a 2-shape logo has 3 paths (2 guides plus the mark).
  - `test_grid_has_nine_cells_and_rows`: `grid_html` with 9 cells and `["Circle", "Triangle", "Square"]` contains 9 `class="cell"` and all 3 labels.
  - `test_grid_escapes_text`: the title `"<script>x</script> & co"` appears escaped, and no raw `<script>x` appears.
  - `test_grid_construction_toggle`: the HTML contains one toggle control, a checkbox that swaps the logo and construction views with CSS only, so it still works where scripts are blocked.
- [ ] **Step 2: Run `uv run pytest tests/test_render.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement.** Use `html.escape` for every text field. Use a CSS grid with 3 columns and a light, quiet layout; the styling is left to you. Show `rationale` under each name.
- [ ] **Step 4: Run `uv run pytest -v`.** Expected: all pass.
- [ ] **Step 5: Commit** with the message `feat: render logo, construction SVG and 3x3 grid page`.

### Task 4: MCP server, tools, file output and README

**Files:**
- Create: `src/zeising/server.py`, `README.md`
- Test: `tests/test_server.py`

**Interfaces:**
- Consumes: `render.*`, `geometry.GeometryError` and `recipe.Logo` (Tasks 1–3).
- Produces:
  - Plain functions, tested directly:
    - `generate(description: str, logos: list[Logo], output_dir: str, color: str = "#111") -> dict`.
    - `refine(logo: Logo, variations: list[Logo], output_dir: str, color: str = "#111") -> dict`.
  - Each returns `{"output_dir", "index_html", "files": [...], "errors": []}`. Both are all-or-nothing: if any logo fails, they write nothing and return `errors` as a list of `"<name>: <reason>"`.
  - MCP tools `generate_logos`, `refine_logo` and `fibonacci_rules` wrap them, plus the prompt `design_brief(description: str)`.
  - `main()` calls `mcp.run()`.

**Steps:**

- [ ] **Step 1: Write failing tests in `tests/test_server.py`.** Use `tmp_path` and a fixture `nine_logos()` with 3 logos per base shape.
  - `test_generate_writes_files`: it writes 9 `.svg` files, 9 `.construction.svg` files and `index.html`. The returned paths are absolute.
  - `test_generate_requires_3_per_row`: 4 circles, 3 triangles and 2 squares give a non-empty `errors` list, and nothing is written.
  - `test_one_bad_logo_writes_nothing`: one logo that's empty after its difference gives `errors` containing its name, and `tmp_path` stays empty.
  - `test_relative_output_dir_rejected`: `output_dir="out"` gives an error that mentions "absolute".
  - `test_tilde_expanded_and_dir_created`: monkeypatch `HOME` to `tmp_path`. `output_dir="~/new/logos"` creates the folder.
  - `test_names_slugified_and_unique`: the name `"../Sun Rise"` becomes `sun-rise.svg` inside `output_dir`. Two names that slugify the same give an error.
  - `test_refine_centre_cell`: `refine` writes 9 logos, and the chosen logo's name is the 5th cell in `index.html`.
  - `test_rules_text_mentions_values`: `fibonacci_rules()` contains `"144"`, `"difference"` and an example recipe that parses as a `Logo`.
- [ ] **Step 2: Run `uv run pytest tests/test_server.py -v`.** Expected: FAIL.
- [ ] **Step 3: Implement `server.py`.** Create `mcp = MCPServer("zeising", instructions=...)`. The instructions briefly explain the workflow: call `fibonacci_rules` once, send 9 recipes, then publish `index.html` as an artifact if the client can. Use `@mcp.tool()` for the three tools and `@mcp.prompt()` for `design_brief`. The brief says to read the description for character (calm, bold, playful) and make one row per base shape. Each row gets three takes: solid, cut-out and composed. Each logo gets a one-line rationale. Prefer neighbouring Fibonacci pairs (5/8, 8/13, 13/21) between parts. `main()` calls `mcp.run()`.
- [ ] **Step 4: Run `uv run pytest -v`.** Expected: all pass.
- [ ] **Step 5: Smoke-test stdio startup.** Run `printf '' | timeout 3 uv run zeising; echo $?`. Expected: no traceback on stderr.
- [ ] **Step 6: Write `README.md`.** Cover what it is (with Zeising in one line), install (`claude mcp add zeising -- uv --directory /path/to/zeising run zeising`), the recipe format with one example, and the tools.
- [ ] **Step 7: Commit** with the message `feat: expose logo generation as MCP server`.

### Task 5: End-to-end check from a real Claude session (manual, no commit unless fixes)

- [ ] Register the server with the README command and start a fresh Claude session. Ask it for nine logos for "a calm specialty coffee roaster", written to `/private/tmp/claude-501/s/366283314437/scratchpad/zeising-demo`.
- [ ] Open `index.html`. Check that the grid is 3×3 with rows labelled Circle, Triangle and Square, that the construction toggle works, and that the curves are smooth when zoomed in.
- [ ] Publish `index.html` as an artifact and share the link.
- [ ] Run `refine_logo` on one result and check that it writes 9 files with the chosen logo in the centre.
