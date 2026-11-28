"""STMicroelectronics STM32 Nucleo-64 (MB1136), assembled from the
component library.

From UM1724 (STM32 Nucleo-64 boards user manual), Figure 5 "STM32 Nucleo
board mechanical dimensions"
(https://www.st.com/resource/en/user_manual/um1724-stm32-nucleo64-boards-mb1136-stmicroelectronics.pdf):

* 70 x 82.5 mm (the top 12.5 mm is the ST-LINK/V2-1 part);
* the ARDUINO Uno V3 headers 48.26 mm apart (CN6 / CN8 10.87 mm from the
  left edge, CN5 / CN9 at 59.13 mm), the ST morpho 2x19 headers outside
  them (CN7, CN10; outer columns 63.50 mm apart);
* the Uno R3 hole pattern on the shield area (holes 33.02 mm apart, the
  lowest 3.01 mm above the bottom edge).

The Uno header and hole positions along the board follow the Arduino Uno
R3 drawing, mapped with the manual's 3.01 mm hole offset.

Estimated: morpho row extent (bottom row 5.55 mm up), the ST-LINK USB
(USB mini-B, modelled by the micro-B part), SWD header, B1 / B2 buttons and
MCU positions (read off the figure); the snap-off slots between the ST-LINK
and the target part are not cut.
"""

from __future__ import annotations

from cadbuildr.foundation.library import assembly

from ..components import PinHeader, TactileButton, USBMicroB
from ..packages import CatalogPart
from ..pcb import PCB

WIDTH = 70.0
HEIGHT = 82.5
ARDUINO_LEFT_X = 10.87
ARDUINO_RIGHT_X = ARDUINO_LEFT_X + 48.26  # 59.13
MORPHO_LEFT_X = 2.98 + 1.27  # CN7 centre (outer column at 2.98)
MORPHO_RIGHT_X = 2.98 + 63.50 - 1.27  # CN10 centre
MORPHO_BOTTOM_Y = 5.55
HOLES = [(10.87, 55.08), (59.13, 53.81), (43.89, 3.01)]


def _c(x: float, y: float) -> tuple[float, float]:
    return x - WIDTH / 2.0, y - HEIGHT / 2.0


def _uno_y(x_uno: float) -> float:
    """An Uno R3 x coordinate (along its 68.58 mm length) -> Nucleo Y (mm
    from the bottom edge): Uno x 66.04 lands 3.01 mm up."""
    return 3.01 + (66.04 - x_uno)


@assembly(
    category="Boards/STM32",
    name="STM32 Nucleo-64",
    standard="70 x 82.5 mm, ARDUINO Uno V3 + ST morpho headers (UM1724)",
)
class Nucleo64(PCB):
    """STM32 Nucleo-64 with the STM32F103RB target (LQFP-64):
    ``port_J-USB`` is the ST-LINK USB on the top edge."""

    def __init__(self):
        super().__init__(WIDTH, HEIGHT, color="#f5f5f5", name="Nucleo64")
        morpho_y = MORPHO_BOTTOM_Y + 9 * 2.54
        for ref, x in (("CN7", MORPHO_LEFT_X), ("CN10", MORPHO_RIGHT_X)):
            self.place(PinHeader(positions=19, rows=2), ref=ref, x=_c(x, 0)[0],
                       y=_c(0, morpho_y)[1], rotation=90)
        # Arduino headers: (ref, column, pins, Uno-frame centre along the board)
        for ref, col, n, uno_x in (
            ("CN6", ARDUINO_LEFT_X, 8, 36.29),
            ("CN8", ARDUINO_LEFT_X, 6, 55.29),
            ("CN5", ARDUINO_RIGHT_X, 10, 28.29),
            ("CN9", ARDUINO_RIGHT_X, 8, 52.29),
        ):
            self.place(PinHeader(positions=n), ref=ref, x=_c(col, 0)[0],
                       y=_c(0, _uno_y(uno_x))[1], rotation=90)
        self.place(CatalogPart("STM32F103RBT6"), ref="U5", x=_c(32.0, 0)[0],
                   y=_c(0, 26.5)[1])
        self.place(TactileButton(), ref="B1", x=_c(25.3, 0)[0], y=_c(0, 53.0)[1])
        self.place(TactileButton(), ref="B2", x=_c(43.5, 0)[0], y=_c(0, 53.0)[1])
        # --- ST-LINK part ---
        self.place(USBMicroB(), ref="J-USB", x=_c(46.9, 0)[0], y=HEIGHT / 2.0 - 2.5)
        self.place(CatalogPart("STM32F103CBT6"), ref="U2", x=_c(33.6, 0)[0],
                   y=_c(0, 72.0)[1])
        self.place(PinHeader(positions=6), ref="CN4", x=_c(7.5, 0)[0],
                   y=_c(0, 75.0)[1], rotation=90)
        for x, y in HOLES:
            self.mounting_hole(*_c(x, y), diameter=3.2)


__all__ = ["Nucleo64"]
