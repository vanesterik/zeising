"""Fibonacci units: the only sizes, offsets and angles a logo may use."""

CANVAS = 144
FIB: tuple[int, ...] = (1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144)
OFFSETS: frozenset[int] = frozenset({0, *FIB, *(-f for f in FIB)})
ROTATIONS: tuple[int, ...] = (0, 30, 45, 60, 90, 120, 180)
