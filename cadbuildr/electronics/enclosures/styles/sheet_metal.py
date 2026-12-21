r"""Sheet-metal U + lid: a U-shaped base (floor + the two X side walls +
short end flanges) and an inverted-U lid (top + the two Y end walls) that
slides over it, screwed through its ends into the base flanges.

Boards stand on stock F-F spacers screwed through the floor (no printed
bosses). Every bend is modelled with its inner radius (default = the sheet
thickness, the usual air-bending minimum for mild steel / 5052 aluminium)
and outer radius ``r + t``; the end flanges stop short of the side bends
(bend relief). ``flat_blanks`` gives each blank's developed size from the
bend allowance ``pi / 2 * (r + K t)`` (K = 0.44, the common air-bending
value for r ~ t).

The lid screws go into PEM type S self-clinching nuts (``ClinchNut``)
pressed into the end flanges (4.22 mm holes for M2.5 / M3; the nut needs a
0.8 mm sheet, checked by the ``ClinchSeat`` <-> ``ClinchHole`` rule); the
cavity grows by the nut height at each end so contents clear them. Boards
without mounting holes stand on snap-in ``PCBEdgeSupport``\s.

Estimated: the screw positions (W/4 from the centre, mid-flange).

"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from cadbuildr.foundation import Circle, Extrusion, Part, Point, make_anchor
from cadbuildr.foundation.interfaces import NutSeat, PlaneFace, ScrewHole

from ..errors import FitError
from ..features import (
    flat_length,
    clearance_hole,
    cut_opening,
    plane,
    size_d,
    u_profile,
    vent_cut,
)
from ..fit import Fit
from ..hardware import CLINCH_NUTS, SPACERS, ClinchHole, ClinchNut, Spacer
from .base import (
    Shell,
    Style,
    add_seats,
    din912,
    edge_supports,
    gland_holes,
    screw_length,
)

STEEL = "#aeb4bb"
LID = "#3d4752"


@dataclass
class SheetMetalShell(Style):
    """Sheet-metal U base + U lid.

    Args:
        wall: sheet thickness.
        floor: (same as ``wall``; kept for the fit).
        flange: height of the base end flanges the lid screws into.
        bend_radius: inner bend radius (0 = the sheet thickness).
        k_factor: neutral-fibre position for the flat blanks.
        screw: lid / flange screw size.
        vents: lid vent pattern.
        port_margin: extra opening around each connector, per side.
    """

    wall: float = 1.0
    floor: float = 1.0
    flange: float = 10.0
    bend_radius: float = 0.0
    k_factor: float = 0.44
    screw: str = "M3"
    vents: str = "none"
    port_margin: float = 0.5
    name: str = "sheet_metal"

    def __post_init__(self) -> None:
        if not 0.5 <= self.wall <= 3.0:
            raise FitError(f"sheet thickness {self.wall} mm outside 0.5 - 3 mm")
        self.floor = self.wall

    def fit_options(self):
        return {"floor": self.wall}

    def prepare(self, fit: Fit) -> Fit:
        if self.screw not in CLINCH_NUTS:
            raise FitError(f"no clinch nut for {self.screw} (have {list(CLINCH_NUTS)})")
        cn = CLINCH_NUTS[self.screw]
        if self.wall < cn["min_sheet"]:
            raise FitError(
                f"{self.wall} mm sheet is thinner than a {self.screw} clinch nut needs ({cn['min_sheet']} mm)"
            )
        # room for the nut bodies inside both end flanges
        fit.inner = (
            fit.inner[0],
            fit.inner[1] + 2 * (cn["shank"] + cn["height"] + 0.5),
        )
        return fit

    def build(self, enclosure: Any, fit: Fit) -> Shell:
        t = float(self.wall)
        W, D = fit.inner
        H = fit.ceiling
        e = min(float(self.flange), H - 2.0)
        if e < 2 * size_d(self.screw) + 2:
            raise FitError(f"end flanges ({e:.1f} mm) too low for {self.screw} screws")

        r = float(self.bend_radius) or t
        R = r + t
        base = Part()
        base.name.value = "base"  # type: ignore[attr-defined]
        # floor + side walls: one U across X, extruded along Y
        sk = plane(base, (0.0, D / 2 + t, 0.0), (0, -1, 0), (1, 0, 0))
        base.add_operation(Extrusion(u_profile(sk, W + 2 * t, H, t, r), D + 2 * t))
        # end flanges: a U across Y with short legs, between the side bends
        relief = R + 0.5
        sk = plane(base, (-(W / 2 + t - relief), 0.0, 0.0), (1, 0, 0), (0, 1, 0))
        base.add_operation(
            Extrusion(u_profile(sk, D + 2 * t, e, t, r), W + 2 * t - 2 * relief)
        )
        self.blanks = {
            "base": (
                round(flat_length(W + 2 * t, H, t, r, self.k_factor), 2),
                round(flat_length(D + 2 * t, e, t, r, self.k_factor), 2),
            )
        }
        shell = Shell(base)
        shell.outer = (W + 2 * t, D + 4 * t, H + t)  # type: ignore[attr-defined]
        add_seats(shell, base, fit)
        # self-clinching nuts in the end flanges, the lid screws into them
        cn = CLINCH_NUTS[self.screw]
        xs = (-W / 4.0, W / 4.0)
        clinch = {}
        z_s = e / 2.0
        nuts = {}
        for s, tag in ((1, "pos"), (-1, "neg")):
            y_out = s * (D / 2 + t)
            for i, x in enumerate(xs, start=1):
                sk = plane(base, (x, y_out, z_s), (0, s, 0), (1, 0, 0))
                base.add_operation(
                    Extrusion(
                        Circle(Point(sk, 0, 0), cn["hole"] / 2.0),
                        0.01,
                        -t - 0.01,
                        cut=True,
                    )
                )
                ca = base.add_anchor(
                    make_anchor(
                        f"clinch_hole_{tag}_{i}",
                        (x, y_out, z_s),
                        z_axis=(0, s, 0),
                        x_axis=(1, 0, 0),
                    )
                )
                clinch[(tag, i)] = base.add_interface(
                    ClinchHole(size=self.screw, sheet=t), ca, group="clinch"
                )
                a = base.add_anchor(
                    make_anchor(
                        f"nut_{tag}_{i}",
                        (x, y_out, z_s),
                        z_axis=(0, s, 0),
                        x_axis=(1, 0, 0),
                    )
                )
                nuts[(tag, i)] = base.add_interface(
                    NutSeat(size=self.screw), a, group="flange_nuts"
                )
        # floor holes + spacers under each mount
        spacers = {}
        for m in fit.mounts:
            size = m.mount.size if m.mount.size in SPACERS else "M3"
            x, y = float(m.position[0]), float(m.position[1])
            top, _ = clearance_hole(
                base, f"floor_{m.key}", x, y, size, 0.0, t, group="floor", under=False
            )
            spacer = Spacer(
                size=size, length=round(fit.seat_z - t, 3), material="brass"
            )
            spacers[m.key] = (spacer, top)
        supports = edge_supports(base, shell, fit, t, t)
        # openings on the side walls (X) — the lid carries the Y ones
        from .printed import cut_side_openings

        cut_side_openings(
            base, shell, fit, t, walls=("+x", "-x"), margin=self.port_margin
        )
        gland_holes(base, shell, fit, t, (t, H), walls=("+x", "-x"))
        rim = base.add_anchor(make_anchor("rim", (0.0, 0.0, H)))
        base.add_interface(PlaneFace(name="rim"), rim)
        base.paint(STEEL)
        enclosure.ground(base)
        for key, (spacer, hole) in spacers.items():
            enclosure.connect(spacer.interface("bottom"), hole, name=f"spacer_{key}")
            shell.boss_tops[key] = spacer.interface("top")
            shell.parts[f"spacer_{key}"] = spacer
        for sup, hole in supports:
            enclosure.connect(sup.interface("peg"), hole)
        for key, hole in clinch.items():
            nut = ClinchNut(size=self.screw)
            enclosure.connect(
                nut.interface("seat"), hole, name=f"clinch_nut_{key[0]}_{key[1]}"
            )
            shell.parts[f"clinch_nut_{key[0]}_{key[1]}"] = nut

        lid = Part()
        lid.name.value = "lid"  # type: ignore[attr-defined]
        # top + end walls: an inverted U across Y (sketch v down from the top face)
        sk = plane(lid, (W / 2 + t, 0.0, H + t), (-1, 0, 0), (0, 1, 0))
        lid.add_operation(Extrusion(u_profile(sk, D + 4 * t, H + t, t, r), W + 2 * t))
        self.blanks["lid"] = (
            round(W + 2 * t, 2),
            round(flat_length(D + 4 * t, H + t, t, r, self.k_factor), 2),
        )
        lid_outer = {"+y": D / 2 + 2 * t, "-y": -(D / 2 + 2 * t)}
        cut_side_openings(
            lid,
            shell,
            fit,
            t,
            walls=("+y", "-y"),
            margin=self.port_margin,
            outer=lid_outer,
        )
        for o in fit.openings:
            if o.wall == "top":
                c = np.array([o.position[0], o.position[1], H + t])
                shell.openings[o.key] = cut_opening(
                    lid,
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
            elif o.wall in ("+y", "-y") and o.position[2] - o.opening.height / 2 < e:
                # the opening also crosses the base flange behind the lid wall
                c = np.array(o.position, dtype=float)
                c[1] = o.sign * (D / 2 + t)
                cut_opening(
                    base,
                    f"flange_cut_{o.key}",
                    c,
                    (0, o.sign, 0),
                    o.x_axis,
                    o.opening.width,
                    o.opening.height,
                    t,
                    kind=o.opening.kind,
                    margin=self.port_margin + 0.3,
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
                lid,
                (0.0, 0.0, H + t),
                (0, 0, 1),
                (1, 0, 0),
                W - 10.0,
                D - 10.0,
                t,
                pattern=self.vents,
                keepouts=keep,
            )
        for (tag, i), nut in nuts.items():
            s = 1 if tag == "pos" else -1
            x = xs[i - 1]
            y_out = s * (D / 2 + 2 * t)
            sk = plane(lid, (x, y_out, z_s), (0, s, 0), (1, 0, 0))
            lid.add_operation(
                Extrusion(
                    Circle(Point(sk, 0, 0), (size_d(self.screw) + 0.4) / 2.0),
                    0.01,
                    -t - 0.01,
                    cut=True,
                )
            )
            a = lid.add_anchor(
                make_anchor(
                    f"screw_{tag}_{i}",
                    (x, y_out, z_s),
                    z_axis=(0, s, 0),
                    x_axis=(1, 0, 0),
                )
            )
            lid.add_interface(ScrewHole(size=self.screw, depth=t), a, group="screws")
            u = lid.add_anchor(
                make_anchor(
                    f"screw_{tag}_{i}_under",
                    (x, s * (D / 2 + t), z_s),
                    z_axis=(0, -s, 0),
                    x_axis=(1, 0, 0),
                )
            )
            lid.add_interface(
                ScrewHole(size=self.screw, depth=t), u, group="screws_under"
            )
        under = lid.add_anchor(make_anchor("underside", (0.0, 0.0, H), z_down=True))
        lid.add_interface(PlaneFace(name="underside"), under)
        lid.paint(LID)
        enclosure.connect(lid.interface("underside"), base.interface("rim"), name="lid")
        shell.parts["lid"] = lid
        shell.notes.append(
            "sheet metal: flat blanks "
            + ", ".join(f"{k} {a:g} x {b:g} mm" for k, (a, b) in self.blanks.items())
            + f" (t {t:g}, r {r:g}, K {self.k_factor:g})"
        )
        for (tag, i), nut in nuts.items():
            enclosure.connect(
                lid.interface(f"screw_{tag}_{i}_under"),
                nut,
                name=f"flange_{tag}_{i}-check",
            )
            screw = din912(self.screw, screw_length(t, 3.0))
            enclosure.connect(
                screw.interface("head_seat"),
                lid.interface(f"screw_{tag}_{i}"),
                name=f"lid_screw_{tag}_{i}",
            )
            shell.parts[f"lid_screw_{tag}_{i}"] = screw
        return shell


__all__ = ["SheetMetalShell"]
