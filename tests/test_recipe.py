import pytest
from pydantic import ValidationError

from zeising.recipe import Logo, Shape, leaf_shapes


def _logo(base_shape: str, *kinds: str) -> dict:
    return {
        "name": "t",
        "base_shape": base_shape,
        "root": {
            "op": "union",
            "children": [{"kind": k, "size": 8, "at": [x, 0]} for x, k in zip((0, 13, 21), kinds)],
        },
    }


def test_rejects_non_fibonacci_size():
    with pytest.raises(ValidationError, match="4"):
        Shape(kind="circle", size=4)


def test_rejects_non_fibonacci_offset():
    with pytest.raises(ValidationError):
        Shape(kind="circle", size=8, at=(4, 0))


def test_accepts_negative_fibonacci_offset():
    assert Shape(kind="square", size=8, at=(-8, 13)).at == (-8, 13)


def test_rejects_rotation_outside_set():
    with pytest.raises(ValidationError):
        Shape(kind="triangle", size=8, rotation=15)


def test_op_needs_two_children():
    data = {"name": "t", "base_shape": "circle",
            "root": {"op": "union", "children": [{"kind": "circle", "size": 8}]}}
    with pytest.raises(ValidationError) as exc:
        Logo.model_validate(data)
    assert any("children" in err["loc"] for err in exc.value.errors())


def test_base_shape_must_be_majority():
    with pytest.raises(ValidationError, match="square"):
        Logo.model_validate(_logo("square", "circle", "circle", "square"))
    Logo.model_validate(_logo("circle", "circle", "circle", "square"))
    Logo.model_validate(_logo("square", "circle", "square"))  # tie is allowed


def test_logo_parses_nested_json():
    logo = Logo.model_validate({
        "name": "crescent",
        "base_shape": "circle",
        "root": {"op": "difference", "children": [
            {"kind": "circle", "size": 55},
            {"kind": "circle", "size": 55, "at": [21, -13]},
        ]},
    })
    assert len(leaf_shapes(logo.root)) == 2
