"""Bought plastic holders for loose cylindrical cells (the open black
"2 x 18650" tray with spring contacts and wire leads).

Frame: tray centred, floor underside on ``z = 0`` (``bottom``), cells lying
along X side by side, the leads leaving the -X end.

Sources:
- Open Duck Mini v2 ``holder.stl`` (the designer's model of the upstream
  holder, measured): 76.0 x 41.0 x 20.0 mm.
- Generic 2 x 18650 series holder with leads
  (https://www.tinytronics.nl/en/2x-18650-battery-holder-with-loose-wires):
  77 x 42 x 20 mm, mounting holes, series wired, 15 g. Parts Express
  140-781 (https://www.parts-express.com/18650-Dual-Battery-Holder-with-Leads-140-781):
  ~75 x 39 x 20 mm, two countersunk 3 mm screw holes.

Estimated: wall / floor / divider thickness (1.2 / 1.5 / 0.6), hole positions
(on the long axis, 50 mm apart, 3.2 mm countersunk; the divider is broken
around them for the screw heads), lead exit position.
"""

from __future__ import annotations

from typing import ClassVar, Dict

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.interfaces import ScrewHole
from cadbuildr.foundation.library import OneOf
from cadbuildr.electronics._library import part  # ids electronics.batteries:<Class>

from .._shapes import box, cyl, face, hole, port
from ..purchase import Purchase, bom_of
from .cells import cylindrical_envelope
from .errors import UnknownCellError

__all__ = ["WIRED_HOLDERS", "WiredCellHolder"]

WIRED_HOLDERS: Dict[str, Dict] = {
    "2 x 18650 series": dict(
        cell="18650",
        count=2,
        series=True,
        outline=(76.0, 41.0, 20.0),
        hole_pitch=50.0,
        purchase=Purchase(
            part_number="PRT-12900",
            designation="Battery holder 2 x 18650 with wire leads",
            manufacturer="SparkFun",
            vendor="SparkFun",
            url="https://www.sparkfun.com/battery-holder-2x18650-wire-leads.html",
            unit_cost=1.95,
            mass_g=15.0,
            sources=(
                "https://www.tinytronics.nl/en/2x-18650-battery-holder-with-loose-wires",
            ),
            category="Batteries/Holders",
            extra={
                "note": "check the listing wires the cells in series (the Open Duck upstream holder does)"
            },
        ),
    ),
}


@part(
    category="Batteries",
    name="Wired cell holder",
    standard="Open plastic holder for loose cylindrical cells, spring contacts, wire leads",
    configurations={k: dict(model=k) for k in WIRED_HOLDERS},
)
class WiredCellHolder(Part):
    """Bought open cell holder (e.g. 2 x 18650 in series with leads).

    Interfaces: ``bottom`` (``PlaneFace``, -Z: it lies on a shelf);
    ``mount_1`` / ``mount_2`` ``ScrewHole(M3)`` on the floor top (the screw
    goes down through the floor, group ``mount``); ``leads``
    ``ConnectorPort`` kind ``wire-pair`` at the -X end, where the battery
    lead starts; ``cell_<n>`` anchors on each cell axis (at its -X end).
    ``self.voltage`` nominal pack voltage.

    Example::

        from cadbuildr.electronics.batteries import WiredCellHolder

        WiredCellHolder(model="2 x 18650 series")

    Args:
        model: ``WIRED_HOLDERS`` key.
        with_cells: draw the cells in it (envelopes from the cell catalogue).
    """

    TABLE: ClassVar[Dict] = WIRED_HOLDERS

    def __init__(
        self, model: OneOf[WIRED_HOLDERS] = "2 x 18650 series", with_cells: bool = True
    ):
        if model not in self.TABLE:
            raise UnknownCellError(f"Unknown holder {model!r}; pick {list(self.TABLE)}")
        h = self.TABLE[model]
        L, W, H = h["outline"]
        floor, wall = 1.5, 1.2
        n = int(h["count"])
        d, ln = cylindrical_envelope(h["cell"])
        rib, gap = 0.6, 0.2  # thin divider, clearance to each cell
        # cell axes: side by side, clear of the divider(s) by ``gap``
        step = d + rib + 2.0 * gap
        hp = h["hole_pitch"] / 2.0
        box(self, 0.0, 0.0, L, W, 0.0, floor, r=1.5)
        for sx in (-1, 1):  # contact end walls
            box(self, sx * (L / 2.0 - 2.0), 0.0, 4.0, W, floor - 0.01, H, r=1.0)
        for sy in (-1, 1):  # side walls, low
            box(
                self,
                0.0,
                sy * (W - wall) / 2.0,
                L,
                wall,
                floor - 0.01,
                floor + d * 0.55,
            )
        # divider(s) between cells, broken around the screw holes (head room)
        edges = [
            -L / 2.0 + 4.0,
            -hp - 4.0,
            -hp + 4.0,
            hp - 4.0,
            hp + 4.0,
            L / 2.0 - 4.0,
        ]
        for i in range(1, n):
            y = (i - n / 2.0) * step
            for x0, x1 in zip(edges[::2], edges[1::2]):
                box(
                    self,
                    (x0 + x1) / 2.0,
                    y,
                    x1 - x0,
                    rib,
                    floor - 0.01,
                    floor + d * 0.55,
                )
        for x in (-hp, hp):
            hole(self, x, 0.0, 3.2, 0.0, floor)
            cyl(self, x, 0.0, 6.0, floor - 0.6, floor + 0.01, cut=True)  # countersink
        self.paint("#1c1c1f")
        self.model, self.cell, self.count = model, h["cell"], n
        self.voltage = 3.6 * n if h["series"] else 3.6
        centres = [(i - (n - 1) / 2.0) * step for i in range(n)]
        if centres[-1] + d / 2.0 > W / 2.0 - wall:
            raise UnknownCellError(
                f"{n} x {h['cell']} cells do not fit a {W} mm wide holder"
            )
        if with_cells:
            for y in centres:
                cyl(self, y, floor + d / 2.0, d, -ln / 2.0, ln / 2.0, plane="yz")
        face(self, "bottom", (0.0, 0.0, 0.0), z_axis=(0.0, 0.0, -1.0))
        for i, x in enumerate((-hp, hp), start=1):
            a = self.add_anchor(make_anchor(f"mount_{i}", (x, 0.0, floor)))
            self.add_interface(
                ScrewHole(size="M3", depth=floor, drilled=True), a, group="mount"
            )
        for i, y in enumerate(centres, start=1):
            self.add_anchor(
                make_anchor(
                    f"cell_{i}",
                    (-ln / 2.0, y, floor + d / 2.0),
                    z_axis=(1.0, 0.0, 0.0),
                    x_axis=(0.0, 1.0, 0.0),
                )
            )
        port(
            self,
            "leads",
            "wire-pair",
            6.0,
            2.0,
            (-L / 2.0, 0.0, floor + 3.0),
            (-1.0, 0.0, 0.0),
        )
        self.size = (L, W, H)

    def __bom__(self):
        return bom_of(self.TABLE[self.model]["purchase"])
