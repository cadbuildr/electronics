"""Route geometry: a 3D polyline with every corner replaced by a tangent arc.

Pure math (no foundation): the harness builds cable bodies from
:func:`fillet` and measures lengths / bend radii with it. Millimetres.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from .errors import RouteError

Vec = Tuple[float, float, float]


def add(a, b) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a, s: float) -> Vec:
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b) -> Vec:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def norm(a) -> float:
    return math.sqrt(dot(a, a))


def unit(a) -> Vec:
    n = norm(a)
    if n < 1e-12:
        raise RouteError("zero-length direction in a cable route")
    return mul(a, 1.0 / n)


def dist(a, b) -> float:
    return norm(sub(a, b))


def polyline_length(points: Sequence[Vec]) -> float:
    return sum(dist(points[i], points[i + 1]) for i in range(len(points) - 1))


@dataclass(frozen=True)
class Bend:
    """One filleted corner: waypoint index, achieved radius, turn angle (rad)."""

    index: int
    point: Vec
    radius: float
    angle: float

    @property
    def length(self) -> float:
        return self.radius * self.angle


@dataclass(frozen=True)
class Path:
    """A filleted route: ``samples`` lie on the centre line (straights and
    arcs), ``bends`` list each rounded corner, ``length`` is exact."""

    samples: Tuple[Vec, ...]
    bends: Tuple[Bend, ...]
    length: float
    start_tangent: Vec
    end_tangent: Vec
    #: a flat cable rolled into a tube along this path
    rolled: bool = False

    @property
    def min_radius(self) -> Optional[float]:
        return min((b.radius for b in self.bends), default=None)


def dedupe(points: Sequence[Sequence[float]], tol: float = 1e-6) -> List[Vec]:
    out: List[Vec] = []
    for p in points:
        q = (float(p[0]), float(p[1]), float(p[2]))
        if not out or dist(out[-1], q) > tol:
            out.append(q)
    return out


#: spline points of a cable body: the turn between two of them (rad) and how
#: fast their distance may grow with the distance from a bend
SPINE_TURN, SPINE_GROWTH = 0.35, 0.3


def spine_points(path: Path, window: float = 2.0) -> List[Vec]:
    """The points a smooth curve needs to follow ``path``: close together in
    the bends, far apart on the straights, both ends included.

    A swept body gets the same number of facets between every two points, so
    fewer points make a lighter cable. ``window`` is the length (mm) over
    which the turn is measured. The curve stays within about 0.1 mm of the
    path; a path with few samples is returned as it is.
    """
    pts = dedupe(path.samples, tol=1e-3)
    n = len(pts)
    if n < 4:
        return pts
    along, turned = [0.0], [0.0]
    dirs = [path.start_tangent]
    for p, q in zip(pts, pts[1:]):
        along.append(along[-1] + dist(p, q))
        dirs.append(unit(sub(q, p)))
    dirs.append(path.end_tangent)
    for u, v in zip(dirs, dirs[1:]):
        turned.append(turned[-1] + math.atan2(norm(cross(u, v)), dot(u, v)))
    # the distance wanted between points: short where the path turns ...
    want = []
    for s in along:
        lo = bisect_left(along, s - window / 2.0 - 1e-9)
        hi = bisect_right(along, s + window / 2.0 + 1e-9)
        want.append(SPINE_TURN * window / max(turned[hi] - turned[lo], 1e-9))
    # ... and growing slowly away from there
    for i in range(1, n):
        want[i] = min(want[i], want[i - 1] + SPINE_GROWTH * (along[i] - along[i - 1]))
    for i in range(n - 2, -1, -1):
        want[i] = min(want[i], want[i + 1] + SPINE_GROWTH * (along[i + 1] - along[i]))
    want = [max(w, 0.3) for w in want]
    count = [0.0]
    for i in range(1, n):
        count.append(
            count[-1] + 2.0 * (along[i] - along[i - 1]) / (want[i] + want[i - 1])
        )
    spans = max(2, math.ceil(count[-1]))
    if spans >= n - 1:
        return pts
    out, j = [pts[0]], 1
    for k in range(1, spans):
        at = count[-1] * k / spans
        while count[j] < at:
            j += 1
        f = (at - count[j - 1]) / (count[j] - count[j - 1])
        out.append(add(pts[j - 1], mul(sub(pts[j], pts[j - 1]), f)))
    return out + [pts[-1]]


def fillet(
    points: Sequence[Sequence[float]],
    radius,
    *,
    step: float = 4.0,
    arc_step_deg: float = 15.0,
) -> Path:
    """Round every interior corner of ``points`` with ``radius`` (mm, or a
    function of the corner point giving its radius).

    Where two corners share a straight too short for both tangents, it is
    split in proportion to their wanted tangents and the radius shrinks to fit: the
    achieved radius is in :attr:`Path.bends` (checks compare it with the
    cable's minimum bend radius). A waypoint that doubles the route back on
    itself (turn of ~180 deg) raises :class:`RouteError`.
    """
    pts = dedupe(points)
    if len(pts) < 2:
        raise RouteError("a cable route needs at least two distinct points")
    rad = radius if callable(radius) else (lambda _p, _r=float(radius): _r)
    n = len(pts)
    seg = [dist(pts[i], pts[i + 1]) for i in range(n - 1)]
    dirs = [unit(sub(pts[i + 1], pts[i])) for i in range(n - 1)]
    # turn angle and wanted tangent length at every interior point
    turn = [0.0] * n
    for i in range(1, n - 1):
        c = max(-1.0, min(1.0, dot(dirs[i - 1], dirs[i])))
        turn[i] = math.acos(c)
        if turn[i] > math.radians(179.0):
            raise RouteError(
                f"waypoint {i} {pts[i]} turns the route back on itself; add a point to go around"
            )
    want = [0.0] * n
    for i in range(1, n - 1):
        r_i = float(rad(pts[i]))
        if r_i <= 0:
            raise RouteError(f"bend radius must be positive, got {r_i} at {pts[i]}")
        want[i] = r_i * math.tan(turn[i] / 2.0) if turn[i] > 1e-6 else 0.0
    # a straight shared by two corners is split in proportion to what each wants
    tan_len = list(want)
    for i in range(1, n - 1):
        if want[i] == 0.0:
            continue
        lim = []
        for j, L in ((i - 1, seg[i - 1]), (i + 1, seg[i])):
            other = want[j] if 1 <= j <= n - 2 else 0.0
            lim.append(L * want[i] / (want[i] + other) if other > 0 else L)
        tan_len[i] = min(want[i], *lim)

    samples: List[Vec] = [pts[0]]
    bends: List[Bend] = []
    length = 0.0
    cursor = pts[0]

    def straight_to(p: Vec) -> None:
        nonlocal cursor, length
        d = dist(cursor, p)
        if d < 1e-9:
            return
        k = max(1, int(math.ceil(d / step)))
        for j in range(1, k + 1):
            samples.append(add(cursor, mul(sub(p, cursor), j / k)))
        length += d
        cursor = p

    for i in range(1, n - 1):
        t = turn[i]
        if t <= 1e-6 or tan_len[i] <= 1e-9:
            straight_to(pts[i])
            continue
        u, v = dirs[i - 1], dirs[i]
        r = tan_len[i] / math.tan(t / 2.0)
        a = sub(pts[i], mul(u, tan_len[i]))
        straight_to(a)
        inward = unit(sub(v, u))
        centre = add(pts[i], mul(inward, r / math.cos(t / 2.0)))
        e1 = mul(sub(a, centre), 1.0 / r)
        k = max(2, int(math.ceil(math.degrees(t) / arc_step_deg)))
        for j in range(1, k + 1):
            phi = t * j / k
            samples.append(
                add(centre, add(mul(e1, r * math.cos(phi)), mul(u, r * math.sin(phi))))
            )
        length += r * t
        cursor = samples[-1]
        bends.append(Bend(i, pts[i], r, t))
    straight_to(pts[-1])
    return Path(tuple(samples), tuple(bends), length, dirs[0], dirs[-1])


def rotate_onto(w: Sequence[float], u: Sequence[float], v: Sequence[float]) -> Vec:
    """``w`` rotated by the smallest rotation taking unit ``u`` onto unit ``v``
    (parallel transport of a cross-section axis round a corner)."""
    axis = cross(u, v)
    s = norm(axis)
    c = max(-1.0, min(1.0, dot(u, v)))
    if s < 1e-12:
        return (float(w[0]), float(w[1]), float(w[2]))
    k = mul(axis, 1.0 / s)
    ang = math.atan2(s, c)
    # Rodrigues
    kw = cross(k, w)
    return add(
        add(mul(w, math.cos(ang)), mul(kw, math.sin(ang))),
        mul(k, dot(k, w) * (1 - math.cos(ang))),
    )


def hard_bends(
    points: Sequence[Sequence[float]],
    width_axis: Sequence[float],
    tol_deg: float = 10.0,
) -> List[Tuple[int, float]]:
    """Corners where a flat cable would bend in its own plane: carrying the
    width axis along the polyline (no twist), a corner's bend axis must lie
    along the width. Returns ``(waypoint index, misalignment deg)``."""
    pts = dedupe(points)
    if len(pts) < 3:
        return []
    dirs = [unit(sub(pts[i + 1], pts[i])) for i in range(len(pts) - 1)]
    w = sub(width_axis, mul(dirs[0], dot(width_axis, dirs[0])))
    if norm(w) < 1e-9:
        raise RouteError("a flat cable's width axis is along its route start")
    w = unit(w)
    out = []
    for i in range(1, len(pts) - 1):
        u, v = dirs[i - 1], dirs[i]
        axis = cross(u, v)
        if norm(axis) > 1e-6:
            off = math.degrees(math.acos(min(1.0, abs(dot(unit(axis), w)))))
            if off > tol_deg:
                out.append((i, off))
        w = unit(rotate_onto(w, u, v))
    return out


def loop_point(a: Vec, b: Vec, extra: float, toward: Sequence[float]) -> Vec:
    """Apex of a service loop between ``a`` and ``b``: the point that makes
    ``a -> apex -> b`` longer than ``a -> b`` by ``extra``, offset toward
    ``toward`` (projected perpendicular to ``a -> b``)."""
    d = sub(b, a)
    L = norm(d)
    if L < 1e-9:
        raise RouteError("a service loop needs two distinct points")
    ax = mul(d, 1.0 / L)
    w = sub(tuple(float(x) for x in toward), mul(ax, dot(toward, ax)))
    if norm(w) < 1e-9:
        raise RouteError("service loop direction is parallel to the span it bridges")
    h = math.sqrt(max(((L + extra) / 2.0) ** 2 - (L / 2.0) ** 2, 0.0))
    return add(add(a, mul(d, 0.5)), mul(unit(w), h))


def loop_arc(
    a: Vec, b: Vec, extra: float, toward: Sequence[float], n: int = 10
) -> List[Vec]:
    """Interior points of a circular service loop from ``a`` to ``b`` whose
    arc is longer than the chord by ``extra``, bulging toward ``toward``
    (projected perpendicular to the chord). Up to a full half-circle and
    beyond (a major arc) when ``extra`` asks for it."""
    d = sub(b, a)
    c = norm(d)
    if c < 1e-9:
        raise RouteError("a service loop needs two distinct points")
    if extra <= 0:
        return []
    ax = mul(d, 1.0 / c)
    w = sub(tuple(float(x) for x in toward), mul(ax, dot(toward, ax)))
    if norm(w) < 1e-9:
        raise RouteError("service loop direction is parallel to the span it bridges")
    w = unit(w)
    target = c + float(extra)
    # arc of chord c subtending phi has length c * (phi/2) / sin(phi/2): solve for phi in (0, 2pi)
    lo, hi = 1e-6, 2.0 * math.pi - 1e-3
    if c * (hi / 2.0) / math.sin(hi / 2.0) < target:
        raise RouteError(
            f"service loop of {extra} mm is too long for a {c:.1f} mm span: add a waypoint"
        )
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if c * (mid / 2.0) / math.sin(mid / 2.0) < target:
            lo = mid
        else:
            hi = mid
    phi = 0.5 * (lo + hi)
    R = c / (2.0 * math.sin(phi / 2.0))
    centre = add(add(a, mul(d, 0.5)), mul(w, -R * math.cos(phi / 2.0)))
    e1 = mul(sub(a, centre), 1.0 / R)
    # rotate from a toward b through the bulge side
    e2 = unit(sub(w, mul(e1, dot(w, e1))))
    end = add(centre, mul(add(mul(e1, math.cos(phi)), mul(e2, math.sin(phi))), R))
    if dist(end, b) > 1e-6 * max(1.0, c):
        e2 = mul(e2, -1.0)
    return [
        add(
            centre,
            mul(add(mul(e1, math.cos(phi * k / n)), mul(e2, math.sin(phi * k / n))), R),
        )
        for k in range(1, n)
    ]


def loop_points(
    a: Vec, b: Vec, extra: float, toward: Sequence[float], n: int = 10
) -> List[Vec]:
    """Interior points of a service loop from ``a`` to ``b`` adding ``extra``
    to the chord: a hairpin (two legs along ``toward`` joined by a half
    circle of the chord's diameter) when ``extra`` is at least
    ``(pi/2 - 1) x chord``, else a shallow circular arc (:func:`loop_arc`)."""
    d = sub(b, a)
    c = norm(d)
    if c < 1e-9:
        raise RouteError("a service loop needs two distinct points")
    h = (float(extra) - (math.pi / 2.0 - 1.0) * c) / 2.0
    if h <= 1e-6:
        return loop_arc(a, b, extra, toward, n=n)
    ax = mul(d, 1.0 / c)
    w = sub(tuple(float(x) for x in toward), mul(ax, dot(toward, ax)))
    if norm(w) < 1e-9:
        raise RouteError("service loop direction is parallel to the span it bridges")
    w = unit(w)
    a2, b2 = add(a, mul(w, h)), add(b, mul(w, h))
    centre = add(a2, mul(d, 0.5))
    r = c / 2.0
    e1 = mul(ax, -1.0)
    arc = [
        add(
            centre,
            add(
                mul(e1, r * math.cos(math.pi * k / n)),
                mul(w, r * math.sin(math.pi * k / n)),
            ),
        )
        for k in range(1, n)
    ]
    return [a2] + arc + [b2]


def perpendicular(v: Sequence[float]) -> Vec:
    """A unit vector perpendicular to ``v`` (prefers world +Z, else +X)."""
    for ref in ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0)):
        w = sub(ref, mul(v, dot(ref, v) / max(dot(v, v), 1e-12)))
        if norm(w) > 1e-3:
            return unit(w)
    return (0.0, 1.0, 0.0)


__all__ = [
    "Bend",
    "Path",
    "fillet",
    "hard_bends",
    "loop_arc",
    "loop_point",
    "loop_points",
    "spine_points",
    "perpendicular",
    "polyline_length",
    "rotate_onto",
]
