"""The style (manufacturing strategy) contract.

A style turns a :class:`~cadbuildr.electronics.enclosures.fit.Fit` into shell parts. It
works in the enclosure frame (every shell part is modelled in place, so the
interfaces that join them coincide) and returns a :class:`Shell`:

* ``base`` — grounded by the style;
* ``seats`` — per content index, the ``PlaneFace`` the content's ``bottom``
  connects to;
* ``boss_tops`` — per mount key, the ``NutSeat`` a content mounting hole
  loop-checks against (a printed boss, a spacer top...);
* ``openings`` — per opening key, the ``PanelCutout`` / ``PanelWindow`` the
  content port / feature loop-checks against;
* ``parts`` — everything else the style added (lids, panels, screws...).

The enclosure assembly places the contents and runs the loop checks, so a
style never reads content geometry beyond what the fit hands it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ..contents import ContentInfo, _is_board
from ..fit import Fit, OpeningAt, Placed

Box2 = Tuple[float, float, float, float]

SCREW_LENGTHS = (4, 5, 6, 8, 10, 12, 16, 20, 25, 30)
# Gap kept around a cable gland's hex (across corners) on its wall, so a
# spanner fits on the flange and on the lock nut inside: neighbouring glands
# sit at least 2 x this apart, hex corner to hex corner.
GLAND_WRENCH_CLEARANCE = 3.0


def screw_length(grip: float, engage: float = 4.0) -> float:
    """The shortest stock screw length covering ``grip`` + ``engage``."""
    need = grip + engage
    for n in SCREW_LENGTHS:
        if n >= need - 1e-6:
            return float(n)
    return float(SCREW_LENGTHS[-1])


def din912(size: str, length: float) -> Any:
    from cadbuildr.stdlib.fasteners.screws_and_bolts.din912_part import DIN912Screw

    return DIN912Screw(size=size, length=length, with_thread=False)


@dataclass
class Shell:
    base: Any
    seats: Dict[int, Any] = field(default_factory=dict)
    boss_tops: Dict[str, Any] = field(default_factory=dict)
    openings: Dict[str, Any] = field(default_factory=dict)
    parts: Dict[str, Any] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)


def outline_of(info: ContentInfo) -> Box2:
    """The item's resting outline (board edges for a PCB, else its extents)."""
    c = info.component
    if _is_board(c):
        w, h = float(c.width) / 2.0, float(c.height) / 2.0
        return (-w, -h, w, h)
    return (info.lo[0], info.lo[1], info.hi[0], info.hi[1])


def placed_outline(p: Placed) -> Box2:
    x0, y0, x1, y1 = outline_of(p.info)
    pts = np.array([p.point((x, y, 0.0)) for x in (x0, x1) for y in (y0, y1)])
    return (pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max())


def seat_pose(p: Placed, fit: Fit) -> Tuple[List[float], List[float]]:
    """Position and x axis (enclosure frame) of the seat anchor content ``p``
    lands on (face to face with its ``bottom``)."""
    from cadbuildr.foundation.compute_functions import tf_in_component
    from cadbuildr.foundation.math_utils import quaternion_rotate_vector

    t, q = tf_in_component(p.info.seat_node.anchor.frame, p.info.component)
    pos = p.point(t)
    x = p.vector(quaternion_rotate_vector(q, [1.0, 0.0, 0.0]))
    return [float(pos[0]), float(pos[1]), float(fit.seat_z)], [float(v) for v in x]


def add_seats(shell: Shell, part: Any, fit: Fit) -> None:
    from cadbuildr.foundation import make_anchor
    from cadbuildr.foundation.interfaces import PlaneFace

    for p in fit.placed:
        pos, x = seat_pose(p, fit)
        a = part.add_anchor(
            make_anchor(f"seat_{p.tag}", pos, z_axis=(0.0, 0.0, 1.0), x_axis=x)
        )
        shell.seats[p.index] = part.add_interface(PlaneFace(name=f"seat_{p.tag}"), a)


def local_box(
    o: OpeningAt,
    wall_centre: Sequence[float],
    u: np.ndarray,
    v: np.ndarray,
    margin: float,
) -> Box2:
    """An opening's box in a wall's (u, v) coordinates."""
    d = np.asarray(o.position) - np.asarray(wall_centre)
    cu, cv = float(d @ u), float(d @ v)
    hw = o.opening.width / 2.0 + margin
    hh = o.opening.height / 2.0 + margin
    xa = abs(float(np.asarray(o.x_axis) @ u))
    if xa < 0.5:  # opening turned 90 deg in this wall
        hw, hh = hh, hw
    return (cu - hw, cv - hh, cu + hw, cv + hh)


def _wall_items(fit: Fit) -> List[Dict[str, Any]]:
    """Glands and panel-mount parts of the fit, as uniform wall items."""
    from ..errors import FitError
    from ..hardware import DEGASSING_VENTS, GLANDS, gland_spec, membrane_vent_spec
    from ..panel_parts import PANEL_PARTS

    items = []
    for i, spec in enumerate(getattr(fit, "glands", None) or [], start=1):
        wall, thread = (
            (spec[0], spec[1]) if isinstance(spec, (tuple, list)) else ("auto", spec)
        )
        if thread not in GLANDS:
            raise FitError(f"Unknown gland {thread!r}; pick one of {list(GLANDS)}")
        g = gland_spec(thread, need=("hole", "af", "cap"))
        items.append(
            dict(
                wall=wall,
                kind=thread,
                what=f"{thread} gland",
                key=f"gland_hole_{i}",
                anchor=f"gland_{i}",
                group="glands",
                cut=("round", g["hole"], g["hole"]),
                half=max(g["cap"], g["af"] * 2.0 / 3.0**0.5) / 2.0
                + GLAND_WRENCH_CLEARANCE,
                need=g["cap"] + 1.0,
                depth=0.0,
            )
        )
    for i, spec in enumerate(getattr(fit, "membrane_vents", None) or [], start=1):
        wall, size = (
            (spec[0], spec[1]) if isinstance(spec, (tuple, list)) else ("auto", spec)
        )
        v = membrane_vent_spec(size)
        body = max(v["envelope"][1] if v["envelope"] else 0.0, v["sw"] * 2.0 / 3.0**0.5)
        items.append(
            dict(
                wall=wall,
                kind=size,
                what=f"{size} membrane vent",
                key=f"vent_hole_{i}",
                anchor=f"vent_{i}",
                group="membrane_vents",
                cut=("round", v["hole"], v["hole"]),
                half=body / 2.0 + GLAND_WRENCH_CLEARANCE,
                need=body + 1.0,
                depth=0.0,
            )
        )
    for i, spec in enumerate(getattr(fit, "degassing_vents", None) or [], start=1):
        from cadbuildr.electronics.batteries.errors import UnknownValueError

        wall, model, hole = (list(spec) + [None, None])[:3]
        if model not in DEGASSING_VENTS:
            raise FitError(
                f"Unknown degassing vent {model!r}; pick one of {list(DEGASSING_VENTS)}"
            )
        if hole is None:
            raise UnknownValueError(
                f"{model}: no wall-hole size is public; pass it from the "
                f"vent datasheet: degassing_vent=({wall!r}, {model!r}, <hole mm>)"
            )
        items.append(
            dict(
                wall=wall,
                kind=f"degassing:{model}",
                what=f"{model} degassing vent",
                key=f"degassing_hole_{i}",
                anchor=f"degassing_{i}",
                group="degassing_vents",
                cut=("round", float(hole), float(hole)),
                half=float(hole) / 2.0 + GLAND_WRENCH_CLEARANCE,
                need=float(hole) + 1.0,
                depth=0.0,
            )
        )
    for i, spec in enumerate(getattr(fit, "panel_parts", None) or [], start=1):
        wall, kind = spec if isinstance(spec, (tuple, list)) else ("auto", spec)
        if kind not in PANEL_PARTS:
            raise FitError(
                f"Unknown panel part {kind!r}; pick one of {list(PANEL_PARTS)}"
            )
        p = PANEL_PARTS[kind]
        bw, bh, _ = p["bezel"]
        items.append(
            dict(
                wall=wall,
                kind=kind,
                what=kind,
                key=f"panel_hole_{i}",
                anchor=f"panel_{i}",
                group="panel_parts",
                cut=p["cut"],
                half=bw / 2.0 + 1.5,
                need=bh + 1.0,
                depth=p["body"][2],
                screws=p.get("screws"),
            )
        )
    return items


def gland_holes(
    part: Any,
    shell: Shell,
    fit: Fit,
    t: float,
    z_band: Tuple[float, float],
    *,
    walls: Sequence[str] = ("+x", "-x", "+y", "-y"),
    outer: Optional[Dict[str, float]] = None,
) -> None:
    """Cut the wall holes for ``fit.glands`` (``(wall, thread)``) and
    ``fit.panel_parts`` (``(wall, kind)``): wall ``auto`` = the allowed wall
    with the fewest openings; each item is centred on its wall and clear of
    its openings and of the items placed before it. ``part`` is the wall
    part, or ``{wall: part}`` when each wall is its own plate. The hole
    interfaces land in ``shell.parts['gland_hole_<i>']`` /
    ``shell.parts['panel_hole_<i>']`` (the enclosure adds the parts)."""
    from cadbuildr.foundation import Circle, Extrusion, Point, make_anchor

    from ..errors import FitError
    from ..features import plane, rrect
    from ..interfaces import GlandHole, VentHole
    from ..panel_parts import PanelMountHole, cutout_shape

    walls = [w for w in walls if not isinstance(part, dict) or w in part]
    placed: Dict[str, List[Tuple[float, float]]] = {}
    for item in _wall_items(fit):
        wall = item["wall"]
        if wall == "auto":
            wall = min(
                walls,
                key=lambda w: (len(fit.on(w)) + len(placed.get(w, [])), walls.index(w)),
            )
        if wall not in walls:
            raise FitError(f"{item['what']}: wall must be one of {walls}, got {wall!r}")
        z0, z1 = z_band
        if z1 - z0 < item["need"]:
            raise FitError(
                f"{item['what']} needs {item['need']:.1f} mm of wall height, "
                f"the {wall} wall has {z1 - z0:.1f} mm"
            )
        ax = 0 if wall[-1] == "x" else 1
        sign = 1.0 if wall[0] == "+" else -1.0
        if item["depth"] and item["depth"] > fit.inner[ax] - 2.0:
            raise FitError(
                f"{item['what']} is {item['depth']} mm deep, the cavity only {fit.inner[ax]:.1f} mm"
            )
        span = fit.inner[1 - ax]
        taken = list(placed.get(wall, []))
        for o in fit.on(wall):
            c = float(o.position[1 - ax])
            r = max(o.opening.width, o.opening.height) / 2.0
            taken.append((c - r, c + r))
        r = item["half"]
        u = None
        for cand in [0.0] + [s * k * 2.0 for k in range(1, 120) for s in (1, -1)]:
            if abs(cand) + r > span / 2.0:
                continue
            if all(cand + r < a or cand - r > b for a, b in taken):
                u = cand
                break
        if u is None:
            raise FitError(f"no room for a {item['what']} on the {wall} wall")
        placed.setdefault(wall, []).append((u - r, u + r))
        pos = [0.0, 0.0, (z0 + z1) / 2.0]
        pos[ax] = outer[wall] if outer else sign * (fit.inner[ax] / 2.0 + t)
        pos[1 - ax] = u
        n = [0.0, 0.0, 0.0]
        n[ax] = sign
        x_axis = [0.0, 0.0, 0.0]
        x_axis[1 - ax] = 1.0
        target = part[wall] if isinstance(part, dict) else part
        s = plane(target, pos, n, x_axis)
        cut = cutout_shape(s, item["cut"])
        target.add_operation(Extrusion(cut, 0.5, -(t + 0.5), cut=True))
        if item.get("screws"):  # flange screw holes either side (panel USB-C)
            pitch, size = item["screws"]
            d = float(size.lstrip("M")) + 0.4
            holes = [Circle(Point(s, sx * pitch / 2.0, 0.0), d / 2.0) for sx in (-1, 1)]
            target.add_operation(Extrusion(holes, 0.5, -(t + 0.5), cut=True))
        a = target.add_anchor(make_anchor(item["anchor"], pos, z_axis=n, x_axis=x_axis))
        if item["group"] == "glands":
            spec = GlandHole(thread=item["kind"], wall=t)
        elif item["group"] in ("membrane_vents", "degassing_vents"):
            spec = VentHole(size=item["kind"], wall=t)
        else:
            spec = PanelMountHole(kind=item["kind"], wall=t)
        shell.parts[item["key"]] = target.add_interface(spec, a, group=item["group"])


def edge_supports(
    part: Any, shell: Shell, fit: Fit, z_floor: float, sheet: float
) -> List[Tuple[Any, Any]]:
    """Snap-in PCB edge supports at the four corners of every content outline
    without mounting holes (metal / laser-cut floors cannot grow posts):
    a 4 mm hole + ``SupportHole`` in ``part`` per support. Returns
    ``[(support, hole)]`` to connect once ``part`` is placed."""
    from cadbuildr.foundation import make_anchor

    from ..features import cylinders
    from ..hardware import PCBEdgeSupport, SupportHole

    out = []
    mounted = {m.placed.index for m in fit.mounts}
    height = fit.seat_z - z_floor
    for p in fit.placed:
        if p.index in mounted:
            continue
        x0, y0, x1, y1 = placed_outline(p)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        for k, (x, y) in enumerate(((x0, y0), (x1, y0), (x1, y1), (x0, y1)), start=1):
            d = np.array([cx - x, cy - y])
            d = d / np.linalg.norm(d)
            px, py = x - d[0] * 1.5, y - d[1] * 1.5  # column 1.5 mm outside the corner
            cylinders(
                part, [(px, py)], 2.0, z_floor - sheet - 0.01, z_floor + 0.01, cut=True
            )
            a = part.add_anchor(
                make_anchor(
                    f"support_{p.tag}_{k}",
                    (float(px), float(py), z_floor),
                    z_axis=(0.0, 0.0, 1.0),
                    x_axis=(float(d[0]), float(d[1]), 0.0),
                )
            )
            hole = part.add_interface(SupportHole(d=4.0), a, group="supports")
            sup = PCBEdgeSupport(height=round(height, 3), sheet=round(sheet, 3))
            shell.parts[f"support_{p.tag}_{k}"] = sup
            out.append((sup, hole))
    return out


class Style:
    """Base manufacturing strategy."""

    name: str = "style"
    #: default floor thickness the fit is computed with
    floor: float = 2.0

    def prepare(self, fit: Fit) -> Fit:
        return fit

    def build(self, enclosure: Any, fit: Fit) -> Shell:  # pragma: no cover - abstract
        raise NotImplementedError

    def fit_options(self) -> Dict[str, Any]:
        """Overrides for :func:`compute_fit` (floor thickness, rotation...)."""
        return {"floor": self.floor}

    def rotations(self, infos: Sequence[ContentInfo]) -> Optional[List[float]]:
        return None


__all__ = [
    "Shell",
    "Style",
    "add_seats",
    "din912",
    "gland_holes",
    "edge_supports",
    "local_box",
    "outline_of",
    "placed_outline",
    "screw_length",
    "seat_pose",
]
