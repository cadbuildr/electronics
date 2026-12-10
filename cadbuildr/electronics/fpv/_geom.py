"""Sketch / extrude helpers for the FPV parts (millimetres, part frame).

``xy`` sketches extrude along +Z between ``z0`` and ``z1``. ``xz`` / ``yz``
sketches are only used with bounds symmetric about 0 (``-h .. h``), so the
plane normal's sign never matters; parts that need a tilted feature get it
from how they are mounted (anchors), never from a free tilted sketch plane.
"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Point,
    Polygon,
    Rectangle,
    RectangleRounded,
    Sketch,
)


def _plane(part, plane: str):
    return {"xy": part.xy, "xz": part.xz, "yz": part.yz}[plane]()


def box(part, cx, cy, w, d, z0, z1, *, cut=False, plane="xy"):
    """``w`` x ``d`` rectangle centred at (cx, cy), extruded z0..z1."""
    s = Sketch(_plane(part, plane))
    r = Rectangle.from_center_and_sides(Point(s, float(cx), float(cy)), w, d)
    part.add_operation(Extrusion(r, end=float(z1), start=float(z0), cut=cut))


def rbox(part, cx, cy, w, d, r, z0, z1, *, cut=False, plane="xy"):
    """Rounded rectangle, as :func:`box`."""
    r = max(0.05, min(r, w / 2.0 - 0.05, d / 2.0 - 0.05))
    s = Sketch(_plane(part, plane))
    shape = RectangleRounded(Point(s, float(cx), float(cy)), w, d, r)
    part.add_operation(Extrusion(shape, end=float(z1), start=float(z0), cut=cut))


def cyl(part, cx, cy, d, z0, z1, *, cut=False, plane="xy"):
    """Circle of diameter ``d`` at (cx, cy), extruded z0..z1."""
    s = Sketch(_plane(part, plane))
    c = Circle(Point(s, float(cx), float(cy)), d / 2.0)
    part.add_operation(Extrusion(c, end=float(z1), start=float(z0), cut=cut))


def hole(part, cx, cy, d, z0, z1, *, plane="xy"):
    cyl(part, cx, cy, d, z0 - 0.01, z1 + 0.01, cut=True, plane=plane)


def poly(part, pts: Sequence[Tuple[float, float]], z0, z1, *, cut=False, plane="xy"):
    s = Sketch(_plane(part, plane))
    shape = Polygon.from_points(s, [(float(x), float(y)) for x, y in pts])
    part.add_operation(Extrusion(shape, end=float(z1), start=float(z0), cut=cut))


def grid(nx: int, ny: int, px: float, py: float, cx=0.0, cy=0.0) -> List:
    """Centres of an ``nx`` x ``ny`` grid with pitch (px, py) around (cx, cy)."""
    return [
        (cx + (i - (nx - 1) / 2.0) * px, cy + (j - (ny - 1) / 2.0) * py)
        for i in range(nx)
        for j in range(ny)
    ]


def corners(side: float) -> List[Tuple[float, float]]:
    """The four holes of a ``side`` x ``side`` mounting pattern."""
    h = side / 2.0
    return [(h, h), (-h, h), (-h, -h), (h, -h)]


def chamfered_rect(w: float, d: float, c: float) -> List[Tuple[float, float]]:
    """Rectangle outline ``w`` x ``d`` with 45 degree corner chamfers ``c``."""
    x, y = w / 2.0, d / 2.0
    return [
        (x - c, -y),
        (x, -y + c),
        (x, y - c),
        (x - c, y),
        (-x + c, y),
        (-x, y - c),
        (-x, -y + c),
        (-x + c, -y),
    ]


def circle_pts(r: float, n: int = 24, cx=0.0, cy=0.0) -> List[Tuple[float, float]]:
    return [
        (cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
        for i in range(n)
    ]
