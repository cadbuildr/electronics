"""Small geometry helpers: axis-aligned boxes, slabs and cylinder sets
extruded on the part's XY plane (no tilted sketch planes, no transforms)."""

from __future__ import annotations

from typing import Any, Iterable, Optional, Sequence, Tuple

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Point,
    Rectangle,
    RectangleRounded,
    Sketch,
    make_anchor,
)
from cadbuildr.foundation.interfaces import PlaneFace


def _xy(part: Any) -> Sketch:
    # on the part's own XY plane, so the geometry follows the part's frame when it is placed
    # (a sketch on a detached anchor plane stays at the world origin in castiron)
    return Sketch(part.xy())


def box(part: Any, lo: Sequence[float], hi: Sequence[float], cut: bool = False) -> Any:
    """Axis-aligned box from ``lo`` to ``hi``."""
    s = _xy(part)
    cx, cy = (lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0
    op = Extrusion(
        Rectangle.from_center_and_sides(Point(s, cx, cy), hi[0] - lo[0], hi[1] - lo[1]),
        float(hi[2]),
        float(lo[2]),
        cut=cut,
    )
    part.add_operation(op)
    return op


def cylinders(
    part: Any,
    centres: Iterable[Tuple[float, float]],
    radius: float,
    z0: float,
    z1: float,
    *,
    cut: bool = False,
) -> Optional[Any]:
    """Vertical cylinders of ``radius`` from ``z0`` to ``z1`` at ``centres``."""
    s = _xy(part)
    shapes = [Circle(Point(s, float(x), float(y)), float(radius)) for x, y in centres]
    if not shapes:
        return None
    op = Extrusion(shapes, float(z1), float(z0), cut=cut)
    part.add_operation(op)
    return op


def slab(
    part: Any,
    w: float,
    h: float,
    z0: float,
    z1: float,
    *,
    r: float = 0.0,
    cx: float = 0.0,
    cy: float = 0.0,
    cut: bool = False,
) -> Any:
    """A (rounded) ``w`` x ``h`` rectangle centred at (cx, cy), z0..z1."""
    s = _xy(part)
    r = min(float(r), w / 2.0 - 0.01, h / 2.0 - 0.01)
    c = Point(s, float(cx), float(cy))
    shape = (
        RectangleRounded(c, float(w), float(h), r)
        if r > 0.05
        else Rectangle.from_center_and_sides(c, float(w), float(h))
    )
    op = Extrusion(shape, float(z1), float(z0), cut=cut)
    part.add_operation(op)
    return op


def datum(part: Any, name: str, z: float, down: bool, xy=(0.0, 0.0)) -> None:
    """A ``PlaneFace`` interface at height ``z`` (normal -Z when ``down``)."""
    part.add_interface(
        PlaneFace(name=name),
        part.add_anchor(
            make_anchor(name, (float(xy[0]), float(xy[1]), z), z_down=down)
        ),
    )


__all__ = ["box", "cylinders", "datum", "slab"]
