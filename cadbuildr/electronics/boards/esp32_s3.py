"""Espressif ESP32-S3-DevKitC-1, assembled from the component library.

From Espressif's PCB dimension drawing
(https://dl.espressif.com/dl/PCB_ESP32-S3-DevKitC-1_V1_20210312CB.pdf) and
the user guide (https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide.html):

* 62.74 x 25.40 mm board, no mounting holes;
* two 1x22 rows (J1 / J3) on 2.54 mm, 1.27 mm in from the long edges
  (22.86 mm apart), pin 22 8.00 mm from the bottom edge;
* the ESP32-S3-WROOM-1 module (18 x 25.5 x 3.1 mm) at the top end, its
  antenna overhanging the top edge;
* two USB-C (USB-to-UART and native USB) at the bottom edge.

Estimated: the module overhang (6 mm, read off the drawing), the USB-C
centres (5.9 / 19.3 mm from the left edge, read off the drawing), the LDO /
UART bridge / RGB LED stand-ins. BOOT / RESET buttons are not modelled.
"""

from __future__ import annotations

from cadbuildr.foundation.library import assembly

from ..components import LED, PinHeader, RFModule, USBTypeC
from ..packages import QFNPackage, SOTPackage
from ..pcb import PCB

WIDTH = 25.40
HEIGHT = 62.74
ROW_X = WIDTH / 2.0 - 1.27  # 11.43
PIN22_Y = -HEIGHT / 2.0 + 8.0  # bottom pin of the rows
MODULE_OVERHANG = 6.0


@assembly(
    category="Boards/ESP32",
    name="ESP32-S3-DevKitC-1",
    standard="62.74 x 25.4 mm, 2 x 22 pins 22.86 mm apart",
)
class ESP32S3DevKitC1(PCB):
    """ESP32-S3-DevKitC-1: ports ``port_J-UART`` and ``port_J-USB`` (both
    USB-C, bottom edge)."""

    def __init__(self):
        super().__init__(WIDTH, HEIGHT, color="black", name="ESP32S3DevKitC1")
        hh = HEIGHT / 2.0
        mid_y = PIN22_Y + 21 * 2.54 / 2.0
        for ref, sx in (("J1", -1), ("J3", 1)):
            self.place(PinHeader(positions=22), ref=ref, x=sx * ROW_X, y=mid_y,
                       rotation=90, side="bottom")
        self.place(RFModule("ESP32-S3-WROOM-1"), ref="U1", x=0.0,
                   y=hh + MODULE_OVERHANG - 25.5 / 2.0)
        for ref, x in (("J-UART", -WIDTH / 2.0 + 5.9), ("J-USB", -WIDTH / 2.0 + 19.3)):
            usb = USBTypeC()
            self.place(usb, ref=ref, x=x, y=-hh + usb.LENGTH / 2.0, rotation=180)
        self.place(SOTPackage("SOT-223"), ref="U2", x=-4.0, y=-2.0)
        self.place(QFNPackage("QFN-20_4x4"), ref="U3", x=3.5, y=-14.0)
        self.place(LED("white", diameter=3.0), ref="D-RGB", x=4.0, y=4.0)


__all__ = ["ESP32S3DevKitC1"]
