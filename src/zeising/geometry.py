"""Turn a recipe tree into one Bézier path with true curves."""

import math
from functools import reduce

from pathops import Path, PathOp, PathVerb, op

from zeising.fibonacci import CANVAS
from zeising.recipe import Logo, Op, Shape

KAPPA = 0.5522847498  # cubic Bézier handle length for a quarter circle
CENTRE = CANVAS / 2
_EPS = 1e-6
_OPS = {
    "union": PathOp.UNION,
    "difference": PathOp.DIFFERENCE,
    "intersection": PathOp.INTERSECTION,
}

Point = tuple[float, float]


class GeometryError(ValueError):
    """A recipe that is valid as data but produces an unusable mark."""


def _place(points: list[Point], shape: Shape) -> list[Point]:
    angle = math.radians(shape.rotation)
    cos, sin = math.cos(angle), math.sin(angle)
    ox, oy = CENTRE + shape.at[0], CENTRE + shape.at[1]
    return [(ox + x * cos - y * sin, oy + x * sin + y * cos) for x, y in points]


def _circle(shape: Shape) -> Path:
    r, k = shape.size, KAPPA * shape.size
    cx, cy = CENTRE + shape.at[0], CENTRE + shape.at[1]
    path = Path()
    path.moveTo(cx + r, cy)
    path.cubicTo(cx + r, cy + k, cx + k, cy + r, cx, cy + r)
    path.cubicTo(cx - k, cy + r, cx - r, cy + k, cx - r, cy)
    path.cubicTo(cx - r, cy - k, cx - k, cy - r, cx, cy - r)
    path.cubicTo(cx + k, cy - r, cx + r, cy - k, cx + r, cy)
    path.close()
    return path


def _polygon(points: list[Point]) -> Path:
    path = Path()
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    path.close()
    return path


def shape_path(shape: Shape) -> Path:
    """A primitive in canvas coordinates, rotated about its own centre."""
    s = shape.size
    if shape.kind == "circle":
        return _circle(shape)
    if shape.kind == "square":
        h = s / 2
        return _polygon(_place([(-h, -h), (h, -h), (h, h), (-h, h)], shape))
    height = s * math.sqrt(3) / 2  # equilateral, centred on its centroid, apex up
    corners = [(0, -2 * height / 3), (s / 2, height / 3), (-s / 2, height / 3)]
    return _polygon(_place(corners, shape))


def _node_path(node: Shape | Op) -> Path:
    if isinstance(node, Shape):
        return shape_path(node)
    paths = [_node_path(child) for child in node.children]
    if node.op == "difference":
        cutter = reduce(lambda a, b: op(a, b, PathOp.UNION), paths[1:])
        return op(paths[0], cutter, PathOp.DIFFERENCE)
    return reduce(lambda a, b: op(a, b, _OPS[node.op]), paths)


def build(logo: Logo) -> Path:
    """The logo's mark as one path; raises GeometryError if empty or off the canvas."""
    path = _node_path(logo.root)
    if abs(path.area) < 1:
        raise GeometryError(f"{logo.name}: the recipe leaves an empty mark")
    left, top, right, bottom = path.bounds
    if left < -_EPS or top < -_EPS or right > CANVAS + _EPS or bottom > CANVAS + _EPS:
        raise GeometryError(
            f"{logo.name}: the mark spans ({left:.1f}, {top:.1f})–({right:.1f}, {bottom:.1f}), "
            f"outside the 0–{CANVAS} canvas"
        )
    return path


def _fmt(points: tuple[Point, ...]) -> str:
    return " ".join(f"{round(x, 3):g} {round(y, 3):g}" for x, y in points)


def to_svg_d(path: Path) -> str:
    """SVG path data for a pathops Path."""
    commands = {PathVerb.MOVE: "M", PathVerb.LINE: "L", PathVerb.QUAD: "Q", PathVerb.CUBIC: "C"}
    parts = []
    for verb, points in path:
        if verb == PathVerb.CLOSE:
            parts.append("Z")
        elif verb in commands:
            parts.append(f"{commands[verb]}{_fmt(points)}")
        else:
            raise GeometryError(f"unsupported path segment {verb!r}")
    return " ".join(parts)
