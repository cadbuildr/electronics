"""Where each wire of a cable runs.

A cable sold as separate wires (a servo lead, a red/black pair) is drawn
wire by wire: side by side (``flat``) or round each other (``twist``), and
fanned out to the pin pitch at each plug. The wires follow the cable's
centre line in a frame that does not spin on its own; the turn needed to
land on the second plug is spread over the length.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from .route import Vec, add, cross, dist, dot, mul, norm, perpendicular, sub, unit

#: length over which wires close up from the pin pitch to lying together, mm
FAN = 9.0


def lay_offsets(lay: str, ods: Sequence[float]) -> List[Tuple[float, float]]:
    """Rest place of each wire in the cable's cross-section (width, height)."""
    n = len(ods)
    if n == 1:
        return [(0.0, 0.0)]
    if lay == "flat":
        total, x, out = sum(ods), 0.0, []
        for d in ods:
            out.append((x + d / 2.0 - total / 2.0, 0.0))
            x += d
        return out
    r = max(ods) / 2.0 / math.sin(math.pi / n)
    return [
        (r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n))
        for k in range(n)
    ]


def frames(pts: Sequence[Vec], x0: Optional[Vec], x1: Optional[Vec]) -> List[Vec]:
    """The width direction at each point: starts on ``x0``, ends on ``x1``."""
    tan = [
        unit(sub(pts[min(i + 1, len(pts) - 1)], pts[max(i - 1, 0)]))
        for i in range(len(pts))
    ]

    def flat(v: Vec, t: Vec) -> Vec:
        w = sub(v, mul(t, dot(v, t)))
        return unit(w) if norm(w) > 1e-6 else perpendicular(t)

    u = flat(x0, tan[0]) if x0 is not None else perpendicular(tan[0])
    us = []
    for t in tan:
        u = flat(u, t)
        us.append(u)
    if x1 is None:
        return us
    want = flat(x1, tan[-1])
    turn = math.atan2(dot(cross(us[-1], want), tan[-1]), dot(us[-1], want))
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + dist(a, b))
    out = []
    for u, t, d in zip(us, tan, s):
        f = turn * d / max(s[-1], 1e-9)
        out.append(add(mul(u, math.cos(f)), mul(cross(t, u), math.sin(f))))
    return out


def even(pts: Sequence[Vec], step: float) -> List[Vec]:
    """``pts`` with no gap longer than ``step``."""
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(int(math.ceil(dist(a, b) / step)), 1)
        out += [add(a, mul(sub(b, a), k / n)) for k in range(1, n)] + [b]
    return out


def strand_points(
    pts: Sequence[Vec],
    offsets: Sequence[Tuple[float, float]],
    *,
    x0: Optional[Vec] = None,
    x1: Optional[Vec] = None,
    pitch0: float = 0.0,
    pitch1: float = 0.0,
    twist: float = 0.0,
    land0: Optional[Sequence[Vec]] = None,
    land1: Optional[Sequence[Vec]] = None,
) -> List[List[Vec]]:
    """One centre line per wire. ``pitch0`` / ``pitch1``: pin pitch at the
    plugs (0 = no plug there). ``twist``: length of one turn, mm (0 = none).
    ``land0`` / ``land1``: where each wire lands, from the end of the route,
    when its pins are not in one row."""
    us = frames(pts, x0, x1)
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + dist(a, b))
    n = len(offsets)
    out: List[List[Vec]] = [[] for _ in offsets]
    for i, p in enumerate(pts):
        t = unit(sub(pts[min(i + 1, len(pts) - 1)], pts[max(i - 1, 0)]))
        u = us[i]
        v = cross(t, u)
        f = 2 * math.pi * s[i] / twist if twist else 0.0
        c, d = math.cos(f), math.sin(f)
        for k, (x, y) in enumerate(offsets):
            x, y = x * c - y * d, x * d + y * c
            for near, pitch in ((s[i], pitch0), (s[-1] - s[i], pitch1)):
                if pitch and near < FAN:
                    h = near / FAN
                    h = h * h * (3 - 2 * h)
                    x = (k - (n - 1) / 2.0) * pitch * (1 - h) + x * h
                    y *= h
            q = add(add(p, mul(u, x)), mul(v, y))
            out[k].append(q)
    for land, back in ((land0, False), (land1, True)):
        if land:
            out = [_fan(w, pts, off, back) for w, off in zip(out, land)]
    return out


def _fan(wire: List[Vec], pts: Sequence[Vec], land: Vec, back: bool) -> List[Vec]:
    """``wire`` with its end moved ``land`` away from the end of the route: one
    smooth curve from its own contact, along the way the route leaves, to
    where the wire has joined the others."""
    if back:
        wire, pts = wire[::-1], pts[::-1]
    p = add(pts[0], land)
    total = sum(dist(a, b) for a, b in zip(wire, wire[1:]))
    want = min(FAN + 2.5 * norm(land), 0.95 * total)
    if len(wire) < 8:
        return [p, *wire[1:]]
    m, s = 1, dist(wire[0], wire[1])
    while m < len(wire) - 2 and (s < want or m < 6):
        s += dist(wire[m], wire[m + 1])
        m += 1
    q = wire[m]
    d0, d1 = unit(sub(pts[1], pts[0])), unit(sub(wire[m + 1], wire[m - 1]))
    k = max(
        dist(p, q), 1.6 * FAN
    )  # round, even where the contact is right above the bundle
    curve = []
    for i in range(m):  # as many points as it replaces: callers cut by index
        t = i / m
        h = (
            2 * t**3 - 3 * t**2 + 1,
            t**3 - 2 * t**2 + t,
            3 * t**2 - 2 * t**3,
            t**3 - t**2,
        )
        at = add(
            add(mul(p, h[0]), mul(d0, h[1] * k)), add(mul(q, h[2]), mul(d1, h[3] * k))
        )
        curve.append(at)
    out = curve + wire[m:]
    return out[::-1] if back else out


__all__ = ["FAN", "even", "frames", "lay_offsets", "strand_points"]
