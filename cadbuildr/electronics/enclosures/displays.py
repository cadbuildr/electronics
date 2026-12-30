"""Display modules as enclosure contents, and the window pane for them.

``DisplayModule(model)`` is a breakout-style display (PCB + glass / bezel
on top, four mounting holes) that carries the interfaces an enclosure reads:
``bottom``, ``mount_<n>[_under]`` and a ``PanelFeature(kind="display")``
sized to the **viewing area**, +Z up at the glass top. In a printed lid the
enclosure cuts a window of the viewing area and, from the inside, a pocket
for a ``WindowPane`` (acrylic / polycarbonate) that is connected into it.

Estimated: every module dimension in DISPLAYS (nominal values of the
common breakouts: 0.96" / 1.3" I2C OLED, 2.4" SPI TFT, 16x2 character LCD;
check your module's drawing), and the pane overlap (4 mm a side).

"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace, ScrewHole
from cadbuildr.foundation.library import Num, OneOf
from cadbuildr.electronics._library import part  # ids electronics.enclosures:<Class>

from .errors import EnclosureError
from .features import box, cylinders
from .interfaces import PanelFeature

# model: pcb (w, h, t), glass (w, h, height above pcb, y offset), viewing
# area (w, h, y offset), holes (dx, dy pattern, size), colour of the glass.
DISPLAYS: dict = {
    "OLED 0.96in SSD1306": dict(
        pcb=(27.3, 27.8, 1.2),
        glass=(26.7, 19.3, 1.6, 0.3),
        view=(21.7, 10.9, 1.0),
        holes=(23.0, 23.5, "M2"),
        glass_color="#0b0d10",
    ),
    "OLED 1.3in SH1106": dict(
        pcb=(35.4, 33.5, 1.2),
        glass=(34.5, 23.0, 1.6, 0.5),
        view=(29.4, 14.7, 1.5),
        holes=(30.4, 28.4, "M2"),
        glass_color="#0b0d10",
    ),
    "TFT 2.4in ILI9341": dict(
        pcb=(77.2, 42.7, 1.6),
        glass=(60.0, 42.0, 3.5, 0.0),
        view=(49.0, 36.7, 0.0),
        holes=(73.0, 37.6, "M3"),
        glass_color="#12161c",
    ),
    "LCD 16x2 HD44780": dict(
        pcb=(80.0, 36.0, 1.6),
        glass=(71.2, 24.2, 7.0, 0.0),
        view=(64.5, 14.5, 0.0),
        holes=(75.0, 31.0, "M3"),
        glass_color="#2e5d2e",
    ),
}


@part(
    category="Displays",
    name="Display module",
    standard="Breakout OLED / TFT / character LCD",
    configurations={
        "0.96in OLED": dict(model="OLED 0.96in SSD1306"),
        "16x2 LCD": dict(model="LCD 16x2 HD44780"),
    },
)
class DisplayModule(Part):
    """A display breakout: PCB on z = 0..t, glass / bezel above it.

    Example::

        from cadbuildr.electronics.enclosures import DisplayModule

        DisplayModule(model="OLED 0.96in SSD1306")

    Interfaces (default inputs, mm): ``bottom`` PlaneFace at (0, 0, 0), facing
    -Z; ``mount_<n>`` ScrewHole (n = 1 to 4), facing +Z; ``mount_<n>_under``
    ScrewHole (n = 1 to 4), facing -Z; ``view`` PanelFeature at (0, 1, 2.8),
    facing +Z.

    Args:
        model: display model (DISPLAYS).
    """

    MODELS: ClassVar[dict] = DISPLAYS

    def __init__(self, model: OneOf[DISPLAYS] = "OLED 0.96in SSD1306"):
        if model not in self.MODELS:
            raise EnclosureError(
                f"Unknown display {model!r}; pick one of {list(self.MODELS)}"
            )
        d = self.MODELS[model]
        pw, ph, pt = d["pcb"]
        gw, gh, gz, gy = d["glass"]
        vw, vh, vy = d["view"]
        hx, hy, size = d["holes"]
        self.model, self.spec = model, d
        box(self, (-pw / 2, -ph / 2, 0.0), (pw / 2, ph / 2, pt))
        hole_d = float(size.lstrip("M")) + 0.4
        cylinders(
            self,
            [(sx * hx / 2, sy * hy / 2) for sx in (-1, 1) for sy in (-1, 1)],
            hole_d / 2,
            -0.01,
            pt + 0.01,
            cut=True,
        )
        box(self, (-gw / 2, gy - gh / 2, pt - 0.01), (gw / 2, gy + gh / 2, pt + gz))
        self.paint(d["glass_color"])
        self.add_interface(
            PlaneFace(name="bottom"),
            self.add_anchor(make_anchor("bottom", z_down=True)),
        )
        for i, (sx, sy) in enumerate(((-1, 1), (1, 1), (1, -1), (-1, -1)), start=1):
            x, y = sx * hx / 2, sy * hy / 2
            self.add_interface(
                ScrewHole(size=size, depth=pt),
                self.add_anchor(make_anchor(f"mount_{i}", (x, y, pt))),
                group="mount",
            )
            self.add_interface(
                ScrewHole(size=size, depth=pt),
                self.add_anchor(
                    make_anchor(f"mount_{i}_under", (x, y, 0.0), z_down=True)
                ),
                group="mount_under",
            )
        top = self.add_anchor(make_anchor("view", (0.0, vy, pt + gz)))
        self.add_interface(
            PanelFeature(kind="display", width=vw, height=vh), top, group="features"
        )

    def bom_line(self) -> dict:
        return {"item": f"Display module {self.model}", "category": "Displays"}


@part(category="Displays", name="Window pane", standard="Acrylic / polycarbonate sheet")
class WindowPane(Part):
    """A flat clear pane, z = 0..thickness; ``face`` (+Z, top) seats against
    the ceiling of a lid's pane pocket.

    Example::

        from cadbuildr.electronics.enclosures import WindowPane

        WindowPane(width=30, height=20, thickness=1.0)

    Args:
        width: pane width.
        height: pane height.
        thickness: sheet thickness.
    """

    def __init__(
        self,
        width: Num(min=5, max=300, step=0.5) = 30,
        height: Num(min=5, max=300, step=0.5) = 20,
        thickness: Num(min=0.5, max=4, step=0.1) = 1.0,
    ):
        box(self, (-width / 2, -height / 2, 0.0), (width / 2, height / 2, thickness))
        self.paint("#cfe8f5")
        self.width, self.height, self.thickness = (
            float(width),
            float(height),
            float(thickness),
        )
        self.add_interface(
            PlaneFace(name="face"),
            self.add_anchor(make_anchor("face", (0.0, 0.0, float(thickness)))),
        )

    def bom_line(self) -> dict:
        return {
            "item": f"Window pane {self.width:g} x {self.height:g} x {self.thickness:g} mm, clear acrylic",
            "category": "Displays",
        }


__all__ = ["DISPLAYS", "DisplayModule", "WindowPane"]
