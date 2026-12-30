"""Passive components: resistors and capacitors (through-hole and SMD)."""

from __future__ import annotations

from typing import ClassVar, Optional

from cadbuildr.foundation.library import Color, Num, OneOf, part

from ..constants import (
    CAPACITOR_VALUES,
    COLORS,
    ELECTROLYTIC_CANS,
    ELECTROLYTIC_VALUES,
    PITCH_100,
    RESISTOR_VALUES,
)
from .._solids import add_box, add_cylinder_x, add_cylinder_y, add_cylinder_z, add_lead_z
from ..errors import FootprintError
from ..footprint import ElectronicComponent, Footprint, Pad, two_pad


@part(
    category="Passives/Resistors",
    name="Axial resistor",
    standard="IEC 60062 (E12 values)",
    configurations={
        '1/4 W (0.4" pitch)': dict(lead_spacing=10.16),
        '1/2 W (0.5" pitch)': dict(lead_spacing=12.7, body_length=9.0, body_radius=1.6),
    },
)
class Resistor(ElectronicComponent):
    """Axial through-hole resistor (the classic banded cylinder on two legs).

    Example::

        from cadbuildr.electronics import Resistor

        Resistor(lead_spacing=10.16)

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        resistance: value, for the BOM / silkscreen only (never changes
            geometry), or any other text (it only names the part in the BOM).
        lead_spacing: hole-to-hole pitch (0.4" for a 1/4 W part).
        body_length: body length (clamped to leave 1 mm of lead each side).
        body_radius: body radius.
        color: body colour.
    """

    def __init__(
        self,
        resistance: OneOf[RESISTOR_VALUES] = "1k",
        lead_spacing: Num(min=5.08, max=25.4, step=2.54) = 0.4 * 25.4,
        body_length: Num(min=2.0, max=20.0, step=0.1) = 6.3,
        body_radius: Num(min=0.5, max=4.0, step=0.05) = 1.15,
        color: Color = COLORS.resistor_beige,
    ):
        super().__init__()
        if lead_spacing <= 2.0:
            raise FootprintError(
                f"Resistor lead_spacing {lead_spacing} mm leaves no room for the body; use >= 5.08"
            )
        self.resistance = resistance
        self.lead_spacing = lead_spacing
        self.body_length = min(body_length, lead_spacing - 2.0)
        self.body_radius = body_radius
        self._axis_z = body_radius + 0.6  # lift the body off the board

        # Body — a horizontal cylinder along X.
        add_cylinder_x(self, body_radius, self.body_length, cz=self._axis_z)
        self.paint(color)

        # Two leads dropping into the board at the hole positions.
        for sx in (-1, 1):
            add_lead_z(self, sx * lead_spacing / 2.0, 0.0, radius=0.25, depth=3.0)
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name="R_AXIAL",
            pads=two_pad(self.lead_spacing, drill=0.8),
            courtyard=(self.lead_spacing + 2.0, 2 * self.body_radius + 1.0),
        )


@part(
    category="Passives/Resistors", name="SMD chip resistor", standard="EIA chip sizes"
)
class ResistorSMD(ElectronicComponent):
    """Surface-mount chip resistor (0805 by default). No board holes — the
    footprint is pure copper land.

    Example::

        from cadbuildr.electronics import ResistorSMD

        ResistorSMD(resistance="10k", size="0805")

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        resistance: value, for the BOM / silkscreen only, or any other text (it
            only names the part in the BOM).
        size: imperial chip code.
    """

    SIZES: ClassVar[dict[str, tuple]] = {
        # imperial code: (length, width, height, pad pitch, pad size)
        "0402": (1.0, 0.5, 0.35, 1.0, 0.55),
        "0603": (1.6, 0.8, 0.45, 1.5, 0.8),
        "0805": (2.0, 1.25, 0.5, 1.9, 1.0),
        "1206": (3.2, 1.6, 0.55, 3.0, 1.2),
        "2512": (6.35, 3.2, 0.55, 6.0, 1.8),
    }

    def __init__(
        self,
        resistance: OneOf[RESISTOR_VALUES] = "10k",
        size: OneOf[SIZES] = "0805",
    ):
        super().__init__()
        if size not in self.SIZES:
            raise FootprintError(f"Unknown chip size {size!r}; pick {list(self.SIZES)}")
        self.resistance = resistance
        self.size = size
        length, width, height, self._pitch, self._pad = self.SIZES[size]
        self._length = length

        add_box(self, length, width, height, z0=0.0)
        # Metallised end caps (cosmetic). The kernel paints a Part a single
        # colour, so the final paint() below sets the dominant body colour.
        for sx in (-1, 1):
            add_box(self, length * 0.18, width, height, cx=sx * length * 0.41, z0=0.0)
        self.paint(COLORS.ic_black)
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"R_{self.size}",
            pads=[
                Pad(-self._pitch / 2, 0.0, drill=0.0, pad_diameter=self._pad, name="1"),
                Pad(self._pitch / 2, 0.0, drill=0.0, pad_diameter=self._pad, name="2"),
            ],
            courtyard=(self._length + 1.0, 1.6),
        )


@part(category="Passives/Capacitors", name="Ceramic capacitor (radial)")
class CeramicCapacitor(ElectronicComponent):
    """Radial ceramic disc / MLCC capacitor on two legs.

    Example::

        from cadbuildr.electronics import CeramicCapacitor

        CeramicCapacitor(value="100n", lead_spacing=2.54)

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        value: capacitance, for the BOM only, or any other text (it only names
            the part in the BOM).
        lead_spacing: hole-to-hole pitch (0.1" or 0.2").
    """

    def __init__(
        self,
        value: OneOf[CAPACITOR_VALUES] = "100n",
        lead_spacing: Num(min=2.54, max=7.62, step=2.54) = PITCH_100,
    ):
        super().__init__()
        self.value = value
        self.lead_spacing = lead_spacing
        # Dipped ceramic disc body: rounded coin face along Y + epoxy lead shoulders.
        disc_r = max(2.5, lead_spacing * 0.95)
        disc_t = 2.4
        cz = disc_r + 1.8
        add_cylinder_y(self, disc_r, -disc_t * 0.32, disc_t * 0.32, cz=cz)
        add_cylinder_y(self, disc_r * 0.86, -disc_t * 0.5, disc_t * 0.5, cz=cz)
        for sx in (-1, 1):
            lx = sx * lead_spacing / 2.0
            # Epoxy dip shoulder around each lead exiting the bottom of the disc.
            add_cylinder_z(self, 0.55, 1.6, cx=lx, cy=0.0, z0=1.2)
            # Wire lead running from inside the disc down through the board.
            add_cylinder_z(self, 0.25, cz - 0.5 + 3.0, cx=lx, cy=0.0, z0=-3.0)
        self.paint(COLORS.ceramic_tan)
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name="C_DISC",
            pads=two_pad(self.lead_spacing, drill=0.7),
            courtyard=(self.lead_spacing + 2.0, 2.0),
        )


@part(category="Passives/Capacitors", name="Electrolytic capacitor (radial)")
class ElectrolyticCapacitor(ElectronicComponent):
    """Radial aluminium electrolytic capacitor (the cylindrical can).

    Example::

        from cadbuildr.electronics import ElectrolyticCapacitor

        ElectrolyticCapacitor(value="100u", diameter=6.3, height=11.0)

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        value: capacitance, for the BOM only, or any other text (it only names
            the part in the BOM).
        diameter: can diameter (ignored when ``can`` is given).
        height: can height above the board (ignored when ``can`` is given).
        lead_spacing: hole-to-hole pitch (ignored when ``can`` is given).
        color: sleeve colour.
        can: a standard can size ("6.3x11"...) that sets diameter, height and
            lead spacing at once.
    """

    CANS: ClassVar[dict] = ELECTROLYTIC_CANS

    def __init__(
        self,
        value: OneOf[ELECTROLYTIC_VALUES] = "100u",
        diameter: Num(min=3.0, max=35.0, step=0.1) = 6.3,
        height: Num(min=3.0, max=60.0, step=0.5) = 11.0,
        lead_spacing: Num(min=1.5, max=10.0, step=0.5) = 2.5,
        color: Color = COLORS.plastic_blue,
        can: Optional[OneOf[CANS]] = None,
    ):
        super().__init__()
        if can is not None:
            if can not in self.CANS:
                raise FootprintError(
                    f"Unknown can size {can!r}; pick {list(self.CANS)}"
                )
            spec = self.CANS[can]
            diameter, height = spec["diameter"], spec["height"]
            lead_spacing = spec["lead_spacing"]
        if lead_spacing >= diameter:
            raise FootprintError(
                f"lead_spacing {lead_spacing} mm does not fit under a {diameter} mm can"
            )
        self.value = value
        self.diameter = diameter
        self.height = height
        self.lead_spacing = lead_spacing
        self.can = can
        base_z = 0.8
        # Crimped base disc (darker) then the can; final paint() wins for the
        # whole Part, so paint the can colour last.
        add_cylinder_z(self, diameter / 2.0 + 0.1, base_z, z0=0.0)
        add_cylinder_z(self, diameter / 2.0, height, z0=base_z)
        self.paint(color)
        for sx in (-1, 1):
            add_lead_z(self, sx * lead_spacing / 2.0, 0.0, radius=0.3, depth=3.0)
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name="CP_RADIAL",
            pads=two_pad(self.lead_spacing, drill=0.9),
            courtyard=(self.diameter + 1.0, self.diameter + 1.0),
        )


__all__ = [
    "Resistor",
    "ResistorSMD",
    "CeramicCapacitor",
    "ElectrolyticCapacitor",
]
