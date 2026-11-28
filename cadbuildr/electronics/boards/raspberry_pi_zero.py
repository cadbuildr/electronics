"""A stylised Raspberry Pi Zero (W / 2 W), assembled from the component library.

65 x 30 mm with 3 mm corner radii (approximated by chamfers), four M2.5
holes 3.5 mm in from each edge (58 x 23 mm rectangle), the unpopulated
2x20 GPIO header along the top edge, and mini-HDMI + two micro-USB along the
bottom edge, microSD on the left edge.
"""

from __future__ import annotations

from cadbuildr.foundation.library import assembly

from ..components import (
    CeramicCapacitor,
    HDMIConnector,
    LED,
    MicroSDSocket,
    PinHeader,
    QFP,
    USBMicroB,
)
from ..pcb import PCB

WIDTH = 65.0
HEIGHT = 30.0
_HW, _HH, _C = WIDTH / 2.0, HEIGHT / 2.0, 3.0

_OUTLINE = [
    (-_HW + _C, -_HH),
    (_HW - _C, -_HH),
    (_HW, -_HH + _C),
    (_HW, _HH - _C),
    (_HW - _C, _HH),
    (-_HW + _C, _HH),
    (-_HW, _HH - _C),
    (-_HW, -_HH + _C),
]


@assembly(
    category="Boards/Raspberry Pi",
    name="Raspberry Pi Zero",
    standard="65 x 30 mm, 58 x 23 mm M2.5 holes",
)
class RaspberryPiZero(PCB):
    """A Pi-Zero-class board populated from the PCB component library."""

    def __init__(self):
        super().__init__(
            WIDTH, HEIGHT, color="green", name="RaspberryPiZero", outline=_OUTLINE
        )

        # --- 40-pin GPIO header along the top edge, between the holes ---
        self.place(PinHeader(positions=20, rows=2), ref="J8", x=0.0, y=11.5)

        # --- SoC (BGA stand-in) + decoupling ---
        self.place(QFP(64, pitch=0.5, body=12.0), ref="U1", x=-6.0, y=-1.0)
        self.place(CeramicCapacitor("100n"), ref="C1", x=6.0, y=1.0)

        # --- bottom-edge I/O: mini-HDMI, USB (data), USB (power) ---
        self.place(HDMIConnector("mini"), ref="J-HDMI", x=-20.1, y=-11.25, rotation=180)
        self.place(USBMicroB(), ref="J-USB", x=8.9, y=-12.5, rotation=180)
        self.place(USBMicroB(), ref="J-PWR", x=21.5, y=-12.5, rotation=180)

        # --- microSD on the left edge (card goes in from -X) ---
        self.place(MicroSDSocket(), ref="J-SD", x=-25.0, y=-1.0, rotation=-90)

        # --- activity LED ---
        self.place(LED("green", diameter=3.0), ref="D-ACT", x=27.0, y=-4.0)

        # --- mounting holes: 3.5 mm from each edge ---
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * (_HW - 3.5), sy * (_HH - 3.5), diameter=2.75)


__all__ = ["RaspberryPiZero"]
