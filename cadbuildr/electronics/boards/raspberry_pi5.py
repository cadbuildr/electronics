"""Raspberry Pi 5, assembled from the component library.

Outline, holes and edge connectors from the Raspberry Pi 5 mechanical
drawing (https://datasheets.raspberrypi.com/rpi5/raspberry-pi-5-mechanical-drawing.pdf):

* 85 x 56 mm, 3 mm corner radius (true arcs);
* four 2.7 mm holes on a 58 x 49 mm rectangle, 3.5 mm in from the left and
  bottom edges;
* 40-pin GPIO header centred 29 mm right of the left holes (32.5 mm from
  the left edge), 3.5 mm from the top;
* bottom edge (from the left): USB-C power at 11.2 mm, micro-HDMI 0 at
  25.8 mm and micro-HDMI 1 at 39.2 mm;
* right edge (from the bottom): Ethernet at 10.2 mm, the two dual USB-A
  stacks at 29.1 mm and 47 mm, overhanging the edge by 3 mm.

Estimated: the population inside the board (BCM2712 / RP1 / RAM stand-ins,
the two 22-pin MIPI FPC connectors, the PCIe FPC on the left edge, the
4-pin JST SH fan header, the microSD socket on the underside) — positions
read off the drawing, not dimensioned there.
"""

from __future__ import annotations

from cadbuildr.foundation.library import assembly

from ..components import (
    CeramicCapacitor,
    FPCConnector,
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

WIDTH = 85.0
HEIGHT = 56.0
CORNER_R = 3.0
HOLE_D = 2.7
#: Hole centres in the drawing frame (origin = bottom-left corner).
HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]


def _c(x: float, y: float) -> tuple[float, float]:
    """Drawing frame (bottom-left origin) -> board-centred frame."""
    return x - WIDTH / 2.0, y - HEIGHT / 2.0


@assembly(
    category="Boards/Raspberry Pi",
    name="Raspberry Pi 5",
    standard="85 x 56 mm, 58 x 49 mm M2.5 holes (RPi 5 mechanical drawing)",
)
class RaspberryPi5(PCB):
    """Raspberry Pi 5 with its real outline, holes and edge connectors.

    Ports: ``port_J-PWR`` (USB-C), ``port_J-HDMI0`` / ``port_J-HDMI1``
    (micro-HDMI), ``port_J-ETH`` (RJ45), ``port_J-USB2`` / ``port_J-USB3``
    (dual USB-A stacks), ``port_J-FAN`` (JST SH, up), the FPC connectors and
    ``port_J-SD`` (microSD, left edge, underside).
    """

    def __init__(self):
        super().__init__(
            WIDTH, HEIGHT, color="green", name="RaspberryPi5", corner_radius=CORNER_R
        )
        hh = HEIGHT / 2.0
        hw = WIDTH / 2.0
        # --- GPIO: 2x20, centred 3.5 + 29 mm from the left, 3.5 mm from the top ---
        self.place(PinHeader(positions=20, rows=2), ref="J8", x=_c(32.5, 0)[0], y=hh - 3.5)

        # --- bottom edge: USB-C power + 2 micro-HDMI, mouths flush with -Y ---
        usb_c = USBTypeC()
        self.place(usb_c, ref="J-PWR", x=_c(11.2, 0)[0], y=-hh + usb_c.LENGTH / 2.0,
                   rotation=180)
        for ref, x in (("J-HDMI0", 25.8), ("J-HDMI1", 39.2)):
            hdmi = HDMIConnector("micro")
            self.place(hdmi, ref=ref, x=_c(x, 0)[0], y=-hh + 7.5 / 2.0, rotation=180)

        # --- right edge: RJ45 + two dual USB-A stacks, 3 mm overhang ---
        self.place(RJ45(), ref="J-ETH", x=hw + 3.0 - 10.5, y=_c(0, 10.2)[1], rotation=90)
        for ref, y in (("J-USB2", 29.1), ("J-USB3", 47.0)):
            self.place(USBTypeA(levels=2), ref=ref, x=hw + 3.0 - 6.5, y=_c(0, y)[1],
                       rotation=90)

        # --- SoC, RP1 southbridge (stand-ins), decoupling ---
        self.place(QFP(100, pitch=0.5, body=14.0), ref="U1", x=-14.0, y=0.0)
        self.place(QFP(64, pitch=0.5, body=10.0), ref="U3", x=8.0, y=-1.0)
        for i, (dx, dy) in enumerate([(-24.0, 12.0), (-4.0, 12.0)]):
            self.place(CeramicCapacitor("100n"), ref=f"C{i + 1}", x=dx, y=dy)

        # --- MIPI camera/display FPCs between the HDMI and the Ethernet ---
        for ref, x in (("J-CAM0", 47.0), ("J-CAM1", 54.0)):
            self.place(FPCConnector(22, 0.5), ref=ref, x=_c(x, 0)[0], y=-hh + 14.0,
                       rotation=90)
        # --- PCIe FPC (16-pin, 0.5 mm) on the left edge, cable from -X ---
        self.place(FPCConnector(16, 0.5), ref="J-PCIE", x=-hw + 2.1, y=6.0, rotation=-90)
        # --- 4-pin JST SH fan header (top entry) by the USB stacks ---
        self.place(JSTConnector("SH", 4), ref="J-FAN", x=24.0, y=17.0)
        # --- microSD on the underside, card in from the left edge ---
        self.place(MicroSDSocket(), ref="J-SD", x=-hw + 7.25, y=0.0, rotation=-90,
                   side="bottom")

        for x, y in HOLES:
            self.mounting_hole(*_c(x, y), diameter=HOLE_D)


__all__ = ["RaspberryPi5", "HOLES"]
