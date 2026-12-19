"""Extruded-aluminium project box: a tube with internal card-guide slots and
two flat end panels screwed into the tube's corner screw channels — the
Hammond 1455 family layout, modelled from its published outer sizes.

A board whose width matches the slots slides straight in; any other
content stands on a **carrier plate** that slides in the slots (spacers
under its mounting holes). Connectors facing ±X come out through the end
panels, the rest through the tube.

The series table holds Hammond's published outer sizes (L x W x H) and, where
published, the PCB width range (1455N: 92-98 mm, 1455D: max 38.5 mm); the
other slot ranges are estimates (W - 6 mm) — check the vendor datasheet
before ordering.

Estimated: 1455F / 1455J PCB widths (W - 6 mm), the D / F / J lengths
beyond the cited part numbers, and the whole cross-section: wall thickness
(derived from the PCB width), rail height 1.2 mm, slot gap 2.0 mm, corner
radii 2.0 / 0.8 mm and the 2.2 mm screw channels. Hammond's real profile
(drawing per series) has filleted rails and its own channel positions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from cadbuildr.foundation import Circle, Extrusion, Part, Point, make_anchor
from cadbuildr.foundation.holes import tap_drill_diameter
from cadbuildr.foundation.interfaces import NutSeat, PlaneFace, ScrewHole

from ..contents import ContentInfo
from ..errors import FitError
from ..features import box, clearance_hole, cut_opening, plane, rrect
from ..fit import Fit
from ..hardware import SPACERS, Spacer
from .base import (
    edge_supports,
    Shell,
    Style,
    add_seats,
    din912,
    gland_holes,
    outline_of,
    screw_length,
)
from .printed import cut_side_openings

ALU = "#c9ced5"
PANEL = "#2f3338"

# name: outer width W, height H, stock lengths, PCB width (min, max), published?
EXTRUDED_SERIES: Dict[str, Dict[str, Any]] = {
    "1455D": dict(
        W=45.0, H=25.0, lengths=(60.0, 80.0, 100.0), pcb=(32.5, 38.5), published=True
    ),
    "1455F": dict(
        W=54.0,
        H=23.0,
        lengths=(80.0, 100.0, 120.0, 160.0),
        pcb=(42.0, 48.0),
        published=False,
    ),
    "1455J": dict(
        W=81.1, H=30.1, lengths=(80.0, 120.0, 160.0), pcb=(69.1, 75.1), published=False
    ),
    "1455N": dict(
        W=103.0, H=53.0, lengths=(120.0, 160.0, 220.0), pcb=(92.0, 98.0), published=True
    ),
}

PANEL_T = 2.0
CARRIER_T = 1.6
SLOT_GAP = 2.0  # slot height (a 1.6 mm board + play)


@dataclass
class _Choice:
    series: str
    length: float
    z_slot_bottom: float
    carrier: bool


@dataclass
class ExtrudedBox(Style):
    """Extruded-aluminium tube + end panels.

    Args:
        series: a series of EXTRUDED_SERIES or ``auto`` (smallest that fits).
        length: stock length, or 0 for the shortest that fits.
        carrier: force a carrier plate even when the board fits the slots.
        screw: end-panel screw size.
        port_margin: extra opening around each connector, per side.
    """

    series: str = "auto"
    length: float = 0.0
    carrier: bool = False
    screw: str = "M2.5"
    port_margin: float = 0.5
    wall: float = 0.0  # derived from the series; accepted for a uniform API
    vents: str = "none"
    name: str = "extruded"
    floor: float = 2.0

    def __post_init__(self) -> None:
        if self.series != "auto" and self.series not in EXTRUDED_SERIES:
            raise FitError(
                f"Unknown extruded series {self.series!r}; pick auto or one of {list(EXTRUDED_SERIES)}"
            )

    @staticmethod
    def geometry(series: str) -> Dict[str, float]:
        s = EXTRUDED_SERIES[series]
        W, H = s["W"], s["H"]
        lo, hi = s["pcb"]
        wall = (W - hi - 0.4) / 2.0
        rail = (hi - lo) / 2.0 + 0.5
        return dict(W=W, H=H, wall=wall, rail=rail, pcb_min=lo, pcb_max=hi)

    def rotations(self, infos: Sequence[ContentInfo]) -> Optional[List[float]]:
        out = []
        for i in infos:  # long axis along the tube (X)
            x0, y0, x1, y1 = outline_of(i)
            out.append(90.0 if (y1 - y0) > (x1 - x0) else 0.0)
        return out

    def _choose(self, fit: Fit) -> _Choice:
        names = (
            [self.series]
            if self.series != "auto"
            else sorted(EXTRUDED_SERIES, key=lambda n: EXTRUDED_SERIES[n]["W"])
        )
        from .base import placed_outline

        outlines = [placed_outline(p) for p in fit.placed]
        los = np.array([p.lo_hi[0] for p in fit.placed])
        his = np.array([p.lo_hi[1] for p in fit.placed])
        need_x = float(his[:, 0].max() - los[:, 0].min()) + 2 * fit.clearance
        need_y = float(his[:, 1].max() - los[:, 1].min())
        below = max(p.info.below for p in fit.placed)
        above = max(p.info.above for p in fit.placed)
        reasons = []
        for name in names:
            g = self.geometry(name)
            board_w = outlines[0][3] - outlines[0][1] if len(outlines) == 1 else None
            direct = (
                not self.carrier
                and board_w is not None
                and g["pcb_min"] <= board_w <= g["pcb_max"]
                and need_y <= g["W"] - 2 * g["wall"] - 0.4
            )
            if not direct and need_y > g["pcb_min"] - 1.0:
                reasons.append(
                    f"{name}: contents {need_y:.1f} mm wide, the rails leave {g['pcb_min'] - 1.0:.1f}"
                )
                continue
            lengths = [self.length] if self.length else EXTRUDED_SERIES[name]["lengths"]
            L = next((L for L in lengths if L - 2 * PANEL_T >= need_x), None)
            if L is None:
                reasons.append(
                    f"{name}: contents {need_x:.1f} mm long, longest is {max(lengths)} mm"
                )
                continue
            inner_lo, inner_hi = g["wall"], g["H"] - g["wall"]
            lift = CARRIER_T + max(fit.standoff, below + 1.0) if not direct else 0.0
            ok = None
            for frac in (0.15, 0.25, 0.35, 0.5):
                zsb = inner_lo + frac * (inner_hi - inner_lo)
                seat = zsb + lift
                lead_room = (seat - below) if direct else zsb
                if lead_room >= inner_lo + 0.5 and seat + above + 1.0 <= inner_hi:
                    ok = zsb
                    break
            if ok is None:
                reasons.append(
                    f"{name}: {below + above:.1f} mm of contents height, {inner_hi - inner_lo:.1f} mm inside"
                )
                continue
            return _Choice(name, float(L), float(ok), not direct)
        raise FitError("no extruded series fits: " + "; ".join(reasons))

    def prepare(self, fit: Fit) -> Fit:
        if not fit.placed:
            raise FitError("an extruded box needs contents")
        c = self._choose(fit)
        g = self.geometry(c.series)
        self.choice = c
        seat_z = c.z_slot_bottom + (
            CARRIER_T + max(fit.standoff, max(p.info.below for p in fit.placed) + 1.0)
            if c.carrier
            else 0.0
        )
        dz = seat_z - fit.seat_z
        for p in fit.placed:
            p.offset[2] += dz
        for m in fit.mounts:
            m.position[2] += dz
        for o in fit.openings:
            o.position[2] += dz
        fit.floor = g["wall"]
        fit.standoff = seat_z - g["wall"]
        fit.inner = (c.length - 2 * PANEL_T, g["W"] - 2 * g["wall"])
        fit.inner_h = g["H"] - 2 * g["wall"]
        return fit

    def build(self, enclosure: Any, fit: Fit) -> Shell:
        c = self.choice
        g = self.geometry(c.series)
        W, H, w, rail = g["W"], g["H"], g["wall"], g["rail"]
        Lt = c.length - 2 * PANEL_T
        tube = Part()
        tube.name.value = "tube"  # type: ignore[attr-defined]
        s = plane(tube, (-Lt / 2.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        tube.add_operation(Extrusion(rrect(s, 0.0, H / 2.0, W, H, 2.0), Lt))
        tube.add_operation(
            Extrusion(
                rrect(s, 0.0, H / 2.0, W - 2 * w, H - 2 * w, 0.8),
                Lt + 0.01,
                -0.01,
                cut=True,
            )
        )
        zsb = c.z_slot_bottom
        for sy in (1, -1):  # card-guide rails
            y_in = sy * (W / 2.0 - w)
            y_tip = y_in - sy * rail
            # rails as profiles along X, tips rounded (r 0.5), roots buried in the wall
            ym = (y_in + sy * 0.3 + y_tip) / 2.0
            rl = rail + 0.3
            sk = plane(tube, (-Lt / 2.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
            rails = [
                rrect(sk, ym, zsb - 0.6, rl, 1.2, 0.5),
                rrect(sk, ym, zsb + SLOT_GAP + 0.6, rl, 1.2, 0.5),
            ]
            tube.add_operation(Extrusion(rails, Lt))
        # screw channels in the four inner corners
        ch_r = 2.2
        chans = [
            (sy * (W / 2.0 - w - ch_r + 0.6), z)
            for sy in (1, -1)
            for z in (w + ch_r - 0.6, H - w - ch_r + 0.6)
        ]
        for y, z in chans:
            sk = plane(tube, (-Lt / 2.0, y, z), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
            tube.add_operation(Extrusion(Circle(Point(sk, 0, 0), ch_r), Lt))
            tube.add_operation(
                Extrusion(
                    Circle(
                        Point(sk, 0, 0),
                        tap_drill_diameter(float(self.screw.lstrip("M"))) / 2.0,
                    ),
                    Lt + 0.01,
                    -0.01,
                    cut=True,
                )
            )
        shell = Shell(tube)
        shell.outer = (c.length, W, H)  # type: ignore[attr-defined]
        shell.notes.append(
            f"extruded: {c.series} x {c.length:g} mm"
            + (
                " (PCB width estimated, check the datasheet)"
                if not EXTRUDED_SERIES[c.series]["published"]
                else ""
            )
            + (
                "; contents on a carrier plate"
                if c.carrier
                else "; board in the card guides"
            )
        )
        nuts = {}
        for side, sx in (("pos", 1.0), ("neg", -1.0)):
            for k, (y, z) in enumerate(chans, start=1):
                a = tube.add_anchor(
                    make_anchor(
                        f"channel_{side}_{k}",
                        (sx * Lt / 2, y, z),
                        z_axis=(sx, 0, 0),
                        x_axis=(0, 1, 0),
                    )
                )
                nuts[(side, k)] = tube.add_interface(
                    NutSeat(size=self.screw), a, group="channels"
                )
            e = tube.add_anchor(
                make_anchor(
                    f"end_{side}",
                    (sx * Lt / 2, 0.0, H / 2),
                    z_axis=(sx, 0, 0),
                    x_axis=(0, 1, 0),
                )
            )
            tube.add_interface(PlaneFace(name=f"end_{side}"), e)
        # openings in the tube (±Y walls, top, bottom)
        cut_side_openings(
            tube,
            shell,
            fit,
            w,
            walls=("+y", "-y"),
            margin=self.port_margin,
            outer={"+y": W / 2, "-y": -W / 2},
        )
        for o in fit.openings:
            if o.wall in ("top", "bottom"):
                zc = H if o.wall == "top" else 0.0
                cpos = np.array([o.position[0], o.position[1], zc])
                shell.openings[o.key] = cut_opening(
                    tube,
                    f"window_{o.key}",
                    cpos,
                    (0, 0, o.sign),
                    o.x_axis,
                    o.opening.width,
                    o.opening.height,
                    w,
                    kind=o.opening.kind,
                    margin=0.0 if o.opening.panel else self.port_margin,
                    round_=o.opening.round,
                    window=o.opening.panel,
                )
        tube.paint(ALU)
        enclosure.ground(tube)

        # end panels
        panels = {}
        for side, sx, wall in (("pos", 1.0, "+x"), ("neg", -1.0, "-x")):
            p = Part()
            p.name.value = f"end_panel_{side}"  # type: ignore[attr-defined]
            x_in, x_out = sx * Lt / 2, sx * (Lt / 2 + PANEL_T)
            sk = plane(p, (x_in, 0.0, 0.0), (sx, 0.0, 0.0), (0.0, 1.0, 0.0))
            p.add_operation(Extrusion(rrect(sk, 0.0, H / 2.0, W, H, 2.0), PANEL_T))
            cut_side_openings(
                p,
                shell,
                fit,
                PANEL_T,
                walls=(wall,),
                margin=self.port_margin,
                outer={wall: x_out},
            )
            for k, (y, z) in enumerate(chans, start=1):
                sk2 = plane(p, (x_out, y, z), (sx, 0, 0), (0, 1, 0))
                p.add_operation(
                    Extrusion(
                        Circle(
                            Point(sk2, 0, 0),
                            (float(self.screw.lstrip("M")) + 0.4) / 2.0,
                        ),
                        0.01,
                        -PANEL_T - 0.01,
                        cut=True,
                    )
                )
                top = p.add_anchor(
                    make_anchor(
                        f"screw_{k}", (x_out, y, z), z_axis=(sx, 0, 0), x_axis=(0, 1, 0)
                    )
                )
                p.add_interface(
                    ScrewHole(size=self.screw, depth=PANEL_T), top, group="screws"
                )
                u = p.add_anchor(
                    make_anchor(
                        f"screw_{k}_under",
                        (x_in, y, z),
                        z_axis=(-sx, 0, 0),
                        x_axis=(0, 1, 0),
                    )
                )
                p.add_interface(
                    ScrewHole(size=self.screw, depth=PANEL_T), u, group="screws_under"
                )
            inner = p.add_anchor(
                make_anchor(
                    "inner", (x_in, 0.0, H / 2), z_axis=(-sx, 0, 0), x_axis=(0, 1, 0)
                )
            )
            p.add_interface(PlaneFace(name="inner"), inner)
            p.paint(PANEL)
            panels[side] = p
        gland_holes(
            {"+x": panels["pos"], "-x": panels["neg"]},
            shell,
            fit,
            PANEL_T,
            (w, H - w),
            outer={"+x": Lt / 2 + PANEL_T, "-x": -(Lt / 2 + PANEL_T)},
        )
        for side, p in panels.items():
            enclosure.connect(
                p.interface("inner"),
                tube.interface(f"end_{side}"),
                name=f"end_panel_{side}",
            )
            shell.parts[f"end_panel_{side}"] = p
            for k in range(1, len(chans) + 1):
                enclosure.connect(
                    p.interface(f"screw_{k}_under"),
                    nuts[(side, k)],
                    name=f"channel_{side}_{k}-check",
                )
                screw = din912(self.screw, screw_length(PANEL_T, 4.0))
                enclosure.connect(
                    screw.interface("head_seat"),
                    p.interface(f"screw_{k}"),
                    name=f"panel_screw_{side}_{k}",
                )
                shell.parts[f"panel_screw_{side}_{k}"] = screw

        slot = tube.add_anchor(make_anchor("slot", (0.0, 0.0, zsb)))
        tube.add_interface(PlaneFace(name="slot"), slot)
        if c.carrier:
            carrier = Part()
            carrier.name.value = "carrier"  # type: ignore[attr-defined]
            cw = g["pcb_max"] - 0.3
            box(
                carrier,
                (-Lt / 2 + 1.0, -cw / 2, zsb),
                (Lt / 2 - 1.0, cw / 2, zsb + CARRIER_T),
            )
            spacers = {}
            for m in fit.mounts:
                size = m.mount.size if m.mount.size in SPACERS else "M3"
                x, y = float(m.position[0]), float(m.position[1])
                hole, _ = clearance_hole(
                    carrier,
                    f"hole_{m.key}",
                    x,
                    y,
                    size,
                    zsb,
                    zsb + CARRIER_T,
                    group="carrier",
                    under=False,
                )
                spacers[m.key] = (
                    Spacer(
                        size=size,
                        length=round(fit.seat_z - zsb - CARRIER_T, 3),
                        material="nylon",
                    ),
                    hole,
                )
            supports = edge_supports(carrier, shell, fit, zsb + CARRIER_T, CARRIER_T)
            add_seats(shell, carrier, fit)
            u = carrier.add_anchor(
                make_anchor("underside", (0.0, 0.0, zsb), z_down=True)
            )
            carrier.add_interface(PlaneFace(name="underside"), u)
            carrier.paint("#3f6e3f")
            enclosure.connect(
                carrier.interface("underside"), tube.interface("slot"), name="carrier"
            )
            shell.parts["carrier"] = carrier
            for key, (spacer, hole) in spacers.items():
                enclosure.connect(
                    spacer.interface("bottom"), hole, name=f"spacer_{key}"
                )
                shell.boss_tops[key] = spacer.interface("top")
                shell.parts[f"spacer_{key}"] = spacer
            for sup, hole in supports:
                enclosure.connect(sup.interface("peg"), hole)
        else:
            add_seats(shell, tube, fit)
            if fit.mounts:
                shell.notes.append(
                    "extruded: the board rides in the card guides; its mounting holes are not used"
                )
        return shell


__all__ = ["EXTRUDED_SERIES", "ExtrudedBox"]
