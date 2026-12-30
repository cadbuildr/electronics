"""Display modules: the breakout boards hobby projects screw behind a window.

* :class:`OledModule` — the ubiquitous 0.96" (SSD1306) / 1.3" (SH1106) I2C
  OLED: a small square carrier, four corner holes, a 4-pin header.
* :class:`CharacterLCD` — HD44780 16x2 / 20x4 character LCDs: a long carrier
  with four M3 holes and a 16-pin header along the top edge.

The header pins point **down** (placed on the bottom side) so the module
plugs into a socket or a breadboard; the screen faces +Z. The display window
is exported as ``port_DS1`` (``ConnectorPort`` kind ``display-<size>``).
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import OneOf, assembly

from ..components import DisplayPanel, PinHeader
from ..errors import ElectronicsError
from ..pcb import PCB


@assembly(
    category="Modules/Displays",
    name="OLED display module",
    standard="SSD1306 / SH1106, I2C",
)
class OledModule(PCB):
    """I2C OLED display module (0.96" or 1.3").

    Example::

        from cadbuildr.electronics.boards import OledModule

        OledModule(size="0.96")

    Interfaces (default inputs, mm): ``top`` PlaneFace at (0, 0, 1.2), facing
    +Z; ``bottom`` PlaneFace at (0, 0, 0), facing -Z; ``port_DS1``
    ConnectorPort at (0, -1.5, 2.7), facing +Z; ``mount_<n>`` ScrewHole (n = 1
    to 4), facing +Z; ``mount_<n>_under`` ScrewHole (n = 1 to 4), facing -Z.

    Args:
        size: panel diagonal.
    """

    SIZES: ClassVar[dict] = {
        # board w, h; hole dx, dy, dia; panel; header y
        "0.96": dict(
            w=27.3, h=27.8, hx=23.5, hy=23.8, hd=2.0, panel="oled_0.96", hdr=12.2
        ),
        "1.3": dict(
            w=35.4, h=33.5, hx=30.4, hy=28.5, hd=2.5, panel="oled_1.3", hdr=14.8
        ),
    }

    def __init__(self, size: OneOf[SIZES] = "0.96"):
        if size not in self.SIZES:
            raise ElectronicsError(
                f"Unknown OLED size {size!r}; pick {list(self.SIZES)}"
            )
        s = self.SIZES[size]
        super().__init__(
            s["w"], s["h"], thickness=1.2, color="blue", name=f"OLED {size}"
        )
        self.size = size
        self.place(DisplayPanel(s["panel"]), ref="DS1", x=0.0, y=-0.5)
        self.place(PinHeader(positions=4), ref="J1", x=0.0, y=s["hdr"], side="bottom")
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(
                    sx * s["hx"] / 2.0, sy * s["hy"] / 2.0, diameter=s["hd"] + 0.2
                )


@assembly(
    category="Modules/Displays",
    name="Character LCD module",
    standard="HD44780 1602 / 2004",
)
class CharacterLCD(PCB):
    """HD44780 character LCD on its carrier (16x2 or 20x4).

    Example::

        from cadbuildr.electronics.boards import CharacterLCD

        CharacterLCD(size="1602")

    Interfaces (default inputs, mm): ``top`` PlaneFace at (0, 0, 1.6), facing
    +Z; ``bottom`` PlaneFace at (0, 0, 0), facing -Z; ``port_DS1``
    ConnectorPort at (0, 0, 8.6), facing +Z; ``mount_<n>`` ScrewHole (n = 1 to
    4), facing +Z; ``mount_<n>_under`` ScrewHole (n = 1 to 4), facing -Z.

    Args:
        size: ``1602`` (16 characters x 2 lines) or ``2004`` (20 x 4).
    """

    SIZES: ClassVar[dict] = {
        "1602": dict(
            w=80.0, h=36.0, hx=75.0, hy=31.0, panel="lcd_1602", hdr_x=-12.95, hdr_y=15.5
        ),
        "2004": dict(
            w=98.0, h=60.0, hx=93.0, hy=55.0, panel="lcd_2004", hdr_x=-19.95, hdr_y=27.5
        ),
    }

    def __init__(self, size: OneOf[SIZES] = "1602"):
        if size not in self.SIZES:
            raise ElectronicsError(
                f"Unknown LCD size {size!r}; pick {list(self.SIZES)}"
            )
        s = self.SIZES[size]
        super().__init__(s["w"], s["h"], color="green", name=f"LCD {size}")
        self.size = size
        self.place(DisplayPanel(s["panel"]), ref="DS1", x=0.0, y=0.0)
        self.place(
            PinHeader(positions=16), ref="J1", x=s["hdr_x"], y=s["hdr_y"], side="bottom"
        )
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * s["hx"] / 2.0, sy * s["hy"] / 2.0, diameter=3.2)


@assembly(
    category="Modules/Displays",
    name="TFT display module (SPI)",
    standard='2.8" ILI9341 240x320 SPI module, 86 x 50 mm (MSP2807)',
)
class TFTModule(PCB):
    """The common red 2.8" ILI9341 SPI TFT module (lcdwiki MSP2807,
    http://www.lcdwiki.com/2.8inch_SPI_Module_ILI9341_SKU:MSP2807): 86 x 50
    mm PCB, 43.2 x 57.6 mm active area (landscape here: 57.6 mm along X),
    a 14-pin 0.1" header on the left short edge (pins down).

    ``port_DS1`` is the active-area window (``ConnectorPort`` kind
    ``display-tft_2.8``; its 43.2 mm width runs along the board Y).

    Estimated: panel glass outline and its 4 mm offset to the right, the
    four 3.0 mm corner holes 3 mm in from the edges.

    Example::

        from cadbuildr.electronics.boards import TFTModule

        TFTModule(size="2.8")

    Other interfaces (default inputs, mm): ``top`` PlaneFace at (0, 0, 1.6),
    facing +Z; ``bottom`` PlaneFace at (0, 0, 0), facing -Z; ``mount_<n>``
    ScrewHole (n = 1 to 4), facing +Z; ``mount_<n>_under`` ScrewHole (n = 1 to
    4), facing -Z.

    Args:
        size: panel diagonal (``2.8``).
    """

    SIZES: ClassVar[dict] = {"2.8": dict(w=86.0, h=50.0, panel="tft_2.8", hole=3.0)}

    def __init__(self, size: OneOf[SIZES] = "2.8"):
        if size not in self.SIZES:
            raise ElectronicsError(f"Unknown TFT size {size!r}; pick {list(self.SIZES)}")
        s = self.SIZES[size]
        super().__init__(s["w"], s["h"], color="red", name=f"TFT {size}")
        self.size = size
        hw, hh = s["w"] / 2.0, s["h"] / 2.0
        self.place(DisplayPanel(s["panel"]), ref="DS1", x=4.0, y=0.0, rotation=90)
        self.place(PinHeader(positions=14), ref="J1", x=-hw + 2.54, y=0.0, rotation=90,
                   side="bottom")
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * (hw - 3.0), sy * (hh - 3.0), diameter=s["hole"] + 0.2)


__all__ = ["OledModule", "CharacterLCD", "TFTModule"]
