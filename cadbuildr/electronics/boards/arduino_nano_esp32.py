"""Arduino Nano ESP32 (ABX00083), assembled from the component library.

From the Arduino Nano ESP32 datasheet
(https://docs.arduino.cc/resources/datasheets/ABX00083-datasheet.pdf) and
store page (https://store.arduino.cc/products/nano-esp32): an 18 x 45 mm
Nano-format board with a USB-C at the top edge, the u-blox NORA-W106
(ESP32-S3) module, and two 1x15 0.1" rows 0.6" (15.24 mm) apart.

Estimated: the rows' offset along the board (-0.91 mm, from the classic
Nano drawing), the USB-C sitting flush with the top edge, the RGB LED
position. Castellations and the reset button are not modelled.
"""

from __future__ import annotations

from cadbuildr.foundation.library import assembly

from ..components import LED, PinHeader, RFModule, USBTypeC
from ..pcb import PCB

WIDTH = 18.0
HEIGHT = 45.0
ROW_X = 15.24 / 2.0
ROW_Y = -0.91


@assembly(
    category="Boards/Arduino",
    name="Arduino Nano ESP32",
    standard="Nano form factor 18 x 45 mm, rows 15.24 mm apart",
)
class ArduinoNanoESP32(PCB):
    """Arduino Nano ESP32: ``port_J-USB`` (USB-C, top edge)."""

    def __init__(self):
        super().__init__(WIDTH, HEIGHT, color="blue", name="ArduinoNanoESP32")
        usb = USBTypeC()
        self.place(usb, ref="J-USB", x=0.0, y=HEIGHT / 2.0 - usb.LENGTH / 2.0)
        self.place(RFModule("NORA-W106"), ref="U1", x=0.0, y=2.0)
        self.place(LED("white", diameter=3.0), ref="D-RGB", x=-3.0, y=-12.0)
        for ref, sx in (("J1", -1), ("J2", 1)):
            self.place(PinHeader(positions=15), ref=ref, x=sx * ROW_X, y=ROW_Y,
                       rotation=90, side="bottom")


__all__ = ["ArduinoNanoESP32"]
