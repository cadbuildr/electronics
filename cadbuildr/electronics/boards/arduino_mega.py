"""A stylised Arduino Mega 2560, assembled from the component library.

101.6 x 53.34 mm: the Uno's left end (USB + barrel jack, the same header
banks) stretched to the right, an extra 8-pin communication header and
analog bank, the 2x18 digital header on the right end, the ATmega2560 in a
TQFP-100, and the six genuine mounting holes.

Header banks, the 2x18 header and the ICSP header sit on the R3 0.1" grid,
verified against two independent KiCad layouts (the open-board
``arduino-mega-2560`` and Alarm-Siren's ``Arduino_Mega2560_R3_Shield``
footprint, https://github.com/Alarm-Siren/arduino-kicad-library).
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

# Mega 2560 R3 perimeter, board-centred, +Y up: the Uno's stepped right end
# (chamfer, notch, corner cut) on the longer board. From the B.SilkS outline
# of Alarm-Siren's Arduino_Mega2560_R3_Shield footprint
# (https://github.com/Alarm-Siren/arduino-kicad-library); the open-board
# KiCad re-creation ``arduino-mega-2560`` has the same profile, with the
# chamfers placed up to 1.27 mm differently.
_OUTLINE = [
    (-50.8, -26.67),
    (48.26, -26.67),
    (48.26, -25.4),
    (50.8, -22.86),
    (50.8, 11.43),
    (48.26, 13.97),
    (48.26, 25.146),
    (46.736, 26.67),
    (-50.8, 26.67),
]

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
        super().__init__(WIDTH, HEIGHT, color="blue", name="ArduinoMega", outline=_OUTLINE)

        # --- left-edge power + USB (mouths overhang the edge, as on the Uno) ---
        self.place(USBTypeA(), ref="J-USB", x=-44.5, y=11.43, rotation=-90)
        self.place(BarrelJack(), ref="J-PWR", x=-45.5, y=-18.36, rotation=-90)

        # --- the ATmega2560 (TQFP-100, set at 45 degrees as on the real board) ---
        self.place(QFP(100, pitch=0.5, body=14.0), ref="U1", x=-1.5, y=-3.0, rotation=45)
        self.place(Crystal("16MHz"), ref="Y1", x=-20.0, y=6.0, rotation=90)

        # --- top header banks (D8-13, D0-7, comm D14-21) ---
        self.place(PinHeader(positions=10), ref="J-D8-13", x=-20.574, y=24.13)
        self.place(PinHeader(positions=8), ref="J-D0-7", x=3.81, y=24.13)
        self.place(PinHeader(positions=8), ref="J-COMM", x=26.67, y=24.13)

        # --- bottom header banks (power, A0-7, A8-15) ---
        self.place(PinHeader(positions=8), ref="J-PWRHDR", x=-13.97, y=-24.13)
        self.place(PinHeader(positions=8), ref="J-A0-7", x=8.89, y=-24.13)
        self.place(PinHeader(positions=8), ref="J-A8-15", x=31.75, y=-24.13)

        # --- 2x18 digital header on the right end ---
        self.place(
            PinHeader(positions=18, rows=2), ref="J-D22-53", x=44.45, y=2.54, rotation=90
        )

        # --- ICSP for the ATmega2560 (2x3) ---
        self.place(PinHeader(positions=3, rows=2), ref="J-ICSP", x=14.1, y=1.27, rotation=90)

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
