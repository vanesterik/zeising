import math

import pytest
from pathops import PathVerb

from zeising.geometry import GeometryError, build, shape_path, to_svg_d
from zeising.recipe import Logo, Shape


def _verbs(path) -> set:
    return {verb for verb, _ in path}


def _points(path) -> list[tuple[float, float]]:
    return [pt for _, pts in path for pt in pts]


def _logo(root: dict, name: str = "mark") -> Logo:
    return Logo.model_validate({"name": name, "base_shape": "circle", "root": root})


def test_circle_is_cubic():
    path = shape_path(Shape(kind="circle", size=8))
    assert _verbs(path) <= {PathVerb.MOVE, PathVerb.CUBIC, PathVerb.CLOSE}
    assert path.bounds == pytest.approx((64, 64, 80, 80), abs=1e-6)


def test_square_bounds():
    path = shape_path(Shape(kind="square", size=34, at=(13, 0)))
    assert path.bounds == pytest.approx((68, 55, 102, 89), abs=1e-6)


def test_triangle_centroid_and_apex_up():
    points = _points(shape_path(Shape(kind="triangle", size=34)))
    corners = set(points)
    cx = sum(x for x, _ in corners) / len(corners)
    cy = sum(y for _, y in corners) / len(corners)
    assert (cx, cy) == pytest.approx((72, 72), abs=1e-4)
    apex = min(corners, key=lambda p: p[1])
    assert apex[0] == pytest.approx(72, abs=1e-6)


def test_rotation_45_square():
    left, _, right, _ = shape_path(Shape(kind="square", size=8, rotation=45)).bounds
    assert right - left == pytest.approx(8 * math.sqrt(2), abs=1e-4)


def test_crescent_keeps_curves():
    full = shape_path(Shape(kind="circle", size=55)).area
    path = build(_logo({"op": "difference", "children": [
        {"kind": "circle", "size": 55},
        {"kind": "circle", "size": 55, "at": [21, -13]},
    ]}))
    assert PathVerb.CUBIC in _verbs(path)
    assert 0 < path.area < full


def test_empty_difference_rejected():
    with pytest.raises(GeometryError, match="ghost"):
        build(_logo({"op": "difference", "children": [
            {"kind": "circle", "size": 8},
            {"kind": "circle", "size": 13},
        ]}, name="ghost"))


def test_out_of_canvas_rejected():
    with pytest.raises(GeometryError, match="canvas"):
        build(_logo({"kind": "circle", "size": 55, "at": [89, 0]}))


def test_svg_d_format():
    d = to_svg_d(shape_path(Shape(kind="square", size=8)))
    assert d.startswith("M") and d.endswith("Z")
