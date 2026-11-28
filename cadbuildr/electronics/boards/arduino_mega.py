"""A stylised Arduino Mega 2560, assembled from the component library.

101.6 x 53.34 mm: the Uno's left end (USB + barrel jack, the same header
banks) stretched to the right, an extra 8-pin communication header and
analog bank, the 2x18 digital header on the right end, the ATmega2560 in a
TQFP-100, and the six genuine mounting holes.
"""

from __future__ import annotations

from cadbuildr.foundation.library import assembly

from ..components import (
    BarrelJack,
    CeramicCapacitor,
    Crystal,
    ElectrolyticCapacitor,
    LED,
    PinHeader,
    QFP,
    TactileButton,
    USBTypeA,
)
from ..pcb import PCB

WIDTH = 101.6
HEIGHT = 53.34

# Mega 2560 R3 hole centres (origin bottom-left) re-centred on the board.
_HOLES = [
    (13.97, 2.54),
    (15.24, 50.8),
    (66.04, 7.62),
    (66.04, 35.56),
    (90.17, 50.8),
    (96.52, 2.54),
]


@assembly(
    category="Boards/Arduino", name="Arduino Mega 2560", standard="101.6 x 53.34 mm"
)
class ArduinoMega(PCB):
    """A Mega-2560-class board populated from the PCB component library."""

    def __init__(self):
        super().__init__(WIDTH, HEIGHT, color="blue", name="ArduinoMega")

        # --- left-edge power + USB (mouths overhang the edge, as on the Uno) ---
        self.place(USBTypeA(), ref="J-USB", x=-44.5, y=14.0, rotation=-90)
        self.place(BarrelJack(), ref="J-PWR", x=-44.5, y=-14.0, rotation=-90)

        # --- the ATmega2560 (TQFP-100, set at 45 degrees as on the real board) ---
        self.place(QFP(100, pitch=0.5, body=14.0), ref="U1", x=0.0, y=-3.0, rotation=45)
        self.place(Crystal("16MHz"), ref="Y1", x=-20.0, y=6.0, rotation=90)

        # --- top header banks (D8-13, D0-7, comm D14-21) ---
        self.place(PinHeader(positions=10), ref="J-D8-13", x=-21.0, y=24.13)
        self.place(PinHeader(positions=8), ref="J-D0-7", x=2.5, y=24.13)
        self.place(PinHeader(positions=8), ref="J-COMM", x=24.5, y=24.13)

        # --- bottom header banks (power, A0-7, A8-15) ---
        self.place(PinHeader(positions=8), ref="J-PWRHDR", x=-14.5, y=-24.13)
        self.place(PinHeader(positions=8), ref="J-A0-7", x=6.0, y=-24.13)
        self.place(PinHeader(positions=8), ref="J-A8-15", x=27.0, y=-24.13)

        # --- 2x18 digital header on the right end ---
        self.place(
            PinHeader(positions=18, rows=2), ref="J-D22-53", x=44.5, y=1.0, rotation=90
        )

        # --- user IO + power filtering ---
        self.place(TactileButton(), ref="SW-RST", x=-33.0, y=19.0)
        self.place(LED("green"), ref="D-ON", x=-24.0, y=16.0)
        self.place(LED("yellow"), ref="D-L", x=-30.0, y=10.0)
        self.place(ElectrolyticCapacitor("47u"), ref="C1", x=-33.0, y=-6.0)
        self.place(ElectrolyticCapacitor("47u"), ref="C2", x=-33.0, y=2.0)
        self.place(CeramicCapacitor("100n"), ref="C3", x=14.0, y=8.0)

        for hx, hy in _HOLES:
            self.mounting_hole(hx - WIDTH / 2.0, hy - HEIGHT / 2.0)


__all__ = ["ArduinoMega"]
