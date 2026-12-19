"""Fitting a cavity around the contents.

The enclosure frame: origin at the centre of the outer floor face, +Z up,
the cavity centred on the Z axis. Contents are laid out side by side
(``arrange="row"`` along X, ``"column"`` along Y), each optionally turned by a
multiple of 90 deg about Z, and rest on seat planes at ``seat_z`` (floor +
standoff). Everything a style needs is precomputed here in enclosure
coordinates: content poses, mounting points, openings and the wall /
lid each opening goes through.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, List, Optional, Sequence, Tuple

import numpy as np

from .contents import ContentInfo, Mount, Opening, facing, read_content
from .errors import ContentsError, FitError

Vec3 = Tuple[float, float, float]

# Where an opening goes: a side wall (axis, sign), the lid (+Z) or the floor (-Z).
WALLS = {
    (0, 1.0): "+x",
    (0, -1.0): "-x",
    (1, 1.0): "+y",
    (1, -1.0): "-y",
    (2, 1.0): "top",
    (2, -1.0): "bottom",
}


def _rot(deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


@dataclass
class Placed:
    """One content item placed in the enclosure frame."""

    index: int
    info: ContentInfo
    rotation: float  # deg about Z
    offset: np.ndarray  # content origin in the enclosure frame

    def point(self, p: Sequence[float]) -> np.ndarray:
        return _rot(self.rotation) @ np.asarray(p, dtype=float) + self.offset

    def vector(self, v: Sequence[float]) -> np.ndarray:
        return _rot(self.rotation) @ np.asarray(v, dtype=float)

    @property
    def lo_hi(self) -> Tuple[np.ndarray, np.ndarray]:
        lo, hi = self.info.lo, self.info.hi
        corners = np.array(
            [
                [x, y, z]
                for x in (lo[0], hi[0])
                for y in (lo[1], hi[1])
                for z in (lo[2], hi[2])
            ]
        )
        pts = np.array([self.point(c) for c in corners])
        return pts.min(axis=0), pts.max(axis=0)

    @property
    def tag(self) -> str:
        return f"c{self.index}"


@dataclass
class MountAt:
    placed: Placed
    mount: Mount
    position: np.ndarray  # on the seat plane, enclosure frame

    @property
    def key(self) -> str:
        return f"{self.placed.tag}_{self.mount.name}"


@dataclass
class OpeningAt:
    placed: Placed
    opening: Opening
    position: np.ndarray
    normal: np.ndarray
    x_axis: np.ndarray
    wall: str  # "+x" | "-x" | "+y" | "-y" | "top" | "bottom"

    @property
    def key(self) -> str:
        return f"{self.placed.tag}_{self.opening.name}"

    @property
    def axis(self) -> int:
        return {"x": 0, "y": 1}.get(self.wall[-1], 2)

    @property
    def sign(self) -> float:
        return -1.0 if self.wall in ("-x", "-y", "bottom") else 1.0


@dataclass
class Fit:
    """The cavity and everything placed in it (enclosure frame, mm)."""

    placed: List[Placed]
    inner: Tuple[float, float]  # cavity X, Y
    inner_h: float  # floor top to ceiling
    floor: float
    standoff: float
    clearance: float
    mounts: List[MountAt] = field(default_factory=list)
    openings: List[OpeningAt] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)  # openings no wall reaches
    glands: List[Any] = field(default_factory=list)  # [(wall, thread)]
    panel_parts: List[Any] = field(default_factory=list)  # [(wall, kind)]

    @property
    def seat_z(self) -> float:
        return self.floor + self.standoff

    @property
    def ceiling(self) -> float:
        return self.floor + self.inner_h

    def on(self, wall: str) -> List[OpeningAt]:
        return [o for o in self.openings if o.wall == wall]

    def footprints(self) -> List[Tuple[np.ndarray, np.ndarray]]:
        return [p.lo_hi for p in self.placed]


def compute_fit(
    contents: Sequence[Any],
    *,
    clearance: float = 1.0,
    floor: float = 2.0,
    standoff: float = 4.0,
    headroom: float = 3.0,
    gap: float = 4.0,
    arrange: str = "row",
    rotate: Optional[Sequence[float]] = None,
    min_inner: Optional[Sequence[float]] = None,
    reach: float = 8.0,
    align: str = "centre",
    columns: Optional[int] = None,
) -> Fit:
    """Lay ``contents`` out and size the cavity around them.

    Args:
        contents: Parts / Assemblies (ready boards, battery holders...).
        clearance: gap between the contents' extents and the inner walls.
        floor: floor thickness.
        standoff: seat height above the floor (raised to clear leads under a board).
        headroom: gap above the tallest item.
        gap: spacing between items.
        arrange: ``row`` (along X), ``column`` (along Y) or ``grid``
            (rows of ``columns`` items along X, rows stacked along Y).
        rotate: per-item turn about Z, multiples of 90 deg.
        min_inner: minimum cavity (x, y, h).
        reach: how far from a wall an opening may sit and still get a cutout.
        align: across the arrange axis, ``centre`` the items or push them to the
            ``front`` (-Y for a row, -X for a column) so their ports reach that wall.
        columns: items per row for ``arrange="grid"`` (default: ceil(sqrt(n))).
    """
    items = [c for c in (contents or []) if c is not None]
    if arrange not in ("row", "column", "grid"):
        raise FitError(f"arrange must be 'row', 'column' or 'grid', got {arrange!r}")
    rotate = list(rotate or [])
    rotate += [0.0] * (len(items) - len(rotate))
    for r in rotate:
        if abs(r / 90.0 - round(r / 90.0)) > 1e-6:
            raise FitError(f"content rotation must be a multiple of 90 deg, got {r}")
    infos = [read_content(c) for c in items]
    below = max([i.below for i in infos], default=0.0)
    standoff = max(float(standoff), below + 1.0) if infos else float(standoff)
    seat_z = floor + standoff

    # Footprints after rotation, then the layout along the arrange axis.
    placed: List[Placed] = []
    sizes = []
    for i, (info, r) in enumerate(zip(infos, rotate)):
        p = Placed(i, info, float(r), np.zeros(3))
        lo, hi = p.lo_hi
        sizes.append((lo, hi))
    if arrange == "grid":
        n = len(sizes)
        cols = int(columns) if columns else max(1, math.ceil(math.sqrt(n)))
        if cols < 1:
            raise FitError(f"columns must be >= 1, got {columns}")
        cell_x = max([hi[0] - lo[0] for lo, hi in sizes], default=0.0)
        cell_y = max([hi[1] - lo[1] for lo, hi in sizes], default=0.0)
        nrows = math.ceil(n / cols) if n else 0
        ncols = min(cols, n)
        for i, (info, r) in enumerate(zip(infos, rotate)):
            lo, hi = sizes[i]
            row, col = divmod(i, cols)
            cx = (col - (ncols - 1) / 2.0) * (cell_x + gap)
            cy = ((nrows - 1) / 2.0 - row) * (cell_y + gap)
            target = np.array(
                [cx - (lo[0] + hi[0]) / 2.0, cy - (lo[1] + hi[1]) / 2.0, seat_z - info.seat_z]
            )
            placed.append(Placed(i, info, float(r), target))
    axis = 0 if arrange == "row" else 1
    total = sum(hi[axis] - lo[axis] for lo, hi in sizes) + gap * max(0, len(sizes) - 1)
    cursor = -total / 2.0
    for i, (info, r) in enumerate(zip(infos, rotate) if arrange != "grid" else []):
        lo, hi = sizes[i]
        target = np.zeros(3)
        target[axis] = cursor - lo[axis]
        other = 1 - axis
        if align == "front":
            front = -max(h_[other] - l_[other] for l_, h_ in sizes) / 2.0
            target[other] = front - lo[other]
        elif align == "centre":
            target[other] = -(lo[other] + hi[other]) / 2.0
        else:
            raise FitError(f"align must be 'centre' or 'front', got {align!r}")
        target[2] = seat_z - info.seat_z
        placed.append(Placed(i, info, float(r), target))
        cursor += hi[axis] - lo[axis] + gap

    if placed:
        los = np.array([p.lo_hi[0] for p in placed])
        his = np.array([p.lo_hi[1] for p in placed])
        span = np.maximum(np.abs(los.min(axis=0)), np.abs(his.max(axis=0)))
        inner_x, inner_y = 2.0 * span[0] + 2 * clearance, 2.0 * span[1] + 2 * clearance
        top = float(his[:, 2].max())
    else:
        inner_x = inner_y = 0.0
        top = seat_z
    inner_h = top + headroom - floor
    if min_inner is not None:
        mi = list(min_inner) + [0.0] * (3 - len(min_inner))
        inner_x, inner_y, inner_h = (
            max(inner_x, mi[0]),
            max(inner_y, mi[1]),
            max(inner_h, mi[2]),
        )
    if inner_x <= 0 or inner_y <= 0 or inner_h <= 0:
        raise FitError(
            "an enclosure needs contents or a minimum cavity (min_inner=(x, y, h))"
        )

    fit = Fit(
        placed,
        (float(inner_x), float(inner_y)),
        float(inner_h),
        float(floor),
        float(standoff),
        float(clearance),
    )
    for p in placed:
        for m in p.info.mounts:
            fit.mounts.append(MountAt(p, m, p.point((m.x, m.y, p.info.seat_z))))
        for o in p.info.openings:
            pos, n, x = p.point(o.position), p.vector(o.normal), p.vector(o.x_axis)
            side = facing(n)
            if side is None:
                fit.skipped.append(f"{p.info.label}.{o.name}: not facing a wall")
                continue
            wall = WALLS[side]
            ax, sign = side
            half = {0: inner_x / 2.0, 1: inner_y / 2.0, 2: None}[ax]
            if half is not None and sign * (sign * half - pos[ax]) > reach:
                fit.skipped.append(
                    f"{p.info.label}.{o.name}: {sign * (sign * half - pos[ax]):.1f} mm from the {wall} wall (reach {reach})"
                )
                continue
            fit.openings.append(OpeningAt(p, o, pos, n, x, wall))
    return fit


def corner_keepout(fit: Fit, radius: float, inset: float) -> Fit:
    """Grow the cavity until circles of ``radius`` in the four inner corners
    (centres ``inset`` from both walls) clear every content footprint."""
    feet = fit.footprints()

    def clashes(inner: Tuple[float, float]) -> float:
        hx, hy = inner[0] / 2.0, inner[1] / 2.0
        worst = 0.0
        for lo, hi in feet:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    cx, cy = sx * (hx - inset), sy * (hy - inset)
                    dx = max(lo[0] - cx, 0.0, cx - hi[0])
                    dy = max(lo[1] - cy, 0.0, cy - hi[1])
                    worst = max(worst, radius + 0.3 - math.hypot(dx, dy))
        return worst

    for _ in range(80):
        if clashes(fit.inner) <= 0.0:
            return fit
        # grow the axis that helps most (1 mm per side and step)
        options = [
            (fit.inner[0] + 2.0, fit.inner[1]),
            (fit.inner[0], fit.inner[1] + 2.0),
        ]
        fit.inner = min(options, key=lambda o: (clashes(o), o[0] * o[1]))
    raise FitError("could not clear the corner pillars around the contents")


__all__ = [
    "Fit",
    "MountAt",
    "OpeningAt",
    "Placed",
    "WALLS",
    "compute_fit",
    "corner_keepout",
    "ContentsError",
]
