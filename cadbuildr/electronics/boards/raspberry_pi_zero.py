"""Raspberry Pi Zero (W) and Zero 2 W, assembled from the component library.

From the Zero 2 W mechanical drawing
(https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-mechanical-drawing.pdf),
which the Zero / Zero W share: 65 x 30 mm with 3 mm corner radii (true
arcs), four M2.5 holes 3.5 mm in from each edge (58 x 23 mm rectangle), the
2x20 GPIO header centred 29 mm right of the left holes, and along the
bottom edge mini-HDMI at 12.4 mm, micro-USB (data) at 41.4 mm and
micro-USB (power) at 54 mm from the left edge; microSD on the left edge,
the 22-pin camera FPC on the right edge.

Estimated: SoC / camera-FPC / LED positions (not dimensioned).
"""

from __future__ import annotations

from cadbuildr.foundation.library import assembly

from ..components import (
    CeramicCapacitor,
    FPCConnector,
    HDMIConnector,
    LED,
    MicroSDSocket,
    PinHeader,
    QFP,
    USBMicroB,
)
from ..outline import rounded_rect
from ..pcb import PCB
from ..purchase import Purchase, bom_of

WIDTH = 65.0
HEIGHT = 30.0
_HW, _HH, _C = WIDTH / 2.0, HEIGHT / 2.0, 3.0
_OUTLINE = rounded_rect(WIDTH, HEIGHT, _C)


@assembly(
    category="Boards/Raspberry Pi",
    name="Raspberry Pi Zero",
    standard="65 x 30 mm, 58 x 23 mm M2.5 holes",
)
class RaspberryPiZero(PCB):
    """A Pi-Zero-class board populated from the PCB component library."""

    def __init__(self, name: str = "RaspberryPiZero"):
        super().__init__(WIDTH, HEIGHT, color="green", name=name, outline=_OUTLINE)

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

        # --- 22-pin 0.5 mm camera FPC on the right edge, cable from +X ---
        self.place(FPCConnector(22, 0.5), ref="J-CAM", x=_HW - 2.1, y=0.0, rotation=90)
        # --- activity LED ---
        self.place(LED("green", diameter=3.0), ref="D-ACT", x=24.0, y=-6.0)

        # --- mounting holes: 3.5 mm from each edge ---
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * (_HW - 3.5), sy * (_HH - 3.5), diameter=2.75)


@assembly(
    category="Boards/Raspberry Pi",
    name="Raspberry Pi Zero 2 W",
    standard="65 x 30 mm, 58 x 23 mm M2.5 holes (Zero 2 W mechanical drawing)",
)
class RaspberryPiZero2W(RaspberryPiZero):
    """Raspberry Pi Zero 2 W: the Zero outline, holes and connectors with the
    RP3A0 system-in-package (stand-in) in place of the BCM2835."""

    def __init__(self):
        super().__init__(name="RaspberryPiZero2W")

    PURCHASE = Purchase(
        part_number="SC0510",
        designation="Raspberry Pi Zero 2 W (RP3A0, 512 MB, Wi-Fi / BT)",
        manufacturer="Raspberry Pi Ltd",
        vendor="Adafruit",
        sku="5291",
        url="https://www.adafruit.com/product/5291",
        unit_cost=19.05,
        mass_g=10.0,
        sources=(
            "https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-mechanical-drawing.pdf",
        ),
        category="Boards/Raspberry Pi",
        extra={
            "mass_note": "estimate",
            "alt_us": "SparkFun DEV-18713 $19.00, PiShop $17.25",
        },
    )

    def __bom__(self):
        return bom_of(self.PURCHASE, explode=False)


__all__ = ["RaspberryPiZero", "RaspberryPiZero2W"]
