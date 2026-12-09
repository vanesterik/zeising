# zeising

An MCP server that builds logos from circles, triangles and squares measured in Fibonacci
proportion, and writes them as SVG.

Named after Adolf Zeising (1810–1876), who argued that the golden section underlies proportion
in nature, the human body and art: beauty follows from proportion.

The calling Claude session interprets your description and designs the logos as *shape
recipes*; the server enforces the rules, does the geometry on true Bézier curves
(`skia-pathops`) and renders the files. No API key is needed.

## Install

Requires [uv](https://docs.astral.sh/uv/).

```bash
claude mcp add --scope user zeising -- uv --directory /path/to/zeising run zeising
```

Then, in any Claude session: *"Use zeising to design nine logos for a calm specialty coffee
roaster and write them to ~/Desktop/roaster-logos."*

## Tools

| Tool | What it does |
|------|--------------|
| `fibonacci_rules` | The recipe format, allowed values and an example. |
| `generate_logos(description, logos, output_dir, color?)` | Nine logos, three per base shape. Writes `<name>.svg`, `<name>.construction.svg` and a 3×3 `index.html` (rows: Circle, Triangle, Square). |
| `refine_logo(logo, variations, output_dir, color?)` | A chosen logo in the centre of eight variations. |

The `design_brief` prompt guides a session through turning a description into nine recipes.
`output_dir` must be absolute (or start with `~`) and is created if missing. If any logo
breaks a rule, nothing is written and the errors say which logo and why.

## Recipe format

Canvas 144×144. Sizes are Fibonacci values (1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144): radius
for a circle, side for a triangle or square. Offsets from the centre are 0 or signed
Fibonacci values. Rotations: 0, 30, 45, 60, 90, 120, 180.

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

## Develop

```bash
uv run pytest
```
