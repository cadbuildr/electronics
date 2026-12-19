"""Rack-mount chassis: a sheet-metal tray (floor, side walls, back wall)
behind an EIA-310 front panel with ear slots, closed by a cover.

The height is the smallest number of rack units the contents need; the
contents are turned so most of their ports face the front (-Y), where the
panel gets the cutouts. Glands and panel-mount parts (switches, IEC inlet,
USB-C) go on the front panel. ``rack_<n>`` ``ScrewHole``\\s (group ``rack``)
on the panel face are re-exported by the enclosure.

Tray, back wall and cover are bent with inner radius = sheet thickness
(flat blanks in ``case.checks``); boards without holes stand on snap-in
edge supports.

"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Sequence

import numpy as np

from cadbuildr.foundation import Extrusion, Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace, ScrewHole

from ..contents import ContentInfo, facing
from ..errors import FitError
from ..features import (
    bend_allowance,
    clearance_hole,
    cut_opening,
    flat_length,
    l_profile,
    plane,
    rrect,
    u_profile,
    vent_cut,
)
from ..fit import Fit
from ..hardware import RACK_HOLE_PITCH, RACK_U, RACK_WIDTHS, SPACERS, Spacer
from .base import Shell, Style, add_seats, edge_supports, gland_holes
from .printed import cut_side_openings

TRAY = "#9aa3ad"
PANEL = "#1d1f23"
# clear width between the rack posts, per rack width
RACK_OPENING = {"19in": 450.0, "10in": 222.0}


@dataclass
class RackShell(Style):
    """19-inch (or 10-inch) rack chassis around the contents.

    Args:
        width: rack width.
        units: rack units, 0 = the fewest that fit.
        wall: tray sheet thickness.
        floor: (same as ``wall``; kept for the fit).
        panel: front panel thickness.
        full_width: make the tray as wide as the rack opening allows.
        vents: cover vent pattern.
        port_margin: extra opening around each connector, per side.
    """

    width: str = "19in"
    units: int = 0
    wall: float = 1.5
    floor: float = 1.5
    panel: float = 3.0
    full_width: bool = True
    vents: str = "none"
    port_margin: float = 0.5
    name: str = "rack"

    def __post_init__(self) -> None:
        if self.width not in RACK_WIDTHS:
            raise FitError(
                f"rack width must be one of {list(RACK_WIDTHS)}, got {self.width!r}"
            )
        self.floor = self.wall

    def fit_options(self):
        return {"floor": self.wall, "headroom": 2.0, "align": "front"}

    def rotations(self, infos: Sequence[ContentInfo]) -> Optional[List[float]]:
        """Turn each item so most of its ports face the front panel (-Y)."""
        out = []
        for info in infos:
            best, score = 0.0, -1
            for r in (0.0, 90.0, 180.0, 270.0):
                a = np.radians(r)
                rot = np.array(
                    [[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]]
                )
                n = sum(
                    1
                    for o in info.openings
                    if not o.panel and facing(rot @ np.asarray(o.normal)) == (1, -1.0)
                )
                if n > score:
                    best, score = r, n
            out.append(best)
        return out

    def prepare(self, fit: Fit) -> Fit:
        opening = RACK_OPENING[self.width] - 2 * self.wall
        if fit.inner[0] > opening:
            raise FitError(
                f"contents need {fit.inner[0]:.1f} mm inside, a {self.width} rack tray has {opening:.1f}"
            )
        need = fit.ceiling + self.wall + 0.8
        units = int(self.units) or max(1, int(np.ceil(need / RACK_U)))
        panel_h = units * RACK_U - 0.8
        if panel_h < need:
            raise FitError(
                f"contents need {need:.1f} mm of height, {units}U gives {panel_h:.1f}"
            )
        self.chosen_units, self.panel_h = units, panel_h
        fit.inner_h = panel_h - 2 * self.wall - 0.8
        if self.full_width:
            fit.inner = (opening, fit.inner[1])
            keep = []
            for o in fit.openings:  # side ports now far from the widened walls
                if (
                    o.wall in ("+x", "-x")
                    and o.sign * (o.sign * fit.inner[0] / 2 - o.position[0]) > 8.0
                ):
                    fit.skipped.append(
                        f"{o.placed.info.label}.{o.opening.name}: faces {o.wall}, far from the tray wall"
                    )
                    continue
                keep.append(o)
            fit.openings = keep
        return fit

    def build(self, enclosure: Any, fit: Fit) -> Shell:
        t, pt = float(self.wall), float(self.panel)
        W, D = fit.inner
        H = fit.ceiling
        PH = self.panel_h
        RW = RACK_WIDTHS[self.width]

        base = Part()
        base.name.value = "tray"  # type: ignore[attr-defined]
        r = t  # inner bend radius = sheet thickness
        R = r + t
        # floor + side walls: one U across X, extruded along Y
        sk = plane(base, (0.0, D / 2 + t, 0.0), (0, -1, 0), (1, 0, 0))
        base.add_operation(Extrusion(u_profile(sk, W + 2 * t, H, t, r), D + t))
        # back wall: bent up from the floor at +Y, between the side bends (relief)
        relief = R + 0.5
        sk = plane(base, (-(W / 2 + t - relief), t / 2.0, 0.0), (1, 0, 0), (0, 1, 0))
        base.add_operation(
            Extrusion(l_profile(sk, D + t, H, t, r), W + 2 * t - 2 * relief)
        )
        self.blanks = {
            "tray": (
                round(flat_length(W + 2 * t, H, t, r), 2),
                round(D + t - R + (H - R) + bend_allowance(r, t), 2),
            )
        }
        shell = Shell(base)
        shell.outer = (RW, D + t + pt, PH)  # type: ignore[attr-defined]
        add_seats(shell, base, fit)
        spacers = {}
        for m in fit.mounts:
            size = m.mount.size if m.mount.size in SPACERS else "M3"
            x, y = float(m.position[0]), float(m.position[1])
            hole, _ = clearance_hole(
                base, f"floor_{m.key}", x, y, size, 0.0, t, group="floor", under=False
            )
            spacers[m.key] = (Spacer(size=size, length=round(fit.seat_z - t, 3)), hole)
        supports = edge_supports(base, shell, fit, t, t)
        cut_side_openings(
            base, shell, fit, t, walls=("+x", "-x", "+y"), margin=self.port_margin
        )
        front_anchor = base.add_anchor(
            make_anchor(
                "front", (0.0, -D / 2, PH / 2), z_axis=(0, -1, 0), x_axis=(1, 0, 0)
            )
        )
        base.add_interface(PlaneFace(name="front"), front_anchor)
        rim = base.add_anchor(make_anchor("rim", (0.0, 0.0, H)))
        base.add_interface(PlaneFace(name="rim"), rim)
        base.paint(TRAY)
        enclosure.ground(base)
        for key, (spacer, hole) in spacers.items():
            enclosure.connect(spacer.interface("bottom"), hole, name=f"spacer_{key}")
            shell.boss_tops[key] = spacer.interface("top")
            shell.parts[f"spacer_{key}"] = spacer
        for sup, hole in supports:
            enclosure.connect(sup.interface("peg"), hole)

        # front panel (in place: y from -D/2 - pt to -D/2)
        front = Part()
        front.name.value = "front_panel"  # type: ignore[attr-defined]
        y_out = -D / 2 - pt
        s = plane(front, (0.0, y_out, 0.0), (0, -1, 0), (1, 0, 0))
        front.add_operation(Extrusion(rrect(s, 0.0, PH / 2, RW, PH, 1.0), 0.0, -pt))
        pitch = RACK_HOLE_PITCH[self.width]
        zs = [
            u * RACK_U + dz - 0.4
            for u in range(self.chosen_units)
            for dz in (6.35, 38.1)
        ]
        slots = [
            rrect(s, sx * pitch / 2, z, 10.0, 6.5, 3.25) for sx in (-1, 1) for z in zs
        ]
        front.add_operation(Extrusion(slots, 0.01, -pt - 0.01, cut=True))
        k = 0
        for sx in (-1, 1):
            for z in zs:
                k += 1
                a = front.add_anchor(
                    make_anchor(
                        f"rack_{k}",
                        (sx * pitch / 2, y_out, z),
                        z_axis=(0, -1, 0),
                        x_axis=(1, 0, 0),
                    )
                )
                front.add_interface(ScrewHole(size="M6", depth=pt), a, group="rack")
        cut_side_openings(
            front,
            shell,
            fit,
            pt,
            walls=("-y",),
            margin=self.port_margin,
            outer={"-y": y_out},
        )
        gland_holes(
            {"-y": front},
            shell,
            fit,
            pt,
            (t, PH - t),
            walls=("-y",),
            outer={"-y": y_out},
        )
        back = front.add_anchor(
            make_anchor(
                "back", (0.0, -D / 2, PH / 2), z_axis=(0, 1, 0), x_axis=(1, 0, 0)
            )
        )
        front.add_interface(PlaneFace(name="back"), back)
        front.paint(PANEL)
        enclosure.connect(
            front.interface("back"), base.interface("front"), name="front_panel"
        )
        shell.parts["front_panel"] = front

        cover = Part()
        cover.name.value = "cover"  # type: ignore[attr-defined]
        # inverted U over the side walls (8 mm skirts)
        sk = plane(cover, (0.0, -D / 2, H + t), (0, 1, 0), (1, 0, 0))
        cover.add_operation(Extrusion(u_profile(sk, W + 4 * t, 8.0 + t, t, r), D + t))
        self.blanks["cover"] = (
            round(flat_length(W + 4 * t, 8.0 + t, t, r), 2),
            round(D + t, 2),
        )
        for o in fit.on("top"):
            c = np.array([o.position[0], o.position[1], H + t])
            shell.openings[o.key] = cut_opening(
                cover,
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
                cover,
                (0.0, 0.0, H + t),
                (0, 0, 1),
                (1, 0, 0),
                W - 20.0,
                D - 20.0,
                t,
                pattern=self.vents,
                keepouts=keep,
            )
        u = cover.add_anchor(make_anchor("underside", (0.0, 0.0, H), z_down=True))
        cover.add_interface(PlaneFace(name="underside"), u)
        cover.paint(TRAY)
        enclosure.connect(
            cover.interface("underside"), base.interface("rim"), name="cover"
        )
        shell.parts["cover"] = cover
        shell.notes.append(
            f"rack: {self.chosen_units}U {self.width}, tray {W:.0f} x {D:.0f} mm; flat blanks "
            + ", ".join(f"{k} {a:g} x {b:g}" for k, (a, b) in self.blanks.items())
        )
        return shell


__all__ = ["RACK_OPENING", "RackShell"]
