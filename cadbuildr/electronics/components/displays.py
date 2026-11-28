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
    standard='0.96" / 1.3" OLED, 16x2 / 20x4 character LCD',
)
class DisplayPanel(ElectronicComponent):
    """A flat display panel (glass on a bezel) seated on its carrier board.

    Args:
        size: the panel: ``oled_0.96`` (SSD1306 128x64), ``oled_1.3``
            (SH1106), ``lcd_1602`` or ``lcd_2004`` (HD44780 character LCDs).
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
