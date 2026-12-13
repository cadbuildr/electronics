"""Sketch-and-extrude helpers for the free-standing modules (switches,
plugs, audio, lighting, power modules), in millimetres.

``xy`` sketches extrude along +Z from ``z0`` to ``z1``. ``xz`` / ``yz``
sketches are used with symmetric bounds (``-t/2 .. t/2``), so the sign of
their normal never matters: on ``yz`` the sketch coordinates are (y, z), on
``xz`` they are (x, z).
"""

from __future__ import annotations

from typing import Any, Sequence, Tuple

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Point,
    Polygon,
    Rectangle,
    RectangleRounded,
    Sketch,
    make_anchor,
)
from cadbuildr.foundation.interfaces import PlaneFace, ScrewHole


def _plane(part: Any, plane: str) -> Any:
    return {"xy": part.xy, "xz": part.xz, "yz": part.yz}[plane]()


def box(part, cx, cy, w, h, z0, z1, *, cut=False, plane="xy", r=0.0) -> None:
    """Rectangle ``w`` x ``h`` centred at (cx, cy), extruded ``z0 .. z1``
    (rounded corners when ``r`` > 0)."""
    s = Sketch(_plane(part, plane))
    if r > 0.0:
        r = max(0.05, min(r, w / 2.0 - 0.05, h / 2.0 - 0.05))
        shape = RectangleRounded(Point(s, cx, cy), w, h, r)
    else:
        shape = Rectangle.from_center_and_sides(Point(s, cx, cy), w, h)
    part.add_operation(Extrusion(shape, end=float(z1), start=float(z0), cut=cut))


def cyl(part, cx, cy, d, z0, z1, *, cut=False, plane="xy") -> None:
    """Circle of diameter ``d`` at (cx, cy), extruded ``z0 .. z1``."""
    s = Sketch(_plane(part, plane))
    part.add_operation(
        Extrusion(
            Circle(Point(s, cx, cy), d / 2.0), end=float(z1), start=float(z0), cut=cut
        )
    )


def hole(part, cx, cy, d, z0, z1, *, plane="xy") -> None:
    """A round through cut from ``z0`` to ``z1`` (with a small overshoot)."""
    cyl(part, cx, cy, d, z0 - 0.01, z1 + 0.01, cut=True, plane=plane)


def poly(
    part, points: Sequence[Tuple[float, float]], z0, z1, *, cut=False, plane="xy"
) -> None:
    """Closed polygon extruded ``z0 .. z1``."""
    s = Sketch(_plane(part, plane))
    pts = [tuple(map(float, p)) for p in points]
    part.add_operation(
        Extrusion(Polygon.from_points(s, pts), end=float(z1), start=float(z0), cut=cut)
    )


def face(
    part, name: str, at=(0.0, 0.0, 0.0), z_axis=(0.0, 0.0, 1.0), x_axis=None
) -> Any:
    """Anchor ``name`` at ``at`` (+Z along ``z_axis``) with a ``PlaneFace``."""
    kw = {"z_axis": z_axis}
    if x_axis is not None:
        kw["x_axis"] = x_axis
    a = part.add_anchor(make_anchor(name, tuple(map(float, at)), **kw))
    part.add_interface(PlaneFace(name=name), a)
    return a


def screw_hole(
    part, name, at, size, depth, *, z_axis=(0.0, 0.0, 1.0), x_axis=None, group="mount"
):
    """Anchor ``name`` + ``ScrewHole`` (drilled) a screw head lands on."""
    kw = {"z_axis": z_axis}
    if x_axis is not None:
        kw["x_axis"] = x_axis
    a = part.add_anchor(make_anchor(name, tuple(map(float, at)), **kw))
    part.add_interface(
        ScrewHole(size=size, depth=float(depth), drilled=True), a, group=group
    )
    return a


def port(part, name, kind, width, height, at, outward, x_axis=None) -> Any:
    """Anchor ``name`` + ``ConnectorPort(kind, width, height)`` at a mouth,
    +Z = ``outward`` (where the cable / mating half comes from)."""
    from .interfaces import ConnectorPort

    if x_axis is None:
        ox, oy, oz = outward
        if abs(oz) > 0.9:
            x_axis = (1.0, 0.0, 0.0)
        else:  # horizontal: X = up x outward
            x_axis = (-oy, ox, 0.0)
    a = part.add_anchor(
        make_anchor(
            name,
            tuple(map(float, at)),
            z_axis=tuple(map(float, outward)),
            x_axis=x_axis,
        )
    )
    part.add_interface(
        ConnectorPort(kind=kind, width=float(width), height=float(height)),
        a,
        group="ports",
    )
    return a
