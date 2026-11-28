"""Raspberry Pi Pico and Pico W, assembled from the component library.

From the Pico datasheet, chapter 2 "Mechanical specification"
(https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf) and the Pico W
datasheet (https://datasheets.raspberrypi.com/picow/pico-w-datasheet.pdf,
same outline and pin-out):

* 51 x 21 mm, 1 mm thick;
* 40 castellated / through-hole pins on a 2.54 mm grid, 1 mm holes, the two
  rows 17.78 mm apart (1.61 mm from the long edges), 48.26 mm long;
* four 2.1 mm holes on an 11.4 x 47 mm rectangle (4.8 mm from the long
  edges, 2 mm from the short ones);
* the micro-USB overhangs the top edge by 1.3 mm.

Estimated: the 3-pin debug (SWD) castellations at the bottom edge on 2.54 mm
centres (Pico; on the Pico W they move inboard as plain pads), the
BOOTSEL / RP2040 / LED positions, the Pico W CYW43439 can (7 x 7 mm) and
its antenna keep-out at the bottom end, square board corners.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import OneOf, assembly

from ..components import CeramicCapacitor, LED, PinHeader, TactileButton, USBMicroB
from ..errors import ElectronicsError
from ..packages import CatalogPart, QFNPackage
from ..pcb import PCB

WIDTH = 21.0
HEIGHT = 51.0
THICKNESS = 1.0
PIN_PITCH = 2.54
ROW_X = 17.78 / 2.0  # 8.89
FIRST_PIN_Y = 48.26 / 2.0  # 24.13 (pin 1 / 40 row ends)
USB_OVERHANG = 1.3


@assembly(
    category="Boards/Raspberry Pi",
    name="Raspberry Pi Pico",
    standard="51 x 21 mm, 2.54 mm castellations, 11.4 x 47 mm M2 holes",
    configurations={
        "Pico": dict(variant="Pico"),
        "Pico W": dict(variant="Pico W"),
        "Pico (SMD, no headers)": dict(variant="Pico", headers=False),
    },
)
class RaspberryPiPico(PCB):
    """Raspberry Pi Pico / Pico W with its castellated pins.

    The 40 edge pins are castellated half holes (``board.castellations``),
    so the board solders flat onto a carrier; ``headers=True`` also
    populates the two 1x20 male headers through the same holes for a
    breadboard.

    Args:
        variant: ``Pico`` or ``Pico W`` (adds the CYW43439 Wi-Fi can).
        headers: populate the two 1x20 pin headers.
    """

    VARIANTS: ClassVar[list] = ["Pico", "Pico W"]

    def __init__(self, variant: OneOf[VARIANTS] = "Pico", headers: bool = True):
        if variant not in self.VARIANTS:
            raise ElectronicsError(f"Unknown Pico variant {variant!r}; pick {self.VARIANTS}")
        super().__init__(
            WIDTH,
            HEIGHT,
            thickness=THICKNESS,
            color="green",
            name="RaspberryPiPico" if variant == "Pico" else "RaspberryPiPicoW",
        )
        self.variant = variant
        hh = HEIGHT / 2.0
        # --- micro-USB at the top edge, 1.3 mm overhang (mouth at +Y) ---
        self.place(USBMicroB(), ref="J-USB", x=0.0, y=hh + USB_OVERHANG - 2.5)
        # --- BOOTSEL below the USB, RP2040 (QFN-56 7x7) in the middle ---
        self.place(TactileButton(), ref="SW-BOOT", x=-1.5, y=14.5)
        self.place(CatalogPart("RP2040"), ref="U1", x=0.0, y=1.0)
        self.place(LED("green", diameter=3.0), ref="D1", x=3.5, y=19.0)
        self.place(CeramicCapacitor("100n"), ref="C1", x=-3.0, y=-8.0)
        self.place(CeramicCapacitor("100n"), ref="C2", x=3.0, y=-8.0)
        if variant == "Pico W":
            self.place(QFNPackage("QFN-56_7x7"), ref="U2", x=0.0, y=-15.5)

        # --- 2 x 20 castellated half holes on the long edges, each with its
        #     land running in to the 1 mm through hole 1.61 mm inboard ---
        for edge in ("left", "right"):
            self.castellated_row(edge, 20, PIN_PITCH, FIRST_PIN_Y, drill=1.0,
                                 land=(1.6, 1.61 + 0.8))
        if variant == "Pico":
            self.castellated_row("bottom", 3, PIN_PITCH, -PIN_PITCH, drill=1.0)
        if headers:
            self.place(PinHeader(positions=20), ref="J1", x=-ROW_X, y=0.0, rotation=90)
            self.place(PinHeader(positions=20), ref="J2", x=ROW_X, y=0.0, rotation=90)
        else:  # bare module: the through holes behind the castellations
            for sx in (-1, 1):
                for i in range(20):
                    self.board.drill(sx * ROW_X, FIRST_PIN_Y - i * PIN_PITCH, 1.0)

        # --- the four 2.1 mm (M2) mounting holes: 11.4 x 47 mm ---
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * 5.7, sy * 23.5, diameter=2.1)


__all__ = ["RaspberryPiPico"]
