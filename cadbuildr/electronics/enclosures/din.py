"""Modular DIN-rail housing (the EN 43880 "step" profile of breakers,
relays and power supplies): N modules of 17.5 mm wide, 90 mm tall at the
rail, a 45 mm tall front step with a label window, terminal openings top and
bottom, and a TS35 clip on the back.

Frame: back face on z = 0 (against the rail), +Z out toward the operator,
+Y up along the cabinet, +X along the rail. ``din`` (``DinClip``, +Z down at
the back) clips on a ``DinRail``'s ``front``; ``front`` (``PlaneFace``) is
the front-step face; ``pcb_seat`` (``PlaneFace``, +Z) is where a board lies
inside, against the back wall.

Profile dimensions follow the common EN 43880 size 1 outline (90 / 45 mm,
44 mm to the step, 58 mm deep); module width 17.5 mm, housing width
``N * 17.5 - 0.5`` so neighbours do not bind.
"""

from __future__ import annotations

from typing import Any, ClassVar

from cadbuildr.foundation import Extrusion, Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import Num, OneOf
from cadbuildr.electronics._library import part  # ids electronics.enclosures:<Class>

from .errors import EnclosureError
from .features import box, plane, rrect
from .styles.printed import clip_din

MODULE = 17.5
DIN_PROFILES = {
    "EN 43880 size 1": dict(height=90.0, step_h=45.0, step_z=44.0, depth=58.0),
    "EN 43880 size 2": dict(height=90.0, step_h=45.0, step_z=44.0, depth=70.0),
}


def _profile(sketch: Any, pts) -> Any:
    sketch.pencil.move_to(*pts[0])
    for p in pts[1:]:
        sketch.pencil.line_to(*p)
    return sketch.pencil.close()


@part(
    category="DIN rail",
    name="Modular DIN housing",
    standard="EN 43880 step profile, 17.5 mm modules",
    configurations={
        "1 module": dict(modules=1),
        "2 modules": dict(modules=2),
        "4 modules": dict(modules=4),
    },
)
class DinHousing(Part):
    """Modular DIN-rail housing (hollow shell, terminal openings, label window).

    Example::

        from cadbuildr.electronics.enclosures import DinHousing

        DinHousing(modules=1)

    Interfaces (default inputs, mm): ``din`` DinClip at (0, 0, 0), facing -Z;
    ``front`` PlaneFace at (0, 0, 58), facing +Z; ``pcb_seat`` PlaneFace at (0,
    0, 1.6), facing +Z.

    Args:
        modules: width in 17.5 mm modules.
        profile: outline size.
        wall: shell wall thickness.
        terminals: terminal openings per side (top and bottom), 0 = none.
    """

    PROFILES: ClassVar[dict] = DIN_PROFILES

    def __init__(
        self,
        modules: Num(min=1, max=12, step=1, unit=None, integer=True) = 2,
        profile: OneOf[DIN_PROFILES] = "EN 43880 size 1",
        wall: Num(min=1, max=4, step=0.2) = 1.6,
        terminals: Num(min=0, max=12, step=1, unit=None, integer=True) = 2,
    ):
        modules = int(modules)
        if modules < 1:
            raise EnclosureError("modules must be >= 1")
        if profile not in self.PROFILES:
            raise EnclosureError(
                f"Unknown DIN profile {profile!r}; pick {list(self.PROFILES)}"
            )
        p = self.PROFILES[profile]
        H, sh, sz, dep = p["height"], p["step_h"], p["step_z"], p["depth"]
        t = float(wall)
        width = modules * MODULE - 0.5
        if terminals and width / int(terminals) < 5.5:
            raise EnclosureError(f"{terminals} terminals do not fit in {width:.1f} mm")
        self.modules, self.width, self.profile = modules, width, profile
        outer = [
            (-H / 2, 0.0),
            (H / 2, 0.0),
            (H / 2, sz),
            (sh / 2, sz),
            (sh / 2, dep),
            (-sh / 2, dep),
            (-sh / 2, sz),
            (-H / 2, sz),
        ]
        inner = [
            (-H / 2 + t, t),
            (H / 2 - t, t),
            (H / 2 - t, sz - t),
            (sh / 2 - t, sz - t),
            (sh / 2 - t, dep - t),
            (-sh / 2 + t, dep - t),
            (-sh / 2 + t, sz - t),
            (-H / 2 + t, sz - t),
        ]
        # profile in the YZ plane (sketch x = Y, sketch y = Z), extruded along X
        s = plane(self, (-width / 2, 0.0, 0.0), (1, 0, 0), (0, 1, 0))
        self.add_operation(Extrusion(_profile(s, outer), width))
        s2 = plane(self, (-width / 2 + t, 0.0, 0.0), (1, 0, 0), (0, 1, 0))
        self.add_operation(Extrusion(_profile(s2, inner), width - 2 * t, cut=True))
        # terminal openings (screw access from the front, wire entry top / bottom)
        n = int(terminals)
        if n:
            pitch = width / n
            for i in range(n):
                x = -width / 2 + pitch * (i + 0.5)
                for sy in (1.0, -1.0):
                    y0, y1 = sorted((sy * (H / 2 - t - 0.5), sy * (H / 2 + 0.5)))
                    box(
                        self,
                        (x - pitch * 0.3, y0, 8.0),
                        (x + pitch * 0.3, y1, 18.0),
                        cut=True,
                    )
                    fy = sy * (H / 2 - 6.0)
                    box(
                        self,
                        (x - 1.6, fy - 1.6, sz - t - 0.5),
                        (x + 1.6, fy + 1.6, sz + 0.5),
                        cut=True,
                    )
        # label window on the front step
        lw, lh = width - 3.0, min(sh * 0.4, 16.0)
        sk = plane(self, (0.0, 0.0, dep), (0, 0, 1), (1, 0, 0))
        self.add_operation(
            Extrusion(
                rrect(sk, 0.0, sh / 2 - lh / 2 - 3.0, lw, lh, 1.0), 0.01, -0.5, cut=True
            )
        )
        self.paint("#e9e7e1")
        clip_din(self, width, strain=0.04)  # PA housing: 4 % allowable strain
        self.add_interface(
            PlaneFace(name="front"),
            self.add_anchor(make_anchor("front", (0.0, 0.0, dep))),
        )
        seat = self.add_anchor(make_anchor("pcb_seat", (0.0, 0.0, t)))
        self.add_interface(PlaneFace(name="pcb_seat"), seat)
        self.inner = (width - 2 * t, H - 2 * t)

    def bom_line(self) -> dict:
        return {
            "item": f"DIN housing {self.modules} module(s), {self.profile}",
            "category": "DIN rail",
        }


__all__ = ["DIN_PROFILES", "DinHousing", "MODULE"]
