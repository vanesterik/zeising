# zeising

An MCP server that designs logos from proportion. You describe a brand, and the Claude session
you are talking to composes nine logos from circles, triangles and squares whose sizes follow
the Fibonacci sequence. The server checks every composition against those rules, does the
geometry on true Bézier curves and writes the results as SVG files, with a 3×3 grid page to
compare them.

## Why the name

Adolf Zeising (1810–1876) was a German philosopher who argued that the golden section underlies
proportion in nature, the human body and art: beauty follows from proportion. That idea suits
a logo well. A mark that is built from a few related sizes, rather than drawn freehand, tends
to feel calm and inevitable, the way the Apple and Twitter marks do. This server holds every
logo to that discipline.

## How it works

The work is split in two:

- **The calling Claude session designs.** It reads your description and turns it into nine
  *shape recipes*: which shapes, how large, where, and how they combine. No API key is needed,
  because the server itself never calls a model.
- **The server measures and draws.** It rejects any recipe that breaks the rules, combines the
  shapes with real boolean operations (`skia-pathops`), and renders each logo twice: the mark
  itself, and a construction drawing that shows the shapes it was cut from.

The nine logos are laid out as three rows, one per base shape: circle, triangle and square.

## Install

Requires [uv](https://docs.astral.sh/uv/) and [Claude Code](https://claude.com/claude-code).

```bash
git clone git@github.com:vanesterik/zeising.git
claude mcp add --scope user zeising -- uv --directory /path/to/zeising run zeising
```

Replace `/path/to/zeising` with the folder you cloned into. `--scope user` makes the server
available in every project.

## Use

In any Claude session, ask for logos and say where to put them:

> Use zeising to design nine logos for a calm specialty coffee roaster and write them to
> ~/Desktop/roaster-logos.

The session reads the rules, designs the nine recipes and calls the server. You get:

| File | What it is |
|------|------------|
| `<name>.svg` | The logo: one path, 144×144 viewBox. |
| `<name>.construction.svg` | The same logo over faint outlines of the shapes it is built from. |
| `index.html` | All nine in a 3×3 grid, with a toggle to show the construction. |

Like one? Ask for variations on it: the session sends it to `refine_logo`, which puts it in the
centre of eight variations in a new grid.

`output_dir` must be absolute (or start with `~`) and is created if it is missing. If any logo
breaks a rule, nothing is written and the errors say which logo is wrong and why, so the
session can correct it and try again.

## Tools

| Tool | What it does |
|------|--------------|
| `fibonacci_rules` | The recipe format, the allowed values and an example. |
| `generate_logos(description, logos, output_dir, color?)` | Nine logos, three per base shape. Writes the SVGs and `index.html`. |
| `refine_logo(logo, variations, output_dir, color?)` | A chosen logo in the centre of eight variations. |

The `design_brief` prompt guides a session through turning a description into nine recipes.

## Recipe format

The canvas is 144×144. Sizes are Fibonacci values (1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144):
the radius of a circle, or the side of a triangle or square. Offsets from the centre are 0 or
a signed Fibonacci value. Rotations are 0, 30, 45, 60, 90, 120 or 180 degrees. Shapes combine
with `union`, `difference` and `intersection`, nested as deep as needed.

```json
{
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
}
```

A logo's `base_shape` must be the shape it uses most.

## Develop

```bash
uv run pytest
```

The code is in `src/zeising/`:

| Module | Role |
|--------|------|
| `fibonacci.py` | The canvas and the allowed sizes, offsets and rotations. |
| `recipe.py` | The recipe model and its validation (pydantic). |
| `geometry.py` | Shapes to Bézier paths, and the boolean operations. |
| `render.py` | The logo SVG, the construction SVG and the grid page. |
| `server.py` | The MCP tools and prompt, served over stdio. |
