"""Sketch / extrude and naming helpers for the PC/104 templates (millimetres,
part frame). Private: not part of the electronics API.

``xy`` sketches extrude along +Z between ``z0`` and ``z1``.
"""

from __future__ import annotations

import re
from typing import Any, Optional, Sequence, Tuple

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Point,
    Polygon,
    Rectangle,
    RectangleRounded,
    Sketch,
)


def box(part, cx, cy, w, d, z0, z1, *, cut=False):
    """``w`` x ``d`` rectangle centred at (cx, cy), extruded z0..z1."""
    s = Sketch(part.xy())
    r = Rectangle.from_center_and_sides(Point(s, float(cx), float(cy)), w, d)
    part.add_operation(Extrusion(r, end=float(z1), start=float(z0), cut=cut))


def rbox(part, cx, cy, w, d, r, z0, z1, *, cut=False):
    """Rounded rectangle (corner radius ``r``), as :func:`box`."""
    r = max(0.05, min(r, w / 2.0 - 0.05, d / 2.0 - 0.05))
    s = Sketch(part.xy())
    shape = RectangleRounded(Point(s, float(cx), float(cy)), w, d, r)
    part.add_operation(Extrusion(shape, end=float(z1), start=float(z0), cut=cut))


def cyl(part, cx, cy, d, z0, z1, *, cut=False):
    """Circle of diameter ``d`` at (cx, cy), extruded z0..z1."""
    s = Sketch(part.xy())
    c = Circle(Point(s, float(cx), float(cy)), d / 2.0)
    part.add_operation(Extrusion(c, end=float(z1), start=float(z0), cut=cut))


def hole(part, cx, cy, d, z0, z1):
    cyl(part, cx, cy, d, z0 - 0.01, z1 + 0.01, cut=True)


def xcyl(part, cy, cz, d, x0, x1, *, cut=False):
    """A cylinder of diameter ``d`` along X, ``x0`` to ``x1``, at (y, z)."""
    s = Sketch(part.yz())
    c = Circle(Point(s, float(cy), float(cz)), d / 2.0)
    part.add_operation(Extrusion(c, end=float(x1), start=float(x0), cut=cut))


def xhole(part, cy, cz, d, x0, x1):
    """A hole of diameter ``d`` along X (from ``x0`` to ``x1``) at (y, z)."""
    s = Sketch(part.yz())
    c = Circle(Point(s, float(cy), float(cz)), d / 2.0)
    part.add_operation(
        Extrusion(
            c, end=float(max(x0, x1)) + 0.01, start=float(min(x0, x1)) - 0.01, cut=True
        )
    )


def yhole(part, cx, cz, d, y0, y1):
    """A hole of diameter ``d`` along Y (from ``y0`` to ``y1``) at (x, z).
    (An ``xz`` sketch extrudes along -Y.)"""
    s = Sketch(part.xz())
    c = Circle(Point(s, float(cx), float(cz)), d / 2.0)
    lo, hi = min(y0, y1), max(y0, y1)
    part.add_operation(Extrusion(c, end=-lo + 0.01, start=-hi - 0.01, cut=True))


def poly(part, pts: Sequence[Tuple[float, float]], z0, z1, *, cut=False):
    s = Sketch(part.xy())
    shape = Polygon.from_points(s, [(float(x), float(y)) for x, y in pts])
    part.add_operation(Extrusion(shape, end=float(z1), start=float(z0), cut=cut))


def paint(
    part, color: str, transparency: float = 0.0, material: Optional[str] = None
) -> None:
    """``part.paint`` with a real material name.

    ``material`` is the engineering material ("Al 7075-T6, hard anodised",
    "FR-4"). The viewer draws one colour per material name, so a material
    shown in several colours carries its finish in the name ("Al 6061-T6,
    black anodised"); :func:`material_for` builds such names. Without
    ``material`` the name stays an auto ``Material_<n>`` form, unique to
    the colour (a colour, not a material: the design rubrics flag it).
    """
    part.paint(color, transparency=transparency)
    if material:
        part._material.name = material
        return
    rgb = int(str(color).lstrip("#")[:6], 16)
    part._material.name = f"Material_{rgb:08d}{int(round(transparency * 100)):03d}"


#: Finish words for the catalog colours (one material name per colour).
FINISH = {
    "#3a3f47": "grey anodised",
    "#2f4f3a": "green anodised",
    "#5a3d2b": "bronze anodised",
    "#2b3d5a": "blue anodised",
    "#4a2b5a": "violet anodised",
    "#d6ab4c": "gold alodine",
    "#1d2f5c": "dark blue",
    "#2b2d31": "black anodised",
    "#8a94a3": "clear anodised",
}


def material_for(base: str, color: str) -> str:
    """``base`` plus the finish of ``color`` ("Al 6061-T6, bronze anodised")."""
    finish = FINISH.get(str(color).lower(), f"finish {str(color).lstrip('#').lower()}")
    return f"{base}, {finish}"


_PN_BAD = re.compile(r"[^A-Z0-9-]+")
_DESC_BAD = re.compile(r"[^A-Z0-9 ]+")


def part_number(text: str) -> str:
    """A part number in the naming policy's alphabet (``A-Z0-9-``)."""
    pn = _PN_BAD.sub("-", str(text).upper()).strip("-")
    return pn if len(pn) >= 4 else (pn + "-000")[:4] if pn else "SPC-0000"


def set_name(obj: Any, pn: str, noun: str, *modifiers: str) -> Any:
    """Name a part or assembly ``<PN> <NOUN>, <MODIFIER>, ...`` (ASME
    Y14.100 noun-first naming, the mechanical-design guideline's rule 2)."""
    from cadbuildr.foundation import StringParameter

    words = [noun, *modifiers]
    desc = ", ".join(
        " ".join(_DESC_BAD.sub(" ", str(w).upper()).split())
        for w in words
        if str(w).strip()
    )
    obj.name = StringParameter(value=f"{part_number(pn)} {desc}")
    return obj
