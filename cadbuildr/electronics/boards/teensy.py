"""PJRC Teensy 4.1, assembled from the component library.

From the PJRC Teensy 4.1 page (https://www.pjrc.com/store/teensy41.html):
2.4 x 0.7 in (60.96 x 17.78 mm), two rows of 24 pins on 0.1" with the rows
0.6" (15.24 mm) apart, 0.965 mm finished pin holes, micro-USB at one end,
the microSD socket at the other.

Estimated: the USB / microSD sitting flush with the ends, the i.MX RT1062
(a 10 x 10 mm BGA, modelled by a QFP stand-in) position; the 2x3 Ethernet
pads, the USB-host header and the PSRAM / flash footprints underneath are
not modelled.
"""

from __future__ import annotations

from cadbuildr.foundation.library import assembly

from ..components import MicroSDSocket, PinHeader, QFP, USBMicroB
from ..pcb import PCB

WIDTH = 60.96
HEIGHT = 17.78
ROW_Y = 15.24 / 2.0
PIN_DRILL = 0.965


@assembly(
    category="Boards/Teensy",
    name="Teensy 4.1",
    standard="2.4 x 0.7 in, 2 x 24 pins 0.6 in apart",
    configurations={"With headers": dict(headers=True), "Bare": dict(headers=False)},
)
class Teensy41(PCB):
    """Teensy 4.1: ``port_J-USB`` (micro-USB, -X end) and ``port_J-SD``
    (microSD, +X end).

    Args:
        headers: populate the two 1x24 pin headers (else just the holes).
    """

    def __init__(self, headers: bool = True):
        super().__init__(WIDTH, HEIGHT, color="green", name="Teensy41")
        hw = WIDTH / 2.0
        self.place(USBMicroB(), ref="J-USB", x=-hw + 2.5, y=0.0, rotation=90)
        self.place(MicroSDSocket(), ref="J-SD", x=hw - 7.25, y=0.0, rotation=90)
        self.place(QFP(100, pitch=0.4, body=10.0), ref="U1", x=-6.0, y=0.0)
        for ref, sy in (("J1", -1), ("J2", 1)):
            if headers:
                self.place(PinHeader(positions=24), ref=ref, x=0.0, y=sy * ROW_Y,
                           side="bottom")
            else:
                for i in range(24):
                    self.board.drill((-11.5 + i) * 2.54, sy * ROW_Y, PIN_DRILL)


__all__ = ["Teensy41"]
