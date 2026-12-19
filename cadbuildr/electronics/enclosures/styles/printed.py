"""3D-printed shell: a tray with rounded corners and a flat lid with a
locating lip, closed by four corner screws (pillars with self-tapping pilots
or heat-set inserts) or by snap bumps.

Board bosses carry four radial ribs; corner pillars are filled into the
wall corner. Snap closure: cantilever hooks with a 30 deg lead-in, sized
from the allowable strain (Bayer snap-fit design guide).

"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, List, Optional

import numpy as np

from cadbuildr.foundation import Extrusion, Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace

from ..errors import FitError
from ..features import (
    plane,
    rounded_polygon,
    boss,
    boss_d,
    box,
    clearance_hole,
    cut_opening,
    cylinders,
    gasket_groove,
    label_recess,
    slab,
    vent_cut,
    slot_tabs,
    wall_ears,
)
from ..fit import Fit, corner_keepout
from ..interfaces import DinClip
from .base import (
    Shell,
    Style,
    add_seats,
    din912,
    gland_holes,
    local_box,
    placed_outline,
    screw_length,
)

PLA_GREY = "#d9dde3"
LID_GREY = "#bfc5cc"


def wall_frame(wall: str, fit: Fit, t: float, height: tuple):
    """(outer-face centre, normal, u, v, (width, height)) of a side wall."""
    W, D = fit.inner
    z0, z1 = height
    zc = (z0 + z1) / 2.0
    if wall in ("+x", "-x"):
        s = 1.0 if wall == "+x" else -1.0
        c = np.array([s * (W / 2.0 + t), 0.0, zc])
        n = np.array([s, 0.0, 0.0])
        u = np.array([0.0, s, 0.0])
        return c, n, u, np.array([0.0, 0.0, 1.0]), (D, z1 - z0)
    s = 1.0 if wall == "+y" else -1.0
    c = np.array([0.0, s * (D / 2.0 + t), zc])
    n = np.array([0.0, s, 0.0])
    u = np.array([-s, 0.0, 0.0])
    return c, n, u, np.array([0.0, 0.0, 1.0]), (W, z1 - z0)


def cut_side_openings(
    part: Any,
    shell: Shell,
    fit: Fit,
    t: float,
    walls=("+x", "-x", "+y", "-y"),
    *,
    margin: float,
    offset=None,
    outer=None,
) -> None:
    """Cut every opening facing one of ``walls`` through ``part``; the wall's
    outer face is ``outer[wall]`` (default inner/2 + t) along its normal."""
    for o in fit.openings:
        if o.wall not in walls:
            continue
        ax, sign = o.axis, o.sign
        centre = np.array(o.position, dtype=float)
        face = outer[o.wall] if outer else sign * (fit.inner[ax] / 2.0 + t)
        centre[ax] = face
        normal = np.zeros(3)
        normal[ax] = sign
        shell.openings[o.key] = cut_opening(
            part,
            f"cutout_{o.key}",
            centre,
            normal,
            o.x_axis,
            o.opening.width,
            o.opening.height,
            t,
            kind=o.opening.kind,
            margin=margin,
            round_=o.opening.round,
            window=o.opening.panel,
        )


def corner_supports(
    part: Any, fit: Fit, z0: float, z1: float, size: float = 4.0
) -> int:
    """Square posts under the corners of each content outline that has no
    mounting holes (the lid's hold-down ribs keep it in place)."""
    n = 0
    mounted = {m.placed.index for m in fit.mounts}
    for p in fit.placed:
        if p.index in mounted:
            continue
        x0, y0, x1, y1 = placed_outline(p)
        for x in (x0 + size / 2.0 - 0.5, x1 - size / 2.0 + 0.5):
            for y in (y0 + size / 2.0 - 0.5, y1 - size / 2.0 + 0.5):
                box(
                    part,
                    (x - size / 2.0, y - size / 2.0, z0 - 0.01),
                    (x + size / 2.0, y + size / 2.0, z1),
                )
                n += 1
    return n


@dataclass
class PrintedShell(Style):
    """3D-printed tray + lid.

    Args:
        wall: wall thickness (a multiple of the nozzle width prints best).
        floor: floor thickness.
        corner_radius: outer vertical corner radius.
        lid: lid thickness.
        closure: ``screws`` (corner pillars + lid screws) or ``snap``
            (cantilever hooks cut out of the lid lip, sized to ``snap_strain``).
        bosses: ``self_tap`` pilots or heat-set ``insert`` holes.
        screw: lid screw size.
        vents: lid vent pattern (``none``, ``slots``, ``hex``, ``round``).
        side_vents: also vent the two long walls.
        gasket: round gasket cord diameter for a rim groove (0 = none).
        ears: wall-mount ears on the ±X ends.
        din: a DIN-rail clip on the back (``TS35x7.5``) or None.
        slot: T-slot mounting tabs for a ``2020`` / ``3030`` / ``4040``
            profile (screw slots on one line, ``ScrewHole`` group ``slot``)
            or None.
        label: lid label recess text ("" = none, None = no recess).
        snap_strain: allowable strain of the snap hooks (2 % PLA / PETG; 4 % PA).
        pane: window-pane thickness pocketed under each display window (0 = no pane).
        port_margin: extra opening around each connector, per side.
    """

    wall: float = 2.0
    floor: float = 2.0
    corner_radius: float = 3.0
    lid: float = 2.0
    closure: str = "screws"
    bosses: str = "self_tap"
    screw: str = "M3"
    vents: str = "none"
    side_vents: bool = False
    gasket: float = 0.0
    ears: bool = False
    din: Optional[str] = None
    slot: Optional[str] = None
    label: Optional[str] = None
    port_margin: float = 0.5
    lip: float = 2.5
    lip_wall: float = 1.2
    snap_strain: float = 0.02
    pane: float = 1.0
    name: str = "printed"

    def __post_init__(self) -> None:
        if self.closure not in ("screws", "snap"):
            raise FitError(f"closure must be 'screws' or 'snap', got {self.closure!r}")
        if self.bosses not in ("self_tap", "insert", "tapped"):
            raise FitError(
                f"bosses must be self_tap / insert / tapped, got {self.bosses!r}"
            )
        if self.wall < 0.8:
            raise FitError(f"wall {self.wall} mm is below a printable 0.8 mm")

    # pillar geometry
    @property
    def pillar_r(self) -> float:
        return boss_d(self.screw, self.bosses) / 2.0

    def pillar_centres(self, fit: Fit) -> List[tuple]:
        hx, hy = fit.inner[0] / 2.0, fit.inner[1] / 2.0
        k = self.pillar_r * 0.75
        return [(sx * (hx - k), sy * (hy - k)) for sx in (-1, 1) for sy in (-1, 1)]

    def _snap_geometry(self, fit: Fit) -> dict:
        """Cantilever hooks (Bayer snap-fit guide): deflection ``y`` = hook
        reach past the lip gap, strain ``1.5 t y / L^2 <= snap_strain`` gives
        the beam length; 30 deg lead-in, 90 deg retention."""
        gap, hook = 0.3, 0.9
        y = hook - gap
        L = math.ceil(math.sqrt(1.5 * self.lip_wall * y / self.snap_strain) * 2.0) / 2.0
        recess = y + 0.2
        if recess > self.wall - 0.8:
            raise FitError(
                f"wall {self.wall} mm too thin for snap recesses ({recess:.1f} mm deep + 0.8 mm skin)"
            )
        return dict(
            length=L,
            hook=hook,
            deflection=y,
            recess=recess,
            ramp=hook / math.tan(math.radians(30.0)),
            width=min(fit.inner[1] / 3.0, 14.0),
            z0=fit.ceiling - L,
            strain=1.5 * self.lip_wall * y / L**2,
        )

    def prepare(self, fit: Fit) -> Fit:
        if self.closure == "snap" and fit.placed:
            # the hook beams hang L below the rim, inside the walls: keep the contents below them
            L = self._snap_geometry(fit)["length"]
            top = max(float(p.lo_hi[1][2]) for p in fit.placed)
            fit.inner_h = max(fit.inner_h, top + L + 1.0 - fit.floor)
        if self.closure == "snap":
            self.snap = self._snap_geometry(fit)
        if self.closure == "screws":
            fit = corner_keepout(fit, self.pillar_r, self.pillar_r * 0.75)
        if (
            fit.inner_h - (fit.seat_z - fit.floor) < 0
            or fit.ceiling - self.lip <= fit.floor
        ):
            raise FitError("cavity too low for the lid lip")
        return fit

    def build(self, enclosure: Any, fit: Fit) -> Shell:
        t, f = float(self.wall), float(fit.floor)
        W, D = fit.inner
        r_out = max(float(self.corner_radius), 0.0)
        r_in = max(r_out - t, 0.3)
        z_rim = fit.ceiling
        OW, OD = W + 2 * t, D + 2 * t

        base = Part()
        base.name.value = "base"  # type: ignore[attr-defined]
        slab(base, OW, OD, 0.0, z_rim, r=r_out)
        slab(base, W, D, f, z_rim + 1.0, r=r_in, cut=True)
        shell = Shell(base)
        shell.outer = (OW, OD, z_rim + float(self.lid))  # type: ignore[attr-defined]
        if self.gasket:
            gasket_groove(base, fit.inner, t, r_in, z_rim, float(self.gasket))
        pillars = self.pillar_centres(fit) if self.closure == "screws" else []
        for k, (x, y) in enumerate(pillars, start=1):
            # fill the corner behind each pillar so it is one with both walls
            cx, cy = (W / 2.0 if x > 0 else -W / 2.0), (D / 2.0 if y > 0 else -D / 2.0)
            box(
                base,
                (min(x, cx), min(y, cy), f - 0.01),
                (max(x, cx), max(y, cy), z_rim),
            )
            boss(
                base,
                f"lid_boss_{k}",
                x,
                y,
                self.screw,
                f,
                z_rim,
                mode=self.bosses,
                group="lid_bosses",
            )
        for m in fit.mounts:
            shell.boss_tops[m.key] = boss(
                base,
                f"boss_{m.key}",
                float(m.position[0]),
                float(m.position[1]),
                m.mount.size,
                f,
                fit.seat_z,
                mode=self.bosses,
                ribs=4,
            )
        corner_supports(base, fit, f, fit.seat_z)
        add_seats(shell, base, fit)
        cut_side_openings(base, shell, fit, t, margin=self.port_margin)
        floor_openings = [o for o in fit.openings if o.wall == "bottom"]
        for o in floor_openings:
            c = np.array([o.position[0], o.position[1], 0.0])
            shell.openings[o.key] = cut_opening(
                base,
                f"cutout_{o.key}",
                c,
                (0, 0, -1),
                o.x_axis,
                o.opening.width,
                o.opening.height,
                f,
                kind=o.opening.kind,
                margin=self.port_margin,
                round_=o.opening.round,
                window=o.opening.panel,
            )
        if self.side_vents and self.vents != "none":
            for wall in ("+y", "-y"):
                band = (fit.seat_z + 1.0, z_rim - 2.0)
                if band[1] - band[0] < 4:
                    continue
                c, n, u, v, (ww, wh) = wall_frame(wall, fit, t, band)
                keep = [local_box(o, c, u, v, 1.0) for o in fit.on(wall)]
                vent_cut(
                    base,
                    c,
                    n,
                    u,
                    ww - 2 * (self.pillar_r * 2 + 2),
                    wh,
                    t,
                    pattern=self.vents,
                    size=2.0,
                    keepouts=keep,
                )
        gland_holes(base, shell, fit, t, (f, z_rim))
        if self.ears:
            wall_ears(base, (OW, OD), max(f, 3.0))
        if self.slot:
            if self.ears:
                raise FitError("pick wall ears or T-slot tabs, not both")
            slot_tabs(base, (OW, OD), max(f, 4.0), str(self.slot))
        rim = base.add_anchor(make_anchor("rim", (0.0, 0.0, z_rim)))
        base.add_interface(PlaneFace(name="rim"), rim)
        if self.din:
            clip_din(base, OW)
        if self.closure == "snap":
            for sx in (-1.0, 1.0):  # hook recesses in the inner X walls
                sn = self.snap
                x0, x1 = sorted(
                    (sx * W / 2.0 - sx * 0.01, sx * (W / 2.0 + sn["recess"]))
                )
                box(
                    base,
                    (x0, -sn["width"] / 2 - 0.3, sn["z0"] - 0.2),
                    (x1, sn["width"] / 2 + 0.3, sn["z0"] + sn["ramp"]),
                    cut=True,
                )
        base.paint(PLA_GREY)
        enclosure.ground(base)

        lid = self._lid(fit, shell, pillars, r_out, r_in, z_rim)
        enclosure.connect(lid.interface("underside"), base.interface("rim"), name="lid")
        shell.parts["lid"] = lid
        for key, pane in list(shell.parts.items()):
            if key.startswith("pane_"):
                enclosure.connect(pane.interface("face"), lid.interface(key), name=key)
        for k in range(1, len(pillars) + 1):
            enclosure.connect(
                lid.interface(f"screw_{k}_under"),
                base.interface(f"lid_boss_{k}"),
                name=f"lid_boss_{k}-check",
            )
            depth = float(lid.interface(f"screw_{k}").spec.depth)
            screw = din912(self.screw, screw_length(depth, 5.0))
            enclosure.connect(
                screw.interface("head_seat"),
                lid.interface(f"screw_{k}"),
                name=f"lid_screw_{k}",
            )
            shell.parts[f"lid_screw_{k}"] = screw
        return shell

    def _pane_pocket(
        self, lid: Any, shell: Shell, o: Any, z_rim: float, lt: float
    ) -> None:
        """A pocket under a display window for a clear pane (the window is
        the viewing area, the pane overlaps it by 4 mm a side); binds
        ``pane_<key>`` (``PlaneFace``, +Z down at the pocket ceiling) and
        queues a ``WindowPane`` in ``shell.parts``."""
        from ..displays import WindowPane
        from ..features import opening_frame, plane, rrect

        pt = float(self.pane)
        if lt - pt < 0.8:
            raise FitError(
                f"lid {lt} mm too thin for a {pt} mm window pane (needs >= {pt + 0.8:.1f} mm)"
            )
        n, x = opening_frame((0, 0, 1), o.x_axis)
        pw, ph = o.opening.width + 8.0, o.opening.height + 8.0
        c = (float(o.position[0]), float(o.position[1]), z_rim)
        from cadbuildr.foundation import Extrusion

        lid.add_operation(
            Extrusion(
                rrect(plane(lid, c, n, x), 0.0, 0.0, pw + 0.3, ph + 0.3, 0.5),
                pt,
                -0.5,
                cut=True,
            )
        )
        a = lid.add_anchor(
            make_anchor(
                f"pane_{o.key}",
                (c[0], c[1], z_rim + pt),
                z_axis=(0, 0, -1),
                x_axis=list(x),
            )
        )
        lid.add_interface(PlaneFace(name=f"pane_{o.key}"), a, group="panes")
        shell.parts[f"pane_{o.key}"] = WindowPane(
            width=round(pw, 3), height=round(ph, 3), thickness=pt
        )

    def _lid(self, fit: Fit, shell: Shell, pillars, r_out, r_in, z_rim) -> Any:
        t, lt = float(self.wall), float(self.lid)
        W, D = fit.inner
        gap = 0.3
        lw = self.lip_wall
        lid = Part()
        lid.name.value = "lid"  # type: ignore[attr-defined]
        slab(lid, W + 2 * t, D + 2 * t, z_rim, z_rim + lt, r=r_out)
        # locating lip inside the walls
        slab(
            lid,
            W - 2 * gap,
            D - 2 * gap,
            z_rim - self.lip,
            z_rim + 0.01,
            r=max(r_in - gap, 0.2),
        )
        slab(
            lid,
            W - 2 * gap - 2 * lw,
            D - 2 * gap - 2 * lw,
            z_rim - self.lip - 0.01,
            z_rim,
            r=max(r_in - gap - lw, 0.2),
            cut=True,
        )
        if pillars:
            cylinders(
                lid,
                pillars,
                self.pillar_r + 0.5,
                z_rim - self.lip - 0.02,
                z_rim,
                cut=True,
            )
        if self.closure == "snap":
            sn = self.snap
            bw = sn["width"]
            for sx in (-1.0, 1.0):
                xo = sx * (W / 2.0 - gap)
                xi = xo - sx * lw
                xa, xb = sorted((xo, xi))
                # relief slots free a beam out of the lip
                for sy in (-1.0, 1.0):
                    y = sy * (bw / 2.0 + 0.5)
                    box(
                        lid,
                        (xa - 0.1, y - 0.5, z_rim - self.lip - 0.1),
                        (xb + 0.1, y + 0.5, z_rim - 0.6),
                        cut=True,
                    )
                # the cantilever beam, down to its tip
                box(lid, (xa, -bw / 2, sn["z0"]), (xb, bw / 2, z_rim + 0.01))
                # hook: 30 deg lead-in below, square retention face on top
                sk = plane(lid, (0.0, bw / 2, 0.0), (0.0, -1.0, 0.0), (1.0, 0.0, 0.0))
                hook = rounded_polygon(
                    sk,
                    [
                        (xo, sn["z0"]),
                        (xo + sx * sn["hook"], sn["z0"] + sn["ramp"]),
                        (xo, sn["z0"] + sn["ramp"]),
                    ],
                    (0.0, 0.0, 0.0),
                )
                lid.add_operation(Extrusion(hook, bw))
        for k, (x, y) in enumerate(pillars, start=1):
            clearance_hole(
                lid,
                f"screw_{k}",
                x,
                y,
                self.screw,
                z_rim,
                z_rim + lt,
                group="screws",
                counterbore=lt >= 2.5,
            )
        top = z_rim + lt
        keep = []
        for o in fit.openings:
            if o.wall != "top":
                continue
            c = np.array([o.position[0], o.position[1], top])
            w, h = o.opening.width, o.opening.height
            if o.opening.kind == "button":
                w = h = 5.0 + 0.4  # room for the button cap
            shell.openings[o.key] = cut_opening(
                lid,
                f"window_{o.key}",
                c,
                (0, 0, 1),
                o.x_axis,
                w,
                h,
                lt,
                kind=o.opening.kind,
                margin=self.port_margin if not o.opening.panel else 0.0,
                round_=o.opening.round,
                window=o.opening.panel,
            )
            keep.append((c[0] - w / 2, c[1] - h / 2, c[0] + w / 2, c[1] + h / 2))
            if o.opening.kind == "display" and self.pane:
                self._pane_pocket(lid, shell, o, z_rim, lt)
                keep.append(
                    (
                        c[0] - w / 2 - 4,
                        c[1] - h / 2 - 4,
                        c[0] + w / 2 + 4,
                        c[1] + h / 2 + 4,
                    )
                )
            if o.opening.kind == "button" and top - o.position[2] > lt + 0.6:
                from ..hardware import ButtonCap

                shell.parts[f"cap_{o.key}"] = ButtonCap(
                    diameter=5.0, reach=round(top - o.position[2], 3), lid=lt
                )
        for x, y in pillars:
            r = self.pillar_r + 1.0
            keep.append((x - r, y - r, x + r, y + r))
        if self.label is not None:
            lw_, lh = min(W * 0.5, 50.0), min(D * 0.25, 14.0)
            ly = -D / 2.0 + lh / 2.0 + 3.0
            label_recess(lid, (0.0, ly, top), lw_, lh, text=self.label)
            keep.append((-lw_ / 2, ly - lh / 2, lw_ / 2, ly + lh / 2))
        if self.vents != "none":
            vent_cut(
                lid,
                (0.0, 0.0, top),
                (0, 0, 1),
                (1, 0, 0),
                W - 6.0,
                D - 6.0,
                lt,
                pattern=self.vents,
                keepouts=keep,
            )
        lid.paint(LID_GREY)
        under = lid.add_anchor(make_anchor("underside", (0.0, 0.0, z_rim), z_down=True))
        lid.add_interface(PlaneFace(name="underside"), under)
        return lid


def clip_din(
    part: Any, length: float, profile: str = "TS35x7.5", strain: float = 0.02
) -> Any:
    """A TS35 rail clip on the back face (z = 0, the clip below it): a fixed
    hook on +Y and a sprung latch on -Y, 0.2 mm clearance each side
    (35.4 mm span) and 0.2 mm over the rail flange.

    The latch is a cantilever along X (1.5 mm thick, deflecting in Y) whose
    lip overlaps the flange by 1.5 mm and has a 30 deg lead-in ramp, so the
    device rocks onto the rail and snaps; its length follows the cantilever
    strain ``1.5 t y / L^2 <= strain`` (2 % for PLA / PETG, 4 % for PA).
    ``din`` (``DinClip``, +Z down) is on the back face. Raises ``FitError``
    when the back is too short for the latch.

    Estimated: hook / lip thicknesses (1.5 / 1.2 mm) and the anchor block."""
    from ..hardware import DIN_RAILS

    tr = DIN_RAILS[profile]["t"]
    yi = (DIN_RAILS[profile]["w"] + 0.4) / 2.0
    z_fl = -(tr + 0.2)  # just under the rail flange
    tb, over = 1.5, 1.5
    lip_h = over / math.tan(math.radians(30.0))
    L = math.ceil(math.sqrt(1.5 * tb * over / strain) * 2.0) / 2.0
    Lc = min(length - 4.0, 60.0)
    if L + 3.0 > Lc:
        raise FitError(
            f"DIN latch needs {L + 3.0:.1f} mm of back ({L} mm cantilever at {strain:.0%} strain), "
            f"the part has {Lc:.1f}"
        )
    # fixed hook (+Y)
    box(part, (-Lc / 2, yi, z_fl - 1.2), (Lc / 2, yi + 1.5, 0.01))
    box(part, (-Lc / 2, yi - over, z_fl - 1.2), (Lc / 2, yi + 0.01, z_fl))
    # latch (-Y): anchor block + free cantilever (0.6 mm off the back) + ramped lip
    zb = z_fl - lip_h
    box(part, (-L / 2 - 3.0, -yi - tb, zb), (-L / 2 + 0.01, -yi, 0.01))
    box(part, (-L / 2, -yi - tb, zb), (L / 2, -yi, -0.6))
    sk = plane(part, (L / 2, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    lip = rounded_polygon(
        sk, [(-yi, z_fl), (-yi + over, z_fl), (-yi, zb)], (0.0, 0.0, 0.0)
    )
    part.add_operation(Extrusion(lip, 0.0, -6.0))
    part.din_clip = dict(span=2 * yi, latch_length=L, strain=1.5 * tb * over / L**2)
    a = part.add_anchor(make_anchor("din", (0.0, 0.0, 0.0), z_down=True))
    return part.add_interface(DinClip(profile=profile), a)


__all__ = [
    "PrintedShell",
    "clip_din",
    "corner_supports",
    "cut_side_openings",
    "wall_frame",
]
