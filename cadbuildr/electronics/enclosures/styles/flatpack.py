"""Laser-cut flat-pack box: six flat plates (plywood / acrylic / MDF) joined
by tabs and slots — the four walls carry tabs into slots in the bottom and
top plates, the ±X walls also into slots in the ±Y walls.

Every plate is a single extrusion of a 2D outline, so it cuts from sheet
stock; plates are modelled in place and joined face to face.

"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

import numpy as np

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace

from ..errors import FitError
from ..features import box, clearance_hole, cut_opening, vent_cut
from ..fit import Fit
from ..hardware import SPACERS, Spacer
from .base import Shell, Style, add_seats, edge_supports, gland_holes
from .printed import cut_side_openings

PLY = "#d8b98a"


def _tabs(length: float, width: float, n: int) -> List[float]:
    """Centres of ``n`` tabs of ``width`` spread over ``length``."""
    if n < 1 or length < width * 2:
        return []
    pitch = length / n
    return [-length / 2.0 + pitch * (i + 0.5) for i in range(n)]


@dataclass
class FlatPackBox(Style):
    """Laser-cut six-panel box with tab-and-slot joints.

    Args:
        wall: sheet thickness (all six plates).
        floor: (same as ``wall``; kept for the fit).
        tab: tab width.
        kerf: laser kerf; slots are drawn ``kerf`` smaller (kerf / 2 a side) so the
            cut slot comes out at nominal size (outlines are not offset).
        fit: extra slot width across the sheet thickness (plywood is +-0.2-0.3 mm).
        vents: top-plate vent pattern.
        port_margin: extra opening around each connector, per side.
    """

    wall: float = 3.0
    floor: float = 3.0
    tab: float = 10.0
    kerf: float = 0.0
    fit: float = 0.3
    vents: str = "none"
    port_margin: float = 0.5
    name: str = "flatpack"

    def __post_init__(self) -> None:
        if not 1.5 <= self.wall <= 10.0:
            raise FitError(f"sheet thickness {self.wall} mm outside 1.5 - 10 mm")
        self.floor = self.wall

    def fit_options(self):
        return {"floor": self.wall}

    def build(self, enclosure: Any, fit: Fit) -> Shell:
        t = float(self.wall)
        W, D = fit.inner
        H = fit.ceiling  # top plate underside
        tab = float(self.tab)
        nx = max(1, int(W // (tab * 3)))
        ny = max(1, int(D // (tab * 3)))
        nz = max(1, int((H - t) // (tab * 3)))
        xs, ys, zs = _tabs(W, tab, nx), _tabs(D, tab, ny), _tabs(H - t, tab, nz)
        zmid = (t + H) / 2.0

        plates: Dict[str, Any] = {}

        def plate(name: str) -> Any:
            p = Part()
            p.name.value = name  # type: ignore[attr-defined]
            plates[name] = p
            return p

        bottom = plate("bottom")
        box(bottom, (-W / 2 - t, -D / 2 - t, 0.0), (W / 2 + t, D / 2 + t, t))
        top = plate("top")
        box(top, (-W / 2 - t, -D / 2 - t, H), (W / 2 + t, D / 2 + t, H + t))
        walls = {}
        for s, tag in ((1, "+y"), (-1, "-y")):  # full-width Y walls
            p = plate(f"wall{tag}")
            y0, y1 = sorted((s * D / 2, s * (D / 2 + t)))
            box(p, (-W / 2 - t, y0, t), (W / 2 + t, y1, H))
            for x in xs:  # tabs into bottom / top
                for z0, z1, other in ((0.0, t, bottom), (H, H + t, top)):
                    lo, hi = (x - tab / 2, y0, z0), (x + tab / 2, y1, z1)
                    box(p, lo, hi)
                    k, f = self.kerf / 2.0, self.fit / 2.0
                    box(
                        other,
                        (lo[0] + k, lo[1] - f + k, lo[2] - 0.01),
                        (hi[0] - k, hi[1] + f - k, hi[2] + 0.01),
                        cut=True,
                    )
            walls[tag] = (p, (0.0, s * (D / 2 + t / 2.0)))
        for s, tag in ((1, "+x"), (-1, "-x")):  # X walls between the Y walls
            p = plate(f"wall{tag}")
            x0, x1 = sorted((s * W / 2, s * (W / 2 + t)))
            box(p, (x0, -D / 2, t), (x1, D / 2, H))
            for y in ys:
                for z0, z1, other in ((0.0, t, bottom), (H, H + t, top)):
                    lo, hi = (x0, y - tab / 2, z0), (x1, y + tab / 2, z1)
                    box(p, lo, hi)
                    k, f = self.kerf / 2.0, self.fit / 2.0
                    box(
                        other,
                        (lo[0] - f + k, lo[1] + k, lo[2] - 0.01),
                        (hi[0] + f - k, hi[1] - k, hi[2] + 0.01),
                        cut=True,
                    )
            for z in zs:  # side tabs into the Y walls
                for sy in (1, -1):
                    yy0, yy1 = sorted((sy * D / 2, sy * (D / 2 + t)))
                    z_lo = max(zmid + z - tab / 2, t + 1.0)
                    z_hi = min(zmid + z + tab / 2, H - 1.0)
                    lo, hi = (x0, yy0, z_lo), (x1, yy1, z_hi)
                    box(p, lo, hi)
                    k, f = self.kerf / 2.0, self.fit / 2.0
                    box(
                        plates[f"wall{'+y' if sy > 0 else '-y'}"],
                        (lo[0] - f + k, lo[1] - 0.01, lo[2] + k),
                        (hi[0] + f - k, hi[1] + 0.01, hi[2] - k),
                        cut=True,
                    )
            walls[tag] = (p, (s * (W / 2 + t / 2.0), 0.0))

        shell = Shell(bottom)
        shell.outer = (W + 2 * t, D + 2 * t, H + t)  # type: ignore[attr-defined]
        add_seats(shell, bottom, fit)
        spacers = {}
        for m in fit.mounts:
            size = m.mount.size if m.mount.size in SPACERS else "M3"
            x, y = float(m.position[0]), float(m.position[1])
            hole, _ = clearance_hole(
                bottom, f"floor_{m.key}", x, y, size, 0.0, t, group="floor", under=False
            )
            spacers[m.key] = (
                Spacer(size=size, length=round(fit.seat_z - t, 3), material="nylon"),
                hole,
            )
        supports = edge_supports(bottom, shell, fit, t, t)
        # openings: each wall plate cuts its own
        for tag, (p, _) in walls.items():
            outer = {
                tag: (1 if tag[0] == "+" else -1)
                * (fit.inner[0 if tag[-1] == "x" else 1] / 2.0 + t)
            }
            cut_side_openings(
                p, shell, fit, t, walls=(tag,), margin=self.port_margin, outer=outer
            )
        gland_holes({tag: p for tag, (p, _) in walls.items()}, shell, fit, t, (t, H))
        for o in fit.on("top"):
            c = np.array([o.position[0], o.position[1], H + t])
            shell.openings[o.key] = cut_opening(
                top,
                f"window_{o.key}",
                c,
                (0, 0, 1),
                o.x_axis,
                o.opening.width,
                o.opening.height,
                t,
                kind=o.opening.kind,
                margin=0.0 if o.opening.panel else self.port_margin,
                round_=o.opening.round,
                window=o.opening.panel,
            )
        if self.vents != "none":
            keep = [
                (
                    o.position[0] - o.opening.width / 2,
                    o.position[1] - o.opening.height / 2,
                    o.position[0] + o.opening.width / 2,
                    o.position[1] + o.opening.height / 2,
                )
                for o in fit.on("top")
            ]
            vent_cut(
                top,
                (0.0, 0.0, H + t),
                (0, 0, 1),
                (1, 0, 0),
                W - 2 * tab,
                D - 2 * tab,
                t,
                pattern=self.vents,
                keepouts=keep,
            )

        # joints: every wall's bottom edge on the bottom plate, the top on the +y wall
        for tag, (p, (cx, cy)) in walls.items():
            a = p.add_anchor(make_anchor("foot", (cx, cy, t), z_down=True))
            p.add_interface(PlaneFace(name="foot"), a)
            b = bottom.add_anchor(make_anchor(f"wall_seat{tag}", (cx, cy, t)))
            bottom.add_interface(PlaneFace(name=f"wall_seat{tag}"), b)
            p.paint(PLY)
        cx, cy = walls["+y"][1]
        lid_seat = walls["+y"][0].add_anchor(make_anchor("lid_seat", (cx, cy, H)))
        walls["+y"][0].add_interface(PlaneFace(name="lid_seat"), lid_seat)
        u = top.add_anchor(make_anchor("underside", (cx, cy, H), z_down=True))
        top.add_interface(PlaneFace(name="underside"), u)
        bottom.paint(PLY)
        top.paint(PLY)

        enclosure.ground(bottom)
        for tag, (p, _) in walls.items():
            enclosure.connect(
                p.interface("foot"),
                bottom.interface(f"wall_seat{tag}"),
                name=f"wall{tag}",
            )
            shell.parts[f"wall{tag}"] = p
        enclosure.connect(
            top.interface("underside"), walls["+y"][0].interface("lid_seat"), name="top"
        )
        shell.parts["top"] = top
        for key, (spacer, hole) in spacers.items():
            enclosure.connect(spacer.interface("bottom"), hole, name=f"spacer_{key}")
            shell.boss_tops[key] = spacer.interface("top")
            shell.parts[f"spacer_{key}"] = spacer
        for sup, hole in supports:
            enclosure.connect(sup.interface("peg"), hole)
        shell.notes.append(
            "flatpack: plates are flat extrusions; nested DXF export pending the flatpack library"
        )
        return shell


__all__ = ["FlatPackBox"]
