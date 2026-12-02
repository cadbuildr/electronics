"""Turn loose ``Edge.Cuts`` primitives into closed board outlines.

KiCad stores the board edge as unordered lines / arcs / circles. This chains
them end to end into closed loops and returns each loop as the
``(x, y, bulge)`` vertex list :class:`~cadbuildr.electronics.board.PCBBoard`
takes (true arcs, counter-clockwise). The largest loop is the board; the
others are internal cut-outs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from ..errors import ElectronicsError
from .model import Arc, CircleShape, Pt, Shape

#: End points closer than this are treated as joined (KiCad files often have
#: micro-gaps from unit conversions).
JOIN_TOL = 0.05


def _bulge(a: Pt, mid: Pt, b: Pt) -> float:
    """DXF bulge (``tan(sweep/4)``, CCW positive) of the arc a → mid → b."""
    cx, cy = b[0] - a[0], b[1] - a[1]
    chord = math.hypot(cx, cy)
    if chord < 1e-12:
        return 0.0
    cross = cx * (mid[1] - a[1]) - cy * (mid[0] - a[0])
    sagitta = abs(cross) / chord
    # mid on the right of a→b means the arc turns counter-clockwise.
    return (2.0 * sagitta / chord) * (1.0 if cross < 0 else -1.0)


@dataclass
class Loop:
    vertices: list[tuple]  # (x, y, bulge)
    circle: Optional[tuple[float, float, float]] = None  # (cx, cy, r) for full circles

    @property
    def area(self) -> float:
        """Signed area (CCW positive), arcs included."""
        v = self.vertices
        a = 0.0
        for i, (x0, y0, b) in enumerate(v):
            x1, y1 = v[(i + 1) % len(v)][:2]
            a += x0 * y1 - x1 * y0
            if b:
                c = math.hypot(x1 - x0, y1 - y0)
                theta = 4.0 * math.atan(b)
                r = c / (2.0 * math.sin(theta / 2.0)) if abs(math.sin(theta / 2.0)) > 1e-12 else 0.0
                a += r * r * (theta - math.sin(theta))  # segment area (signed by theta)
        return a / 2.0

    def ccw(self) -> "Loop":
        if self.area >= 0:
            return self
        v = self.vertices
        n = len(v)
        out = []
        for i in range(n):
            j = (n - i) % n  # walk backwards, starting at v[0]
            prev_edge_bulge = v[(j - 1) % n][2]
            out.append((v[j][0], v[j][1], -prev_edge_bulge))
        return Loop(out, self.circle)

    def bounds(self) -> tuple[float, float, float, float]:
        pts = [p for p in sample(self)]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return min(xs), max(xs), min(ys), max(ys)

    def translated(self, dx: float, dy: float) -> "Loop":
        c = self.circle
        return Loop(
            [(x + dx, y + dy, b) for x, y, b in self.vertices],
            (c[0] + dx, c[1] + dy, c[2]) if c else None,
        )


def sample(loop: Loop, per_arc: int = 16) -> list[Pt]:
    """Points along the loop (arcs sampled) — for bounds and point tests."""
    out: list[Pt] = []
    v = loop.vertices
    for i, (x0, y0, b) in enumerate(v):
        x1, y1 = v[(i + 1) % len(v)][:2]
        out.append((x0, y0))
        if b:
            theta = 4.0 * math.atan(b)
            c = math.hypot(x1 - x0, y1 - y0)
            r = c / (2.0 * math.sin(theta / 2.0))
            # centre: from chord midpoint, perpendicular (left for CCW)
            mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            d = r * math.cos(theta / 2.0)
            nx, ny = -(y1 - y0) / c, (x1 - x0) / c
            cx, cy = mx + nx * d, my + ny * d
            a0 = math.atan2(y0 - cy, x0 - cx)
            for k in range(1, per_arc):
                t = a0 + theta * k / per_arc
                out.append((cx + abs(r) * math.cos(t), cy + abs(r) * math.sin(t)))
    return out


def circle_loop(c: CircleShape) -> Loop:
    """A full circle as three 120 degree arcs (a profile needs 3 vertices)."""
    cx, cy = c.center
    r = c.radius
    b = math.tan(math.radians(120.0) / 4.0)
    pts = [rotate_pt((r, 0.0), 120.0 * k) for k in range(3)]
    return Loop([(cx + px, cy + py, b) for px, py in pts], (cx, cy, r))


def rotate_pt(p: Pt, deg: float) -> Pt:
    t = math.radians(deg)
    return (p[0] * math.cos(t) - p[1] * math.sin(t), p[0] * math.sin(t) + p[1] * math.cos(t))


def chain(shapes: list[Shape], tol: float = JOIN_TOL) -> tuple[list[Loop], list[Shape]]:
    """Chain segments and arcs into closed loops. Returns ``(loops,
    leftovers)``; full circles become loops of two half arcs."""
    loops: list[Loop] = [circle_loop(s) for s in shapes if isinstance(s, CircleShape)]
    edges = [s for s in shapes if not isinstance(s, CircleShape)]
    edges = [e for e in edges if math.dist(e.a, e.b) > 1e-9 or isinstance(e, Arc)]
    used = [False] * len(edges)
    leftovers: list[Shape] = []

    def oriented(e: Shape, forward: bool) -> tuple[Pt, Pt, float]:
        if isinstance(e, Arc):
            b = _bulge(e.a, e.mid, e.b)
            return (e.a, e.b, b) if forward else (e.b, e.a, -b)
        return (e.a, e.b, 0.0) if forward else (e.b, e.a, 0.0)

    for i, e in enumerate(edges):
        if used[i]:
            continue
        used[i] = True
        start, cur, b = oriented(e, True)
        verts = [(start[0], start[1], b)]
        members = [e]
        closed = math.dist(cur, start) <= tol
        while not closed:
            best = None
            for j, f in enumerate(edges):
                if used[j]:
                    continue
                if math.dist(f.a, cur) <= tol:
                    best = (j, True, math.dist(f.a, cur))
                elif math.dist(f.b, cur) <= tol:
                    best = (j, False, math.dist(f.b, cur))
                if best and best[2] < 1e-6:
                    break
            if best is None:
                break
            j, fwd, _ = best
            used[j] = True
            a, nxt, bb = oriented(edges[j], fwd)
            verts.append((cur[0], cur[1], bb))
            members.append(edges[j])
            cur = nxt
            closed = math.dist(cur, start) <= tol
        if closed and (len(verts) >= 2 and (len(verts) >= 3 or any(v[2] for v in verts))):
            loops.append(Loop(verts))
        else:
            leftovers += members
    return loops, leftovers


def _clean(loop: Loop, eps: float = 1e-3) -> Loop:
    """Drop zero-length edges (KiCad joins often repeat a point)."""
    v = list(loop.vertices)
    changed = True
    while changed and len(v) > 3:
        changed = False
        for i in range(len(v)):
            j = (i + 1) % len(v)
            if math.dist(v[i][:2], v[j][:2]) < eps:
                del v[i]
                changed = True
                break
    return Loop(v, loop.circle)


def board_outline(shapes: list[Shape]) -> tuple[Loop, list[Loop], list[Shape]]:
    """``(outer, holes, leftovers)``: the largest closed loop is the board."""
    loops, leftovers = chain(shapes)
    loops = [_clean(lp) for lp in loops]
    if not loops:
        raise ElectronicsError(
            "no closed board outline on Edge.Cuts; close the outline in KiCad "
            "(Inspect > Board Setup > Board Outline check) or pass outline= "
            "to import_kicad_pcb"
        )
    loops = [lp.ccw() for lp in loops]
    loops.sort(key=lambda lp: abs(lp.area), reverse=True)
    return loops[0], loops[1:], leftovers


__all__ = ["Loop", "chain", "board_outline", "sample", "circle_loop", "JOIN_TOL"]
