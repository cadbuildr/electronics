"""Orange Pi 5 Pro (Rockchip RK3588S), assembled from the component library.

Published (Orange Pi 5 Pro specification, CNX Software launch article):

* 89 x 56 mm, 1.6 mm board, 62 g;
* USB-C 5 V / 5 A power, two full-size HDMI outputs, a 3.5 mm audio jack,
  Gigabit Ethernet (RJ45), one USB 3.0 + three USB 2.0 type-A ports;
* 40-pin GPIO header, 2-pin 5 V fan header, microSD slot, M.2 2280 M-key
  socket on the underside.

Estimated: the hole pattern (four 2.7 mm holes on the 58 x 49 mm pattern,
3.5 mm in from the left and bottom edges, as on the 85 x 56 mm Raspberry Pi
boards whose cases the board is sold to fit), every connector position
(read off product photos: power, HDMI and audio along the bottom edge,
Ethernet and the two USB stacks on the right edge, 2 mm overhang), and the
SoC / PMIC stand-ins. Measure a board before printing a tight case.
"""

from __future__ import annotations

from cadbuildr.foundation.library import assembly

from ..components import (
    AudioJack,
    CeramicCapacitor,
    HDMIConnector,
    MicroSDSocket,
    PinHeader,
    QFP,
    RJ45,
    USBTypeA,
    USBTypeC,
)
from ..components.jst import JSTConnector
from ..pcb import PCB

WIDTH = 89.0
HEIGHT = 56.0
CORNER_R = 3.0
HOLE_D = 2.7
OVERHANG = 2.0
#: Hole centres in the drawing frame (origin = bottom-left corner). Estimated.
HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]


def _c(x: float, y: float) -> tuple[float, float]:
    """Drawing frame (bottom-left origin) -> board-centred frame."""
    return x - WIDTH / 2.0, y - HEIGHT / 2.0


@assembly(
    category="Boards/Orange Pi",
    name="Orange Pi 5 Pro",
    standard="89 x 56 mm, RK3588S, 58 x 49 mm M2.5 holes (estimated)",
)
class OrangePi5Pro(PCB):
    """Orange Pi 5 Pro with its outline, holes and edge connectors.

    Ports: ``port_J-PWR`` (USB-C), ``port_J-HDMI0`` / ``port_J-HDMI1``
    (HDMI type A), ``port_J-AUDIO`` (3.5 mm), ``port_J-ETH`` (RJ45),
    ``port_J-USB1`` (USB 3.0 + USB 2.0 stack), ``port_J-USB2`` (dual USB 2.0
    stack), ``port_J-FAN`` (2-pin, up), ``port_J-SD`` (microSD, left edge,
    underside). Mounting holes: ``mount_1`` .. ``mount_4`` (M2.5).
    """

    def __init__(self):
        super().__init__(
            WIDTH, HEIGHT, color="black", name="OrangePi5Pro", corner_radius=CORNER_R
        )
        hh = HEIGHT / 2.0
        hw = WIDTH / 2.0
        # --- 40-pin GPIO header along the top edge ---
        self.place(PinHeader(positions=20, rows=2), ref="J8", x=_c(32.5, 0)[0], y=hh - 3.5)

        # --- bottom edge: USB-C power, two HDMI type A, audio ---
        usb_c = USBTypeC()
        self.place(usb_c, ref="J-PWR", x=_c(11.0, 0)[0], y=-hh + usb_c.LENGTH / 2.0,
                   rotation=180)
        for ref, x in (("J-HDMI0", 27.0), ("J-HDMI1", 45.0)):
            self.place(HDMIConnector("standard"), ref=ref, x=_c(x, 0)[0],
                       y=-hh + 11.5 / 2.0, rotation=180)
        self.place(AudioJack(), ref="J-AUDIO", x=_c(70.0, 0)[0], y=-hh + AudioJack.L / 2.0)

        # --- right edge: RJ45 + two dual USB-A stacks, 2 mm overhang ---
        self.place(RJ45(), ref="J-ETH", x=hw + OVERHANG - 10.5, y=_c(0, 10.25)[1],
                   rotation=90)
        for ref, y in (("J-USB1", 29.0), ("J-USB2", 47.0)):
            self.place(USBTypeA(levels=2), ref=ref, x=hw + OVERHANG - 6.5, y=_c(0, y)[1],
                       rotation=90)

        # --- RK3588S + PMIC stand-ins, decoupling ---
        self.place(QFP(100, pitch=0.5, body=14.0), ref="U1", x=-12.0, y=2.0)
        self.place(QFP(48, pitch=0.5, body=7.0), ref="U2", x=8.0, y=4.0)
        for i, (dx, dy) in enumerate([(-24.0, 12.0), (-2.0, 12.0)]):
            self.place(CeramicCapacitor("100n"), ref=f"C{i + 1}", x=dx, y=dy)

        # --- 2-pin fan header (top entry) by the USB stacks ---
        self.place(JSTConnector("PH", 2), ref="J-FAN", x=22.0, y=14.0)
        # --- microSD on the underside, card in from the left edge ---
        self.place(MicroSDSocket(), ref="J-SD", x=-hw + 7.25, y=0.0, rotation=-90,
                   side="bottom")

        for x, y in HOLES:
            self.mounting_hole(*_c(x, y), diameter=HOLE_D)


__all__ = ["OrangePi5Pro", "HOLES"]
