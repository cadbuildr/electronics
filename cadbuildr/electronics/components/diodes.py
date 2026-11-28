"""Diodes and LEDs."""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import Color, Num, OneOf, part

from ..constants import COLORS, DIODES, LED_COLOR_CHOICES, LED_DIAMETERS, PITCH_100
from .._solids import add_cylinder_z, add_cylinder_x, add_lead_z
from ..errors import FootprintError
from ..footprint import ElectronicComponent, Footprint, two_pad


@part(
    category="Semiconductors/LEDs",
    name="LED (through-hole)",
    configurations={
        "5 mm red": dict(color="red", diameter=5.0),
        "3 mm green": dict(color="green", diameter=3.0),
    },
)
class LED(ElectronicComponent):
    """Through-hole LED — a coloured dome on a flanged base with two legs.

    Args:
        color: a named LED colour (red, green, yellow, blue, white, orange) or a hex colour.
        diameter: dome diameter (3 mm and 5 mm are the standard packages).
        lead_spacing: anode / cathode pitch.
    """

    def __init__(
        self,
        color: Color = "red",
        diameter: OneOf[LED_DIAMETERS] = 5.0,
        lead_spacing: Num(min=2.0, max=5.08, step=0.54) = PITCH_100,
    ):
        super().__init__()
        self.color_name = color
        self.diameter = diameter
        self.lead_spacing = lead_spacing
        hexc = LED_COLOR_CHOICES.get(color, color)

        r = diameter / 2.0
        # Flange at the base.
        add_cylinder_z(self, r + 0.3, 1.0, z0=0.0)
        # Main cylindrical body + a (approximate) domed top.
        add_cylinder_z(self, r, diameter * 0.8, z0=1.0)
        add_cylinder_z(self, r * 0.7, diameter * 0.25, z0=1.0 + diameter * 0.8)
        self.paint(hexc)

        for sx in (-1, 1):
            add_lead_z(self, sx * lead_spacing / 2.0, 0.0, radius=0.25, depth=3.0)
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name="LED_THT",
            pads=two_pad(self.lead_spacing, drill=0.8),
            courtyard=(self.diameter + 1.0, self.diameter + 1.0),
        )


@part(
    category="Semiconductors/Diodes", name="Axial diode", standard="JEDEC DO-35 / DO-41"
)
class Diode(ElectronicComponent):
    """Axial signal / rectifier diode: a black cylinder with a cathode band.

    Args:
        part_number: the diode; picks the JEDEC body (1N4148 DO-35, 1N4007 DO-41...).
        lead_spacing: hole-to-hole pitch (0.4" default).
    """

    DIODES: ClassVar[dict] = DIODES

    def __init__(
        self,
        part_number: OneOf[DIODES] = "1N4148",
        lead_spacing: Num(min=7.62, max=25.4, step=2.54) = 0.4 * 25.4,
    ):
        super().__init__()
        spec = self.DIODES.get(part_number)
        if spec is None:
            raise FootprintError(
                f"Unknown diode {part_number!r}; pick one of {list(self.DIODES)}"
            )
        self.part_number = part_number
        self.package = spec["package"]
        self.lead_spacing = lead_spacing
        body_r = float(spec["body_d"]) / 2.0
        body_l = min(float(spec["body_l"]), lead_spacing - 2.0)
        self._axis_z = body_r + 0.5
        add_cylinder_x(self, body_r, body_l, cz=self._axis_z)
        # Cathode band (cosmetic); body colour painted last so it dominates.
        add_cylinder_x(self, body_r + 0.05, 0.6, cz=self._axis_z, x0=body_l / 2.0 - 1.2)
        self.paint(COLORS.plastic_black)
        for sx in (-1, 1):
            add_lead_z(self, sx * lead_spacing / 2.0, 0.0, radius=0.22, depth=3.0)
        self.add_seat()

    def footprint(self) -> Footprint:
        drill = (
            1.2
            if self.package == "DO-201AD"
            else 0.8
            if self.package == "DO-35"
            else 1.0
        )
        return Footprint(
            name=f"D_{self.package}",
            pads=two_pad(self.lead_spacing, drill=drill),
            courtyard=(self.lead_spacing + 2.0, 2.5),
        )


__all__ = ["LED", "Diode"]
