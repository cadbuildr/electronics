"""Display panels: the glass + bezel a display module carries on its board.

The panel is the part; the module (its carrier PCB with headers and
mounting holes) is in :mod:`cadbuildr.electronics.boards.displays`. The
``screen`` anchor (+Z out of the glass, at the centre of the active area)
carries a ``ConnectorPort`` of kind ``display-<size>``: cut a front-panel
window to it.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import OneOf, part

from .._solids import add_box
from ..errors import FootprintError
from ..footprint import ElectronicComponent, Footprint


@part(
    category="Displays",
    name="Display panel",
    standard='0.91" / 0.96" / 1.3" OLED, 2.4" / 2.8" TFT, 16x2 / 20x4 LCD',
)
class DisplayPanel(ElectronicComponent):
    """A flat display panel (glass on a bezel) seated on its carrier board.

    Example::

        from cadbuildr.electronics import DisplayPanel

        DisplayPanel(size="oled_0.96")

    Args:
        size: the panel: ``oled_0.91`` (SSD1306 128x32), ``oled_0.96``
            (SSD1306 128x64), ``oled_1.3`` (SH1106), ``tft_2.4`` / ``tft_2.8``
            (ILI9341 240x320), ``lcd_1602`` or ``lcd_2004`` (HD44780).

    The ``screen`` port is sized to the real **active area** (the window
    an enclosure cuts), centred ``dy`` from the glass centre.
    """

    PANELS: ClassVar[dict] = {
        # glass w, h, thickness; active area w, h; centre offset y; colours
        "oled_0.96": dict(
            w=26.7,
            h=19.3,
            t=1.5,
            aw=21.74,
            ah=10.86,
            dy=-1.0,
            bezel="#101010",
            glass="#1a1a2e",
        ),
        "oled_1.3": dict(
            w=34.5,
            h=23.0,
            t=1.6,
            aw=29.42,
            ah=14.7,
            dy=-1.0,
            bezel="#101010",
            glass="#1a1a2e",
        ),
        # 0.91" 128x32 SSD1306 COG panel (Adafruit #4440 tech details:
        # module 46.30 x 11.50 x 1.45 incl. the FPC tail; glass Estimated)
        "oled_0.91": dict(
            w=30.0,
            h=11.5,
            t=1.45,
            aw=22.38,
            ah=5.58,
            dy=0.0,
            bezel="#101010",
            glass="#1a1a2e",
        ),
        # 2.4" 240x320 ILI9341 TFT: active area 36.72 x 48.96 (ILI9341
        # panel spec); glass outline Estimated
        "tft_2.4": dict(
            w=42.72,
            h=60.26,
            t=2.3,
            aw=36.72,
            ah=48.96,
            dy=1.5,
            bezel="#181818",
            glass="#101820",
        ),
        # 2.8" 240x320 ILI9341 TFT: active area 43.2 x 57.6 (lcdwiki
        # MSP2807); glass outline Estimated
        "tft_2.8": dict(
            w=50.0,
            h=69.2,
            t=2.5,
            aw=43.2,
            ah=57.6,
            dy=2.0,
            bezel="#181818",
            glass="#101820",
        ),
        "lcd_1602": dict(
            w=71.2,
            h=24.2,
            t=7.0,
            aw=64.5,
            ah=13.8,
            dy=0.0,
            bezel="#202020",
            glass="#3b7a2a",
        ),
        "lcd_2004": dict(
            w=97.0,
            h=40.0,
            t=9.5,
            aw=76.0,
            ah=25.2,
            dy=0.0,
            bezel="#202020",
            glass="#2a4d8f",
        ),
    }

    def __init__(self, size: OneOf[PANELS] = "oled_0.96"):
        super().__init__()
        if size not in self.PANELS:
            raise FootprintError(f"Unknown display {size!r}; pick {list(self.PANELS)}")
        p = self.PANELS[size]
        self.size = size
        self._w, self._h = p["w"], p["h"]
        add_box(self, p["w"], p["h"], p["t"], z0=0.0)
        self.paint(p["glass"])
        self.add_port(
            f"display-{size}",
            p["aw"],
            p["ah"],
            (0.0, p["dy"], float(p["t"])),
            (0.0, 0.0, 1.0),
            name="screen",
        )
        self.add_seat()

    def footprint(self) -> Footprint:
        # Panels are glued / taped to the carrier and wired by a flex or the
        # module header: no land pattern of their own.
        return Footprint(
            name=f"DISPLAY_{self.size.upper()}", pads=[], courtyard=(self._w, self._h)
        )


__all__ = ["DisplayPanel"]
