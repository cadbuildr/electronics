"""Raspberry Pi Compute Module 4 and the CM4 IO board.

* :class:`ComputeModule4` — 55 x 40 mm module, four M2.5 holes 3.5 mm in
  from the edges (48 x 33 mm), two Hirose DF40 100-pin headers on the
  underside, mated at 1.5 mm above its carrier (CM4 datasheet, "Mechanical
  specification", https://datasheets.raspberrypi.com/cm4/cm4-datasheet.pdf).
* :class:`CM4IOBoard` — the 160 x 90 mm reference carrier (CM4 IO board
  datasheet, chapter 3 "Mechanical diagram",
  https://datasheets.raspberrypi.com/cm4io/cm4io-datasheet.pdf): the Pi HAT
  hole rectangle (3.5 / 61.5 mm x 3.5 / 52.5 mm) with the 40-pin header,
  and along the bottom edge (from the left): HDMI0 at 23 mm, HDMI1 at
  48 mm, Ethernet at 74 mm, dual USB-A at 93 mm, micro-USB at 108 mm,
  microSD at 121.25 mm, the 12 V barrel jack at 153.25 mm; holes at
  (11, 77) and (145, 8) mm; the camera / display FPCs at 11.5, 29.5 and
  47.5 mm on the top edge.

Estimated: CM4 corner radius (1.5 mm) and DF40 positions on the module,
the CM4's place on the IO board (centre (101, 62) mm, long side along Y)
and its four M2.5 holes there, the fourth carrier hole at (145, 82) mm,
the SoC / RAM stand-ins. The PCIe x1 slot, the fan header and the RTC
battery holder are not modelled.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import assembly

from ..components import (
    BarrelJack,
    BoardToBoardConnector,
    FPCConnector,
    HDMIConnector,
    MicroSDSocket,
    PinHeader,
    QFP,
    RJ45,
    USBMicroB,
    USBTypeA,
)
from ..footprint import Footprint
from ..packages import QFNPackage
from ..pcb import PCB

CM4_W, CM4_H = 55.0, 40.0
CM4_STACK = 1.5  # DF40 mated height (header + receptacle)
#: DF40 header centres on the CM4 underside (module frame, Estimated).
CM4_CONNECTORS = [(0.0, 9.6), (0.0, -9.6)]


@assembly(
    category="Boards/Raspberry Pi",
    name="Raspberry Pi Compute Module 4",
    standard="55 x 40 mm, 48 x 33 mm M2.5 holes, 2x Hirose DF40 100-pin",
)
class ComputeModule4(PCB):
    """Compute Module 4: placeable on a carrier with ``carrier.place(cm4,
    "U-CM4", x, y)`` — it rides ``CM4_STACK`` (1.5 mm) above the carrier on
    its two DF40 headers; the carrier places the matching receptacles."""

    seat_offset_z: ClassVar[float] = CM4_STACK

    def __init__(self):
        super().__init__(CM4_W, CM4_H, thickness=1.0, color="green",
                         name="ComputeModule4", corner_radius=1.5)
        self.place(QFP(100, pitch=0.5, body=14.0), ref="U1", x=-8.0, y=0.0)
        self.place(QFNPackage("QFN-56_7x7"), ref="U2", x=12.0, y=8.0)
        for i, (x, y) in enumerate(CM4_CONNECTORS, start=1):
            self.place(BoardToBoardConnector(100, "header"), ref=f"J{i}", x=x, y=y,
                       side="bottom")
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * 24.0, sy * 16.5, diameter=2.7)

    def footprint(self) -> Footprint:
        """No lands of its own: the carrier places the DF40 receptacles."""
        return Footprint(name="RPI_CM4", pads=[], courtyard=(CM4_W, CM4_H))


IO_W, IO_H = 160.0, 90.0
CM4_ON_IO = (101.0, 62.0)  # module centre on the IO board (Estimated)


def _io(x: float, y: float) -> tuple[float, float]:
    """CM4IO drawing frame (bottom-left origin) -> board-centred frame."""
    return x - IO_W / 2.0, y - IO_H / 2.0


@assembly(
    category="Boards/Raspberry Pi",
    name="Compute Module 4 IO board",
    standard="160 x 90 mm CM4IO reference carrier",
)
class CM4IOBoard(PCB):
    """The CM4 IO board, optionally carrying a :class:`ComputeModule4`.

    Args:
        with_module: seat a Compute Module 4 on the DF40 receptacles.
    """

    def __init__(self, with_module: bool = True):
        super().__init__(IO_W, IO_H, color="green", name="CM4IOBoard")
        hh = IO_H / 2.0
        # --- bottom-edge I/O, mouths at -Y ---
        for ref, x in (("J-HDMI0", 23.0), ("J-HDMI1", 48.0)):
            self.place(HDMIConnector("standard"), ref=ref, x=_io(x, 0)[0],
                       y=-hh + 11.5 / 2.0, rotation=180)
        self.place(RJ45(), ref="J-ETH", x=_io(74.0, 0)[0], y=-hh + 10.5)
        self.place(USBTypeA(levels=2), ref="J-USB", x=_io(93.0, 0)[0], y=-hh + 6.5)
        self.place(USBMicroB(), ref="J-USBS", x=_io(108.0, 0)[0], y=-hh + 2.5,
                   rotation=180)
        self.place(MicroSDSocket(), ref="J-SD", x=_io(121.25, 0)[0], y=-hh + 7.25)
        self.place(BarrelJack(), ref="J-PWR", x=_io(153.25, 0)[0], y=-hh + 7.0)
        # --- Pi HAT header: 3.5 + 29 mm from the left, on the upper HAT holes ---
        self.place(PinHeader(positions=20, rows=2), ref="J8", x=_io(32.5, 0)[0],
                   y=_io(0, 52.5)[1])
        # --- camera / display FPCs on the top edge, cables from +Y ---
        for ref, x in (("J-CAM1", 11.5), ("J-DISP0", 29.5), ("J-DISP1", 47.5)):
            self.place(FPCConnector(22, 0.5), ref=ref, x=_io(x, 0)[0], y=hh - 2.1,
                       rotation=180)
        # --- the CM4 socket: two DF40 receptacles under the module ---
        mx, my = _io(*CM4_ON_IO)
        for i, (x, y) in enumerate(CM4_CONNECTORS, start=1):
            # module rotated 90 deg: module (x, y) -> carrier (-y, x)
            self.place(BoardToBoardConnector(100, "receptacle"), ref=f"J-CM{i}",
                       x=mx - y, y=my + x, rotation=90)
        self.module = None
        if with_module:
            self.module = ComputeModule4()
            self.place(self.module, ref="U-CM4", x=mx, y=my, rotation=90)
        # --- holes: HAT rectangle, carrier corners, the CM4's four M2.5 ---
        for x, y in ((3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)):
            self.mounting_hole(*_io(x, y), diameter=2.75)
        for x, y in ((11.0, 77.0), (145.0, 8.0), (145.0, 82.0)):
            self.mounting_hole(*_io(x, y), diameter=2.75)
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(mx + sx * 16.5, my + sy * 24.0, diameter=2.75)


__all__ = ["ComputeModule4", "CM4IOBoard", "CM4_CONNECTORS", "CM4_STACK"]
