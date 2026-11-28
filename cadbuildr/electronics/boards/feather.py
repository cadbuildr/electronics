"""A stylised Adafruit Feather, assembled from the component library.

The Feather form factor (Adafruit "Feather Specification",
https://learn.adafruit.com/adafruit-feather/feather-specification):
50.8 x 22.86 mm, a 16-pin and a 12-pin 0.1" row 0.8" apart along the long
edges, USB on the left end next to the LiPo JST-PH, four 2.5 mm holes on a
45.72 x 17.78 mm rectangle (0.1" in from the corners). The MCU varies by
board (32u4, M0, M4, ESP32-S3, RP2040); ``mcu`` picks the package.

Estimated: the 2.54 mm corner radius (arcs) and the population positions.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import OneOf, assembly

from ..components import (
    CeramicCapacitor,
    JSTConnector,
    LED,
    PinHeader,
    QFP,
    TactileButton,
    USBMicroB,
    USBTypeC,
)
from ..errors import ElectronicsError
from ..pcb import PCB

WIDTH = 50.8
HEIGHT = 22.86


@assembly(
    category="Boards/Feather",
    name="Adafruit Feather",
    standard="Feather form factor, 50.8 x 22.86 mm",
)
class Feather(PCB):
    """A Feather-format board.

    Args:
        mcu: the variant (sets the MCU package and the USB connector).
    """

    VARIANTS: ClassVar[dict] = {
        "32u4": dict(pins=44, pitch=0.8, body=10.0, usb="micro-b"),
        "M0": dict(pins=48, pitch=0.5, body=7.0, usb="micro-b"),
        "RP2040": dict(pins=56, pitch=0.4, body=7.0, usb="usb-c"),
        "ESP32-S3": dict(pins=56, pitch=0.4, body=7.0, usb="usb-c"),
    }

    def __init__(self, mcu: OneOf[VARIANTS] = "RP2040"):
        if mcu not in self.VARIANTS:
            raise ElectronicsError(
                f"Unknown Feather variant {mcu!r}; pick {list(self.VARIANTS)}"
            )
        v = self.VARIANTS[mcu]
        super().__init__(
            WIDTH, HEIGHT, color="black", name=f"Feather {mcu}", corner_radius=2.54
        )
        self.mcu = mcu

        # --- USB on the left end (mouth out of -X) + LiPo JST-PH beside it ---
        usb = USBTypeC() if v["usb"] == "usb-c" else USBMicroB()
        self.place(usb, ref="J-USB", x=-22.0, y=0.0, rotation=90)
        self.place(JSTConnector("PH", 2), ref="J-BAT", x=-14.0, y=5.0, rotation=90)

        # --- the two header rows (16 on one edge, 12 right-aligned on the other) ---
        self.place(PinHeader(positions=16), ref="J1", x=0.0, y=-10.16)
        self.place(PinHeader(positions=12), ref="J2", x=5.08, y=10.16)

        # --- MCU, reset, status LED, decoupling ---
        self.place(
            QFP(v["pins"], pitch=v["pitch"], body=v["body"]), ref="U1", x=3.0, y=0.0
        )
        self.place(TactileButton(), ref="SW-RST", x=17.5, y=0.0)
        self.place(LED("red", diameter=3.0), ref="D13", x=-13.0, y=-4.0)
        self.place(CeramicCapacitor("100n"), ref="C1", x=-6.0, y=-4.5)

        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * 22.86, sy * 8.89, diameter=2.5, screw="M2.5")


__all__ = ["Feather"]
