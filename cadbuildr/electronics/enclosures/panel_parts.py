"""Panel-mount parts: rocker / toggle switches, a panel USB-C socket, an IEC
C14 inlet, a panel DC jack, a potentiometer — each with the wall cut-out it
needs (its real shape: round, rectangular, stadium, or the keyed C14
outline), the wall thickness it clamps, and a ``PanelMountSeat`` that mates
the wall's ``PanelMountHole``.

Frame of a part: ``seat`` at the origin = the underside of its bezel / nut
flange, +Z along the body **into** the wall; the bezel is on the -Z side
(outside), the body on the +Z side (inside). An enclosure cuts the hole and
connects the part: ``Enclosure(..., panel_parts=[("+x", "rocker-kcd1")])``.

Sources: bush threads M6 x 0.75 (mini toggle), M7 x 0.75 (16 mm pot), M8 x
0.75 (panel DC jack) take the usual +0.2 mm clearance holes; the IEC 60320
C14 snap-in cut-out 27.8 x 19.8 mm is the common value of snap-in inlet
datasheets (e.g. Schurter 6100-3).

Estimated: the C14 cut-out corner chamfers (4 mm), the KCD1 rocker cut-out
(19.2 x 12.9) and bezel, the USB-C panel socket's stadium cut-out (10.0 x
4.4) and 2 x M3 flange holes at 23 mm, the C14 pin blades (1.5 x 4 mm),
every bezel size, and the bodies
behind the wall, which are *envelopes* (keep-out boxes of the switch / socket
body), not detailed models.
"""

from __future__ import annotations

import math
from typing import Any, ClassVar, Sequence

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Line,
    Part,
    Point,
    Polygon,
    Sketch,
    make_anchor,
)
from cadbuildr.foundation.interfaces import Interface, mate_rule
from cadbuildr.foundation.library import OneOf
from cadbuildr.electronics._library import part  # ids electronics.enclosures:<Class>

from .errors import EnclosureError
from .features import box, cylinders, plane, rrect

# kind -> cut-out spec (shape, w, h[, extra]), bezel (w, h, thickness),
# body envelope (w, h, depth) behind the wall, max wall, colour, BOM text.
PANEL_PARTS: dict = {
    "rocker-kcd1": dict(
        cut=("rect", 19.2, 12.9, 0.5),
        bezel=(21.0, 15.0, 2.0),
        body=(18.5, 12.5, 18.0),
        max_wall=3.0,
        color="#1f1f22",
        bom="KCD1 rocker switch, 2-pin",
    ),
    "toggle-mts": dict(
        cut=("round", 6.2, 6.2),
        bezel=(9.5, 9.5, 2.0),
        body=(13.0, 8.0, 10.0),
        max_wall=6.0,
        color="#b8bcc2",
        bom="MTS-102 mini toggle switch, M6 x 0.75 bush",
    ),
    "usb-c-panel": dict(
        cut=("stadium", 10.0, 4.4),
        bezel=(30.0, 12.0, 2.5),
        body=(11.0, 5.0, 18.0),
        max_wall=4.0,
        color="#2b2d31",
        bom="Panel-mount USB-C socket, 2 x M3 flange",
        screws=(23.0, "M3"),
    ),
    "iec-c14": dict(
        cut=("c14", 27.8, 19.8, 4.0),
        bezel=(32.0, 23.0, 3.0),
        body=(27.0, 19.5, 22.0),
        max_wall=3.0,
        color="#1f1f22",
        bom="IEC 60320 C14 snap-in inlet",
    ),
    "dc-jack-panel": dict(
        cut=("round", 8.2, 8.2),
        bezel=(10.0, 10.0, 2.0),
        body=(9.0, 9.0, 14.0),
        max_wall=5.0,
        color="#2b2d31",
        bom="Panel DC jack 5.5 x 2.1, M8 x 0.75",
    ),
    "pot-16mm": dict(
        cut=("round", 7.2, 7.2),
        bezel=(14.0, 14.0, 12.0),
        body=(16.0, 16.0, 9.0),
        max_wall=5.0,
        color="#3a3d42",
        bom="16 mm potentiometer + knob, M7 x 0.75 bush",
    ),
}


def _polygon(sketch: Sketch, pts: Sequence[tuple]) -> Any:
    p = [Point(sketch, float(x), float(y)) for x, y in pts]
    return Polygon(lines=[Line(p[i], p[(i + 1) % len(p)]) for i in range(len(p))])


def c14_outline(w: float, h: float, chamfer: float) -> list:
    """The keyed IEC C14 outline: a rectangle with its two top corners chamfered."""
    return [
        (-w / 2, -h / 2),
        (w / 2, -h / 2),
        (w / 2, h / 2 - chamfer),
        (w / 2 - chamfer, h / 2),
        (-w / 2 + chamfer, h / 2),
        (-w / 2, h / 2 - chamfer),
    ]


def cutout_shape(sketch: Sketch, cut: Sequence[Any], grow: float = 0.0) -> Any:
    """The 2D cut-out of a panel part on ``sketch`` (centred), grown by ``grow`` per side."""
    shape, w, h = cut[0], float(cut[1]) + 2 * grow, float(cut[2]) + 2 * grow
    if shape == "round":
        return Circle(Point(sketch, 0.0, 0.0), w / 2.0)
    if shape == "rect":
        return rrect(sketch, 0.0, 0.0, w, h, float(cut[3]) if len(cut) > 3 else 0.0)
    if shape == "stadium":
        return rrect(sketch, 0.0, 0.0, w, h, h / 2.0)
    if shape == "c14":
        return _polygon(
            sketch, c14_outline(w, h, float(cut[3]) + grow * (math.sqrt(2) - 1))
        )
    raise EnclosureError(f"unknown cut-out shape {shape!r}")


class PanelMountHole(Interface):
    """A wall cut-out for a panel-mount part (+Z out of the wall's outer face)."""

    PARAMS = ("kind", "wall")
    ROLE = "female"


class PanelMountSeat(Interface):
    """Underside of a panel-mount part's bezel (+Z along its body, into the wall)."""

    PARAMS = ("kind", "max_wall")
    ROLE = "male"


@mate_rule(PanelMountSeat, PanelMountHole, equal=["kind"])
def part_in_panel(seat, hole, ctx):
    """A panel-mount part through the cut-out made for it."""
    if seat.max_wall is not None and hole.wall is not None:
        ctx.require(
            float(hole.wall) <= float(seat.max_wall) + 1e-6,
            f"wall {hole.wall} mm is thicker than a {seat.kind} clamps ({seat.max_wall} mm)",
        )
    return None


@part(
    category="Hardware/Panel mount",
    name="Panel-mount part",
    standard="Switches, sockets and inlets for enclosure walls",
    configurations={
        "Rocker switch": dict(kind="rocker-kcd1"),
        "IEC C14 inlet": dict(kind="iec-c14"),
        "Panel USB-C": dict(kind="usb-c-panel"),
    },
)
class PanelMountPart(Part):
    """A switch / socket / inlet mounted through a wall: bezel outside, the
    neck through the cut-out (its exact shape), the body envelope inside,
    and its front detail (rocker paddle, C14 pin recess with three pins,
    USB-C mouth, toggle lever, pot shaft).

    Example::

        from cadbuildr.electronics.enclosures import PanelMountPart

        PanelMountPart(kind="rocker-kcd1")

    Interfaces (default inputs, mm): ``seat`` PanelMountSeat at (0, 0, 0),
    facing +Z.

    Args:
        kind: the part family (PANEL_PARTS).
    """

    KINDS: ClassVar[dict] = PANEL_PARTS

    def __init__(self, kind: OneOf[PANEL_PARTS] = "rocker-kcd1"):
        if kind not in self.KINDS:
            raise EnclosureError(
                f"Unknown panel part {kind!r}; pick one of {list(self.KINDS)}"
            )
        p = self.KINDS[kind]
        self.kind, self.spec = kind, p
        bw, bh, bt = p["bezel"]
        w, h, d = p["body"]
        cut, mw = p["cut"], p["max_wall"]
        front = plane(self, (0.0, 0.0, 0.0), (0, 0, -1), (1, 0, 0))  # sketch facing out
        # bezel: the cut-out outline grown 1.5-2.5 mm, outside the wall
        grow = max((bw - float(cut[1])) / 2.0, 1.0)
        if cut[0] in ("round",):
            self.add_operation(Extrusion(Circle(Point(front, 0.0, 0.0), bw / 2.0), bt))
        elif kind == "usb-c-panel":
            self.add_operation(Extrusion(rrect(front, 0.0, 0.0, bw, bh, 2.0), bt))
        else:
            self.add_operation(Extrusion(cutout_shape(front, cut, grow), bt))
        # neck through the wall: the exact cut-out less 0.1 mm
        back = plane(self, (0.0, 0.0, 0.0), (0, 0, 1), (1, 0, 0))
        self.add_operation(Extrusion(cutout_shape(back, cut, -0.1), mw))
        box(self, (-w / 2, -h / 2, mw - 0.01), (w / 2, h / 2, d))  # body envelope
        self._front_detail(kind, p, bt)
        self.paint(p["color"])
        seat = self.add_anchor(make_anchor("seat", (0.0, 0.0, 0.0)))
        self.add_interface(PanelMountSeat(kind=kind, max_wall=mw), seat)
        self.add_anchor(make_anchor("front", (0.0, 0.0, -bt), z_down=True))

    def _front_detail(self, kind: str, p: dict, bt: float) -> None:
        if kind == "iec-c14":  # keyed pin recess with three pins (IEC 60320 C14 face)
            w, h = 24.0, 16.0
            sk = plane(self, (0.0, 0.0, -bt), (0, 0, -1), (1, 0, 0))
            self.add_operation(
                Extrusion(_polygon(sk, c14_outline(w, h, 3.2)), 0.01, -9.0, cut=True)
            )
            for x, y in ((-7.0, -2.0), (7.0, -2.0), (0.0, 2.5)):
                box(
                    self,
                    (x - 0.75, y - 2.0, -bt + 1.5),
                    (x + 0.75, y + 2.0, -bt + 9.01),
                )
        elif kind == "rocker-kcd1":  # tilted paddle
            box(self, (-7.5, -5.5, -bt - 3.0), (7.5, 5.5, -bt + 0.01))
        elif (
            kind == "usb-c-panel"
        ):  # mouth (USB Type-C receptacle 8.94 x 3.26) and flange screws
            sk = plane(self, (0.0, 0.0, -bt), (0, 0, -1), (1, 0, 0))
            self.add_operation(
                Extrusion(rrect(sk, 0.0, 0.0, 8.94, 3.26, 1.6), 0.01, -6.0, cut=True)
            )
            pitch, size = p["screws"]
            cylinders(
                self,
                [(-pitch / 2, 0.0), (pitch / 2, 0.0)],
                1.7,
                -bt - 0.01,
                0.01,
                cut=True,
            )
        elif kind == "toggle-mts":  # lever
            cylinders(self, [(0.0, 0.0)], 1.5, -bt - 10.0, -bt + 0.01)
        elif kind == "pot-16mm":  # shaft (6 mm) under the knob
            cylinders(self, [(0.0, 0.0)], 3.0, -bt - 3.0, -bt + 0.01)
        elif kind == "dc-jack-panel":  # socket bore 5.5 mm
            cylinders(self, [(0.0, 0.0)], 2.75, -bt - 0.01, 6.0, cut=True)

    def bom_line(self) -> dict:
        return {"item": self.spec["bom"], "category": "Panel hardware"}


__all__ = [
    "PANEL_PARTS",
    "PanelMountHole",
    "PanelMountPart",
    "PanelMountSeat",
    "c14_outline",
    "cutout_shape",
]
