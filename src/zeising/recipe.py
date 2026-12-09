"""The shape recipe: how a calling session describes a logo to the server."""

from __future__ import annotations

from collections import Counter
from typing import Annotated, Literal

from pydantic import BaseModel, Discriminator, Field, Tag, field_validator, model_validator

from zeising.fibonacci import FIB, OFFSETS, ROTATIONS

Kind = Literal["circle", "triangle", "square"]


class Shape(BaseModel):
    """A primitive placed on the 144x144 canvas."""

    kind: Kind = Field(description="circle, triangle (equilateral, apex up) or square.")
    size: int = Field(
        description=f"Fibonacci value {FIB}: radius for a circle, side for a triangle or square."
    )
    at: tuple[int, int] = Field(
        default=(0, 0),
        description="Offset [x, y] of the shape's centre from canvas centre (72, 72); y points down. "
        "Each value is 0 or a signed Fibonacci value.",
    )
    rotation: int = Field(
        default=0, description=f"Clockwise degrees about the shape's centre, one of {ROTATIONS}."
    )

    @field_validator("size")
    @classmethod
    def _size_is_fibonacci(cls, value: int) -> int:
        if value not in FIB:
            raise ValueError(f"size {value} is not a Fibonacci value; use one of {FIB}")
        return value

    @field_validator("at")
    @classmethod
    def _offset_is_fibonacci(cls, value: tuple[int, int]) -> tuple[int, int]:
        bad = [v for v in value if v not in OFFSETS]
        if bad:
            raise ValueError(f"offset {bad} is not 0 or a signed Fibonacci value from {FIB}")
        return value

    @field_validator("rotation")
    @classmethod
    def _rotation_allowed(cls, value: int) -> int:
        if value not in ROTATIONS:
            raise ValueError(f"rotation {value} is not one of {ROTATIONS}")
        return value


class Op(BaseModel):
    """A boolean combination. difference = first child minus all the others."""

    op: Literal["union", "difference", "intersection"]
    children: list[Node] = Field(min_length=2, description="Two or more shapes or ops.")


def _node_tag(value: object) -> str:
    if isinstance(value, dict):
        return "op" if "op" in value else "shape"
    return "op" if isinstance(value, Op) else "shape"


Node = Annotated[
    Annotated[Shape, Tag("shape")] | Annotated[Op, Tag("op")], Discriminator(_node_tag)
]
Op.model_rebuild()


def leaf_shapes(node: Shape | Op) -> list[Shape]:
    """Every primitive shape in a recipe tree, depth first."""
    if isinstance(node, Shape):
        return [node]
    return [leaf for child in node.children for leaf in leaf_shapes(child)]


class Logo(BaseModel):
    """One logo: a named recipe tree with the base shape it belongs to."""

    name: str = Field(min_length=1, description="Short name, also used for the file name.")
    base_shape: Kind = Field(description="The grid row; must be the most used kind in the tree.")
    root: Node
    rationale: str = Field(default="", description="One line on why it fits the description.")

    @model_validator(mode="after")
    def _base_shape_is_majority(self) -> Logo:
        counts = Counter(shape.kind for shape in leaf_shapes(self.root))
        if counts[self.base_shape] < max(counts.values()):
            raise ValueError(
                f"base_shape {self.base_shape!r} must be the most used kind, got {dict(counts)}"
            )
        return self
