"""Board outlines with true arcs.

A board outline is a list of ``(x, y)`` or ``(x, y, bulge)`` vertices
(board-centred millimetres, counter-clockwise). A third value is the *bulge*
of the edge leaving that vertex (``tan(sweep / 4)``, DXF LWPOLYLINE
convention): ``0`` is a straight edge, :data:`QUARTER` a 90 degree
counter-clockwise arc. :class:`~cadbuildr.electronics.board.PCBBoard` turns
such an outline into one foundation ``CompactPolygon`` (lines + real arcs),
so rounded corners are arcs, not chamfers.
"""

from __future__ import annotations

import math

from .errors import ElectronicsError

#: Bulge of a 90 degree counter-clockwise arc (a rounded corner).
QUARTER = math.tan(math.radians(90.0) / 4.0)

Vertex = tuple  # (x, y) or (x, y, bulge)


def rounded_rect(
    width: float, height: float, radius: float, cx: float = 0.0, cy: float = 0.0
) -> list[Vertex]:
    """Counter-clockwise outline of a ``width`` x ``height`` rectangle centred
    on ``(cx, cy)`` whose four corners are arcs of ``radius``.

    ``radius == 0`` gives the plain rectangle. Raises :class:`ElectronicsError`
    when the radius does not fit (``2 * radius`` larger than a side)."""
    w, h, r = float(width), float(height), float(radius)
    if w <= 0 or h <= 0:
        raise ElectronicsError(f"outline {w} x {h} mm must have positive sides")
    if r < 0 or 2.0 * r > min(w, h) + 1e-9:
        raise ElectronicsError(
            f"corner radius {r} mm does not fit a {w} x {h} mm board "
            f"(max {min(w, h) / 2.0:g} mm)"
        )
    hw, hh = w / 2.0, h / 2.0
    if r <= 1e-9:
        return [
            (cx - hw, cy - hh),
            (cx + hw, cy - hh),
            (cx + hw, cy + hh),
            (cx - hw, cy + hh),
        ]
    q = QUARTER
    return [
        (cx - hw + r, cy - hh),
        (cx + hw - r, cy - hh, q),
        (cx + hw, cy - hh + r),
        (cx + hw, cy + hh - r, q),
        (cx + hw - r, cy + hh),
        (cx - hw + r, cy + hh, q),
        (cx - hw, cy + hh - r),
        (cx - hw, cy - hh + r, q),
    ]


def has_arcs(outline: list[Vertex] | None) -> bool:
    """Whether any vertex of ``outline`` carries a non-zero bulge."""
    return bool(outline) and any(len(v) > 2 and abs(float(v[2])) > 1e-12 for v in outline)


def outline_bounds(outline: list[Vertex]) -> tuple[float, float, float, float]:
    """``(x0, x1, y0, y1)`` of the outline vertices (arcs bulging past their
    end points are not included; corner arcs never do)."""
    xs = [float(v[0]) for v in outline]
    ys = [float(v[1]) for v in outline]
    return min(xs), max(xs), min(ys), max(ys)


__all__ = ["QUARTER", "rounded_rect", "has_arcs", "outline_bounds"]
