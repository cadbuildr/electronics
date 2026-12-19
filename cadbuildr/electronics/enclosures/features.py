"""Enclosure features as plain operations: shells, bosses, opening cutouts,
vent patterns, gasket grooves, wall-mount ears, label recesses.

Every helper builds sketches on explicit planes (``plane(position, z, x)``)
and adds ``Extrusion``\\s to a part, so the DAG stays kernel-agnostic. The
functions that cut an opening or a hole also bind the interface the
enclosure loop-checks against the content.
"""

from __future__ import annotations

import math
from typing import Any, Iterable, List, Optional, Sequence, Tuple

import numpy as np

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Hexagon,
    Point,
    Rectangle,
    RectangleRounded,
    Sketch,
    anchor_plane,
    make_anchor,
)
from cadbuildr.foundation.holes import clearance_diameter, tap_drill_diameter
from cadbuildr.foundation.interfaces import NutSeat, ScrewHole

from .errors import FitError
from .interfaces import PanelCutout, PanelWindow

Box2 = Tuple[float, float, float, float]  # xmin, ymin, xmax, ymax

# Heat-set inserts (common brass knurled inserts for printed parts): hole Ø
# in the print, insert length, minimum boss Ø.
# Estimated: typical values of short M2-M5 inserts (check the insert vendor's
# recommended hole; they differ by brand).
def _heat_set_table() -> dict:
    """Heat-set insert holes and bosses from the stdlib insert table (the
    table cadbuildr-fabrication prints from too): modelled hole, insert
    length, and a boss of insert OD + the vendor's minimum wall each side."""
    from cadbuildr.stdlib.standards import inserts as _ins

    out = {}
    for size in ("M2", "M2.5", "M3", "M4", "M5"):
        i = _ins.heat_set_insert(size, "standard")
        out[size] = dict(
            hole=float(i.hole),
            length=float(i.length),
            boss=round(float(i.outer) + 2.0 * float(i.wall), 2),
            outer=float(i.outer),
            wall=float(i.wall),
        )
    return out


#: size -> {hole, length, boss, outer, wall} (mm), from ``stdlib.standards.inserts``.
HEAT_SET: dict = _heat_set_table()


def size_d(size: str) -> float:
    return float(str(size).lstrip("Mm"))


def pilot_d(size: str, mode: str = "self_tap") -> float:
    """Hole Ø in a printed boss: self-tapping pilot, heat-set insert or tapped."""
    if mode == "insert":
        if size not in HEAT_SET:
            raise FitError(f"no heat-set insert size {size!r} (have {list(HEAT_SET)})")
        return HEAT_SET[size]["hole"]
    d = size_d(size)
    if mode == "tapped":
        return tap_drill_diameter(d)
    return max(d * 0.85, tap_drill_diameter(d))  # plastic self-tapping pilot


def boss_d(size: str, mode: str = "self_tap") -> float:
    if mode == "insert":
        return HEAT_SET[size]["boss"]
    return 2.2 * size_d(size) + 1.0


def plane(
    position: Sequence[float],
    z_axis: Sequence[float] = (0.0, 0.0, 1.0),
    x_axis: Optional[Sequence[float]] = None,
) -> Sketch:
    """A sketch on the plane through ``position`` with normal ``z_axis``.

    The anchor is not added to a part, so its frame is rooted explicitly at
    the part origin (identity ``*_origin`` frame): the replicad kernel takes a
    parentless sketch frame as "already in component space" and dropped its
    position and rotation, so every such plane collapsed onto the part's XY
    plane (wall cut-outs, display windows and pane pockets were cut at the
    origin or not at all, bezels extruded the wrong way)."""
    from cadbuildr.foundation.gen.models import BoolParameter, Frame, StringParameter

    anchor = make_anchor(
        "_sketch",
        [float(v) for v in position],
        z_axis=[float(v) for v in z_axis],
        x_axis=None if x_axis is None else [float(v) for v in x_axis],
    )
    anchor.frame.top_frame = Frame(
        top_frame=None,
        name=StringParameter(value="sketch_plane_origin"),
        display=BoolParameter(value=False),
        position=[0.0, 0.0, 0.0],
        quaternion=[1.0, 0.0, 0.0, 0.0],
    )
    return Sketch(anchor_plane(anchor))


def rrect(
    sketch: Sketch, cx: float, cy: float, w: float, h: float, r: float = 0.0
) -> Any:
    r = min(float(r), w / 2.0 - 0.01, h / 2.0 - 0.01)
    if r > 0.05:
        return RectangleRounded(Point(sketch, cx, cy), float(w), float(h), float(r))
    return Rectangle.from_center_and_sides(Point(sketch, cx, cy), float(w), float(h))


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
    """A (rounded) rectangle in XY extruded from z0 to z1."""
    s = plane((0.0, 0.0, 0.0))
    op = Extrusion(rrect(s, cx, cy, w, h, r), float(z1), float(z0), cut=cut)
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
    s = plane((0.0, 0.0, 0.0))
    shapes = [Circle(Point(s, float(x), float(y)), float(radius)) for x, y in centres]
    if not shapes:
        return None
    op = Extrusion(shapes, float(z1), float(z0), cut=cut)
    part.add_operation(op)
    return op


def box(part: Any, lo: Sequence[float], hi: Sequence[float], cut: bool = False) -> Any:
    """Axis-aligned box from ``lo`` to ``hi``."""
    s = plane((0.0, 0.0, 0.0))
    cx, cy = (lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0
    op = Extrusion(
        Rectangle.from_center_and_sides(Point(s, cx, cy), hi[0] - lo[0], hi[1] - lo[1]),
        float(hi[2]),
        float(lo[2]),
        cut=cut,
    )
    part.add_operation(op)
    return op


def u_profile(sketch: Sketch, width: float, height: float, t: float, r: float) -> Any:
    """Closed outline of a sheet bent into a U: outer width ``width``, legs
    ``height`` tall (sketch v up), sheet ``t``, inner bend radius ``r`` (outer
    radius ``r + t``). Arcs: negative radius = counter-clockwise."""
    R = r + t
    h2 = width / 2.0
    if height <= R + 0.1 or width <= 2 * R + 0.2:
        raise FitError(
            f"a U of {width:.1f} x {height:.1f} mm cannot take {r} mm bends in {t} mm sheet"
        )
    pen = sketch.pencil
    pen.move_to(-h2, height)
    pen.line_to(-h2, R)
    pen.arc_to(-h2 + R, 0.0, -R)
    pen.line_to(h2 - R, 0.0)
    pen.arc_to(h2, R, -R)
    pen.line_to(h2, height)
    pen.line_to(h2 - t, height)
    pen.line_to(h2 - t, R)
    if r > 1e-6:
        pen.arc_to(h2 - R, t, r)
    pen.line_to(-h2 + R, t)
    if r > 1e-6:
        pen.arc_to(-h2 + t, R, r)
    pen.line_to(-h2 + t, height)
    return pen.close()


def flat_length(outer: float, leg: float, t: float, r: float, k: float = 0.44) -> float:
    """Developed length of a U bent from one blank: outer width ``outer``,
    two legs ``leg`` tall (outer), two 90 deg bends of inner radius ``r``:
    floor straight ``outer - 2R`` + legs ``2 (leg - R)`` + ``2 BA``
    (``R = r + t``, ``BA = pi / 2 (r + k t)``)."""
    R = r + t
    return outer - 2 * R + 2 * (leg - R) + 2 * bend_allowance(r, t, k)


def rounded_polygon(
    sketch: Sketch, pts: Sequence[Tuple[float, float]], radii: Sequence[float]
) -> Any:
    """Closed outline through ``pts`` with each corner rounded by its radius
    (0 = sharp). Fails loudly when a radius does not fit its edges."""
    P = [np.asarray(p, dtype=float) for p in pts]
    n = len(P)
    corners = []
    for i in range(n):
        r = float(radii[i])
        if r <= 1e-9:
            corners.append((P[i], P[i], 0.0))
            continue
        a = P[i] - P[i - 1]
        b = P[(i + 1) % n] - P[i]
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        a, b = a / la, b / lb
        theta = math.acos(max(-1.0, min(1.0, float(np.dot(-a, b)))))
        d = r / math.tan(theta / 2.0)
        if d > min(la, lb) + 1e-6:
            raise FitError(
                f"corner radius {r} mm does not fit edges of {la:.2f} / {lb:.2f} mm"
            )
        left = (a[0] * b[1] - a[1] * b[0]) > 0
        corners.append((P[i] - a * d, P[i] + b * d, -r if left else r))
    pen = sketch.pencil
    pen.move_to(*corners[0][1])
    for i in list(range(1, n)) + [0]:
        t1, t2, r = corners[i]
        pen.line_to(*t1)
        if r:
            pen.arc_to(*t2, r)
    return pen.close()


def bent_polygon(
    sketch: Sketch,
    pts: Sequence[Tuple[float, float]],
    bends: Sequence[int],
    r: float,
    t: float,
) -> Any:
    """A sheet cross-section with its bends rounded: at each vertex in
    ``bends`` the convex (outer) corner gets ``r + t``, the concave (inner)
    corner ``r``."""
    P = [np.asarray(p, dtype=float) for p in pts]
    n = len(P)
    area = sum(
        P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n)
    )
    radii = []
    for i in range(n):
        if i not in bends:
            radii.append(0.0)
            continue
        a, b = P[i] - P[i - 1], P[(i + 1) % n] - P[i]
        turn = a[0] * b[1] - a[1] * b[0]
        convex = (turn > 0) == (area > 0)
        radii.append(r + t if convex else r)
    return rounded_polygon(sketch, pts, radii)


def l_profile(sketch: Sketch, width: float, height: float, t: float, r: float) -> Any:
    """A sheet strip of ``width`` (sketch u) with one leg bent up at +u to
    ``height``; inner bend radius ``r``."""
    w = width / 2.0
    pts = [(-w, 0.0), (w, 0.0), (w, height), (w - t, height), (w - t, t), (-w, t)]
    return bent_polygon(sketch, pts, (1, 4), r, t)


def bend_allowance(
    r: float, t: float, k: float = 0.44, angle_deg: float = 90.0
) -> float:
    """Arc length of the neutral fibre of one bend: ``angle * (r + k t)``."""
    return math.radians(angle_deg) * (r + k * t)


# --------------------------------------------------------------------------- #
# Bosses and screw points
# --------------------------------------------------------------------------- #


def boss(
    part: Any,
    name: str,
    x: float,
    y: float,
    size: str,
    z_base: float,
    z_top: float,
    *,
    mode: str = "self_tap",
    group: str = "bosses",
    ribs: int = 0,
    rib_t: float = 1.2,
) -> Any:
    """A screw boss from ``z_base`` to ``z_top`` with a pilot / insert hole;
    binds ``NutSeat(size)`` on the top face (+Z up). ``ribs`` (0 or 4)
    radial gussets ``rib_t`` thick tie the boss to the floor over 60 % of
    its height (printed bosses shear off when a screw is driven without them)."""
    if z_top - z_base < 0.5:
        raise FitError(f"boss {name}: no room ({z_top - z_base:.2f} mm)")
    rb = boss_d(size, mode) / 2.0
    cylinders(part, [(x, y)], rb, z_base - 0.01, z_top)
    if ribs:
        zr = z_base + 0.6 * (z_top - z_base)
        L = rb + 2.5
        box(part, (x - L, y - rib_t / 2, z_base - 0.01), (x + L, y + rib_t / 2, zr))
        box(part, (x - rib_t / 2, y - L, z_base - 0.01), (x + rib_t / 2, y + L, zr))
    depth = min(
        z_top - z_base + 0.0, max(HEAT_SET.get(size, {}).get("length", 6.0) + 1.0, 6.0)
    )
    cylinders(
        part, [(x, y)], pilot_d(size, mode) / 2.0, z_top - depth, z_top + 0.01, cut=True
    )
    anchor = part.add_anchor(make_anchor(name, (x, y, z_top)))
    return part.add_interface(NutSeat(size=size), anchor, group=group)


def clearance_hole(
    part: Any,
    name: str,
    x: float,
    y: float,
    size: str,
    z_bottom: float,
    z_top: float,
    *,
    group: str,
    counterbore: bool = False,
    under: bool = True,
) -> Tuple[Any, Optional[Any]]:
    """A vertical clearance hole; ``ScrewHole`` on top (+Z up) and, with
    ``under``, on the underside (+Z down, ``<name>_under``)."""
    d = clearance_diameter(size_d(size))
    cylinders(part, [(x, y)], d / 2.0, z_bottom - 0.01, z_top + 0.01, cut=True)
    depth = z_top - z_bottom
    top_z = z_top
    if counterbore:
        head = 1.8 * size_d(size) + 0.6
        cb = min(size_d(size) + 0.2, depth * 0.6)
        cylinders(part, [(x, y)], head / 2.0, z_top - cb, z_top + 0.01, cut=True)
        top_z = z_top - cb
        depth = top_z - z_bottom
    top = part.add_anchor(make_anchor(name, (x, y, top_z)))
    t = part.add_interface(
        ScrewHole(size=size, depth=round(depth, 3)), top, group=group
    )
    u = None
    if under:
        a = part.add_anchor(make_anchor(f"{name}_under", (x, y, z_bottom), z_down=True))
        u = part.add_interface(
            ScrewHole(size=size, depth=round(depth, 3)), a, group=f"{group}_under"
        )
    return t, u


# --------------------------------------------------------------------------- #
# Openings
# --------------------------------------------------------------------------- #


def opening_frame(
    normal: Sequence[float], x_axis: Sequence[float]
) -> Tuple[np.ndarray, np.ndarray]:
    n = np.asarray(normal, dtype=float)
    n = n / np.linalg.norm(n)
    x = np.asarray(x_axis, dtype=float)
    x = x - np.dot(x, n) * n
    if np.linalg.norm(x) < 1e-6:
        x = (
            np.cross([0.0, 0.0, 1.0], n)
            if abs(n[2]) < 0.9
            else np.array([1.0, 0.0, 0.0])
        )
    return n, x / np.linalg.norm(x)


def cut_opening(
    part: Any,
    name: str,
    centre: Sequence[float],
    normal: Sequence[float],
    x_axis: Sequence[float],
    width: float,
    height: float,
    thickness: float,
    *,
    kind: str,
    margin: float = 0.5,
    round_: bool = False,
    window: bool = False,
    extra_depth: float = 0.0,
) -> Any:
    """Cut a ``width`` x ``height`` opening (plus ``margin`` per side) through
    a panel of ``thickness`` whose OUTER face passes through ``centre``
    (normal ``normal``); binds ``PanelCutout`` (or ``PanelWindow``) there."""
    n, x = opening_frame(normal, x_axis)
    w, h = float(width) + 2 * margin, float(height) + 2 * margin
    s = plane(centre, n, x)
    if round_:
        shape = Circle(Point(s, 0.0, 0.0), max(w, h) / 2.0)
        w = h = max(w, h)
    else:
        shape = rrect(s, 0.0, 0.0, w, h, min(1.0, min(w, h) / 4.0))
    part.add_operation(
        Extrusion(shape, 0.5, -(float(thickness) + 0.5 + extra_depth), cut=True)
    )
    anchor = part.add_anchor(
        make_anchor(name, [float(v) for v in centre], z_axis=list(n), x_axis=list(x))
    )
    cls = PanelWindow if window else PanelCutout
    return part.add_interface(
        cls(kind=kind, width=round(w, 3), height=round(h, 3)),
        anchor,
        group="windows" if window else "cutouts",
    )


# --------------------------------------------------------------------------- #
# Vents and grilles
# --------------------------------------------------------------------------- #

VENT_PATTERNS = ("none", "slots", "hex", "round")


def _clear(c: Box2, keepouts: Sequence[Box2]) -> bool:
    return all(
        c[2] < k[0] or c[0] > k[2] or c[3] < k[1] or c[1] > k[3] for k in keepouts
    )


def vent_cut(
    part: Any,
    centre: Sequence[float],
    normal: Sequence[float],
    x_axis: Sequence[float],
    width: float,
    height: float,
    thickness: float,
    *,
    pattern: str = "slots",
    size: float = 2.5,
    pitch: Optional[float] = None,
    keepouts: Sequence[Box2] = (),
    margin: float = 2.0,
) -> int:
    """Cut a vent / grille of ``pattern`` over a ``width`` x ``height`` area of
    a panel (outer face through ``centre``). Holes whose box (local u, v)
    meets a ``keepouts`` box, inflated by ``margin``, are skipped. Returns the
    number of holes cut."""
    if pattern == "none":
        return 0
    if pattern not in VENT_PATTERNS:
        raise FitError(f"vent pattern must be one of {VENT_PATTERNS}, got {pattern!r}")
    if width <= size or height <= size:
        return 0
    n, x = opening_frame(normal, x_axis)
    s = plane(centre, n, x)
    keep = [
        (k[0] - margin, k[1] - margin, k[2] + margin, k[3] + margin) for k in keepouts
    ]
    shapes = []
    if pattern == "slots":
        pitch = pitch or size * 2.2
        rows = int((height - size) // pitch) + 1
        v0 = -(rows - 1) * pitch / 2.0
        for i in range(rows):
            v = v0 + i * pitch
            # split each slot around keep-outs
            u_lo, u_hi = -width / 2.0, width / 2.0
            spans = [(u_lo, u_hi)]
            for k in keep:
                if k[1] - size / 2 <= v <= k[3] + size / 2:
                    spans = [
                        seg
                        for a, b in spans
                        for seg in ((a, min(b, k[0])), (max(a, k[2]), b))
                        if seg[1] - seg[0] > 2 * size
                    ]
            for a, b in spans:
                shapes.append(rrect(s, (a + b) / 2.0, v, b - a, size, size / 2.0))
    else:
        pitch = pitch or size * (1.6 if pattern == "hex" else 1.7)
        dv = pitch * (math.sqrt(3) / 2.0)
        rows = int((height - size) // dv) + 1
        cols = int((width - size) // pitch) + 1
        v0 = -(rows - 1) * dv / 2.0
        for i in range(rows):
            n_cols = cols - (1 if i % 2 else 0)
            u0 = -(n_cols - 1) * pitch / 2.0
            for j in range(n_cols):
                u, v = u0 + j * pitch, v0 + i * dv
                r = size / 2.0
                if not _clear((u - r, v - r, u + r, v + r), keep):
                    continue
                if pattern == "hex":
                    shapes.append(Hexagon(center=Point(s, u, v), radius=r))
                else:
                    shapes.append(Circle(Point(s, u, v), r))
    if shapes:
        part.add_operation(Extrusion(shapes, 0.5, -(float(thickness) + 0.5), cut=True))
    return len(shapes)


# --------------------------------------------------------------------------- #
# Rim features
# --------------------------------------------------------------------------- #

# Face-seal groove for a round gasket cord: the groove is the stdlib face
# gland (``cadbuildr.stdlib.standards.seals.gland(cs, "face")``) for a stocked
# ISO 3601-1 cross-section (no local 1.35 x / 0.75 x rule).
# Squeeze 20 %: the low end of the stdlib face rule (20-35 %), inside the
# 5-30 % range at both tolerance extremes and the 15-25 % of the 1.78 mm row
# (depth 1.42 mm vs 1.40-1.45) of Global O-Ring's static face table [S116]
# https://www.globaloring.com/o-ring-groove-design/ ; gland fill 70 % (<= 85 %).
GASKET_SQUEEZE = 0.20
GASKET_FILL = 0.70
GASKET_SKIN = 0.8  # material kept each side of the groove (CADbuildr practice)


def _iso_cords() -> Tuple[float, ...]:
    from cadbuildr.stdlib.standards.seals import ISO3601_SECTIONS

    return tuple(ISO3601_SECTIONS)


GASKET_CORDS: Tuple[float, ...] = _iso_cords()


def gasket_gland(cord: float) -> Any:
    """The stdlib face gland for a stocked ``cord`` (ISO 3601-1 section, mm);
    ``FitError`` for a cord that is not stocked."""
    from cadbuildr.stdlib.standards.seals import gland

    cord = float(cord)
    if not any(abs(cord - c) < 1e-6 for c in GASKET_CORDS):
        near = min(GASKET_CORDS, key=lambda c: abs(c - cord))
        raise FitError(
            f"gasket cord {cord:g} mm is not a stocked ISO 3601-1 cross-section "
            f"{GASKET_CORDS}; use {near:g} mm"
        )
    return gland(cord, "face", squeeze=GASKET_SQUEEZE, fill=GASKET_FILL)


def gasket_wall(cord: float) -> float:
    """Thinnest wall that holds the ``cord`` groove with 0.8 mm each side."""
    return round(gasket_gland(cord).width + 2 * GASKET_SKIN, 2)


def gasket_groove(
    part: Any,
    inner: Tuple[float, float],
    wall: float,
    r_in: float,
    z_rim: float,
    cord: float,
) -> Tuple[float, float]:
    """Cut a face-seal groove for a stocked ISO 3601 ``cord`` (mm) along the
    middle of the rim, sized by ``stdlib.seals.gland(cord, "face")``.
    Returns (width, depth); raises ``FitError`` for an unstocked cord or a
    wall too thin to keep 0.8 mm of material each side."""
    g = gasket_gland(cord)
    gw, gd = g.width, g.depth
    if wall < gw + 2 * GASKET_SKIN - 1e-9:
        raise FitError(
            f"wall {wall} mm too thin for a {cord:g} mm gasket groove "
            f"(needs >= {gw + 2 * GASKET_SKIN:.2f} mm)"
        )
    mid_w, mid_h = inner[0] + wall, inner[1] + wall
    r_mid = r_in + wall / 2.0
    slab(
        part,
        mid_w + gw,
        mid_h + gw,
        z_rim - gd,
        z_rim + 0.01,
        r=r_mid + gw / 2.0,
        cut=True,
    )
    # re-add the inner land
    slab(
        part,
        mid_w - gw,
        mid_h - gw,
        z_rim - gd - 0.01,
        z_rim,
        r=max(r_mid - gw / 2.0, 0.1),
    )
    slab(part, inner[0], inner[1], z_rim - gd - 0.02, z_rim + 0.02, r=r_in, cut=True)
    return gw, gd


def wall_ears(
    part: Any,
    outer: Tuple[float, float],
    thickness: float,
    *,
    size: str = "M4",
    length: float = 12.0,
    width: float = 16.0,
    group: str = "wall",
    prefix: str = "ear",
) -> List[Any]:
    """Two flat mounting ears at the floor on the ±X ends, each with a
    clearance slot; ``ScrewHole`` group ``group`` (``wall``) on their top
    faces, anchors ``<prefix>_pos`` / ``<prefix>_neg``."""
    out = []
    d = clearance_diameter(size_d(size))
    for sx, tag in ((1.0, "pos"), (-1.0, "neg")):
        cx = sx * (outer[0] / 2.0 + length / 2.0 - 1.0)
        slab(
            part,
            length + 2.0,
            width,
            0.0,
            thickness,
            r=min(width / 2.0 - 0.1, 4.0),
            cx=cx,
        )
        hx = sx * (outer[0] / 2.0 + length / 2.0)
        s = plane((0.0, 0.0, 0.0))
        slot = rrect(s, hx, 0.0, d + 3.0, d, d / 2.0)
        part.add_operation(Extrusion(slot, thickness + 0.01, -0.01, cut=True))
        anchor = part.add_anchor(make_anchor(f"{prefix}_{tag}", (hx, 0.0, thickness)))
        out.append(
            part.add_interface(
                ScrewHole(size=size, depth=thickness), anchor, group=group
            )
        )
    return out


#: T-slot series a case can be screwed to: the T-nut screw and the slot
#: opening (20 series: M5 in a 6 mm slot; 30 series: M6 in 8 mm; 40 series:
#: M8 in 8 mm), as sold for 20x20 / 30x30 / 40x40 profiles.
SLOT_SERIES = {
    "2020": dict(screw="M5", slot=6.0),
    "3030": dict(screw="M6", slot=8.0),
    "4040": dict(screw="M8", slot=8.0),
}


def slot_tabs(part: Any, outer: Tuple[float, float], thickness: float, series: str = "2020") -> List[Any]:
    """Two tabs at the floor on the ±X ends whose screw slots lie on one line
    (Y = 0), so the case back sits flat on a T-slot profile face and both
    screws go into T-nuts in the same slot. ``ScrewHole`` group ``slot``,
    anchors ``slot_pos`` / ``slot_neg`` (top of the tab, +Z up: the screw
    head side; the profile is under the back face)."""
    if series not in SLOT_SERIES:
        raise ValueError(f"unknown T-slot series {series!r}; pick {list(SLOT_SERIES)}")
    screw = SLOT_SERIES[series]["screw"]
    width = max(16.0, float(series[:2]) - 2.0)
    return wall_ears(
        part, outer, thickness, size=screw, length=14.0, width=width, group="slot", prefix="slot"
    )


def label_recess(
    part: Any,
    centre: Sequence[float],
    w: float,
    h: float,
    depth: float = 0.4,
    text: str = "",
) -> None:
    """A shallow recess for a stick-on label (and optional engraved text) on
    an upward face through ``centre``."""
    s = plane(centre)
    part.add_operation(Extrusion(rrect(s, 0.0, 0.0, w, h, 1.0), 0.01, -depth, cut=True))
    if text:
        from cadbuildr.foundation import Text

        t = Text(
            sketch=plane((centre[0], centre[1], centre[2] - depth)),
            text=text,
            size=min(h * 0.5, 8.0),
        )
        part.add_operation(Extrusion(t, 0.0, -0.4, cut=True))


__all__ = [
    "GASKET_CORDS",
    "GASKET_FILL",
    "GASKET_SQUEEZE",
    "HEAT_SET",
    "VENT_PATTERNS",
    "boss",
    "boss_d",
    "box",
    "clearance_hole",
    "cut_opening",
    "cylinders",
    "gasket_gland",
    "gasket_groove",
    "gasket_wall",
    "label_recess",
    "pilot_d",
    "plane",
    "rrect",
    "size_d",
    "slab",
    "flat_length",
    "rounded_polygon",
    "bent_polygon",
    "l_profile",
    "u_profile",
    "bend_allowance",
    "vent_cut",
    "wall_ears",
]
