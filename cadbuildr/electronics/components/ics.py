"""Integrated circuits: DIP (through-hole) and SOIC/QFP (surface mount).

These are the quick, hand-built packages (pin count + pitch). For exact
JEDEC / IPC-7351 land patterns of a named package use the catalog-driven
configurables in :mod:`cadbuildr.electronics.packages` (``DualInlinePackage``,
``SmallOutlinePackage``, ``QuadFlatPackage``, ``QFNPackage``...).
"""

from __future__ import annotations

from cadbuildr.foundation.library import Num, OneOf, part

from ..constants import (
    COLORS,
    DIP_PIN_COUNTS,
    DIP_ROW_SPACING,
    PITCH_100,
    QFP_PIN_COUNTS,
    SOIC_PIN_COUNTS,
)
from .._solids import (
    add_box,
    add_cylinder_z,
    add_gullwing_x,
    add_gullwing_y,
    add_pin_z,
    add_polygon_x,
)
from ..errors import FootprintError
from ..footprint import ElectronicComponent, Footprint, Pad


@part(
    category="ICs/Through-hole",
    name="DIP IC",
    standard='JEDEC MS-001 (0.3" rows)',
    configurations={
        "DIP-8 (555, op-amp)": dict(pins=8),
        "DIP-14 (74xx logic)": dict(pins=14),
        "DIP-28 (ATmega328P)": dict(pins=28),
        "DIP-40 wide (Z80, 8051)": dict(pins=40, row_spacing=15.24),
    },
)
class DIP(ElectronicComponent):
    """Dual-in-line package IC (e.g. ATmega328, 555, logic chips).

    Example::

        from cadbuildr.electronics import DIP

        DIP(pins=8)

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        pins: total pin count (even).
        row_spacing: distance between the two pin rows (7.62 narrow, 15.24 wide).
        pitch: pin pitch along a row.
        label: marking, for the BOM only.
    """

    def __init__(
        self,
        pins: OneOf[DIP_PIN_COUNTS] = 28,
        row_spacing: OneOf[[DIP_ROW_SPACING, 10.16, 15.24]] = DIP_ROW_SPACING,
        pitch: Num(min=1.778, max=2.54, step=0.001) = PITCH_100,
        label: str = "DIP",
    ):
        super().__init__()
        pins = int(pins)
        if pins % 2 != 0 or pins < 2:
            raise FootprintError(f"DIP pin count must be even and >= 2 (got {pins})")
        self.pins = pins
        self.row_spacing = row_spacing
        self.pitch = pitch
        self.label = label
        per_row = pins // 2

        # Black body.
        body_len = per_row * pitch
        add_box(self, body_len, row_spacing - 1.5, 3.5, z0=0.5)
        self.paint(COLORS.ic_black)
        # Orientation notch.
        add_cylinder_z(self, 0.9, 0.6, cx=-body_len / 2.0 + 0.9, cy=0.0, z0=3.4)
        self.paint(COLORS.plastic_black)

        # Build pads + matching legs.
        self._pads: list[Pad] = []
        x0 = -(per_row - 1) * pitch / 2.0
        n = 1
        # Bottom row (left→right), then top row (right→left) — DIP numbering.
        for c in range(per_row):
            self._pads.append(
                Pad(
                    x0 + c * pitch,
                    -row_spacing / 2.0,
                    drill=0.8,
                    pad_diameter=1.6,
                    name=str(n),
                )
            )
            n += 1
        for c in range(per_row - 1, -1, -1):
            self._pads.append(
                Pad(
                    x0 + c * pitch,
                    row_spacing / 2.0,
                    drill=0.8,
                    pad_diameter=1.6,
                    name=str(n),
                )
            )
            n += 1
        for pad in self._pads:
            add_pin_z(self, pad.x, pad.y, 0.5, top=0.8, bottom=-3.2)
        # Single colour per Part; the black body dominates over the legs.
        self.paint(COLORS.ic_black)
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"DIP-{self.pins}",
            pads=self._pads,
            courtyard=(self.pins // 2 * self.pitch + 1.0, self.row_spacing + 2.0),
        )


@part(category="ICs/Surface-mount", name="SOIC IC", standard="JEDEC MS-012")
class SOIC(ElectronicComponent):
    """Small-outline IC (gull-wing SMD). No drills — copper lands only.

    Example::

        from cadbuildr.electronics import SOIC

        SOIC(pins=8, pitch=1.27, body_width=3.9)

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        pins: total pin count (even).
        pitch: lead pitch.
        body_width: body width across the two lead rows (3.9 narrow, 7.5 wide).
    """

    def __init__(
        self,
        pins: OneOf[SOIC_PIN_COUNTS] = 8,
        pitch: OneOf[[1.27, 0.65, 0.5]] = 1.27,
        body_width: OneOf[[3.9, 5.3, 7.5]] = 3.9,
    ):
        super().__init__()
        pins = int(pins)
        if pins % 2 != 0 or pins < 2:
            raise FootprintError(f"SOIC pin count must be even and >= 2 (got {pins})")
        self.pins = pins
        self.pitch = pitch
        self.body_width = body_width
        per_row = pins // 2
        # JEDEC MS-012 body length: 4.9 mm for SOIC-8 (4 * 1.27 - 0.18).
        body_len = (per_row - 1) * pitch + max(1.09, pitch * 0.86)
        body_h = 1.5
        z0 = 0.15
        chamf = 0.25
        bw2 = body_width / 2.0
        # Beveled plastic body (trapezoidal cross-section along X).
        body_pts = [
            (-bw2 + chamf, z0),
            (bw2 - chamf, z0),
            (bw2, z0 + body_h * 0.45),
            (bw2, z0 + body_h * 0.55),
            (bw2 - chamf, z0 + body_h),
            (-bw2 + chamf, z0 + body_h),
            (-bw2, z0 + body_h * 0.55),
            (-bw2, z0 + body_h * 0.45),
        ]
        add_polygon_x(self, body_pts, -body_len / 2.0, body_len / 2.0)
        # Recessed pin-1 dimple.
        add_cylinder_z(
            self,
            0.35,
            0.25,
            cx=-body_len / 2.0 + 0.75,
            cy=-bw2 + 0.75,
            z0=z0 + body_h - 0.2,
            cut=True,
        )

        # Gull-wing SMD leads on both sides.
        lead_w = min(0.45, pitch * 0.38)
        lead_span = 1.05
        z_mid = z0 + body_h * 0.5
        x0 = -(per_row - 1) * pitch / 2.0
        for c in range(per_row):
            lx = x0 + c * pitch
            add_gullwing_y(self, lx, bw2, -1, lead_w, z_mid, span=lead_span)
            add_gullwing_y(self, lx, bw2, +1, lead_w, z_mid, span=lead_span)
        self.paint(COLORS.ic_black)

        land_y = bw2 + 0.5
        self._pads: list[Pad] = []
        n = 1
        for c in range(per_row):
            self._pads.append(
                Pad(x0 + c * pitch, -land_y, drill=0.0, pad_diameter=0.6, name=str(n))
            )
            n += 1
        for c in range(per_row - 1, -1, -1):
            self._pads.append(
                Pad(x0 + c * pitch, land_y, drill=0.0, pad_diameter=0.6, name=str(n))
            )
            n += 1
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"SOIC-{self.pins}",
            pads=self._pads,
            courtyard=(self.pins // 2 * self.pitch + 1.0, self.body_width + 2.0),
        )


@part(category="ICs/Surface-mount", name="QFP IC", standard="JEDEC MS-026")
class QFP(ElectronicComponent):
    """Quad flat package (SMD, pins on all four sides).

    Example::

        from cadbuildr.electronics import QFP

        QFP(pins=32, pitch=0.8, body=7.0)

    Frame (default inputs, mm): ``seat`` at (0, 0, 0), facing -Z.

    Args:
        pins: total pin count (divisible by 4).
        pitch: lead pitch.
        body: square body size.
    """

    def __init__(
        self,
        pins: OneOf[QFP_PIN_COUNTS] = 32,
        pitch: OneOf[[0.8, 0.65, 0.5, 0.4]] = 0.8,
        body: Num(min=3.0, max=40.0, step=0.5) = 7.0,
    ):
        super().__init__()
        pins = int(pins)
        if pins % 4 != 0 or pins < 4:
            raise FootprintError(f"QFP pin count must be divisible by 4 (got {pins})")
        self.pins = pins
        self.pitch = pitch
        self.body = body
        per_side = pins // 4
        body_h = 1.0
        z0 = 0.1
        b2 = body / 2.0
        chamf = 0.18
        body_pts = [
            (-b2 + chamf, z0),
            (b2 - chamf, z0),
            (b2, z0 + body_h * 0.45),
            (b2, z0 + body_h * 0.55),
            (b2 - chamf, z0 + body_h),
            (-b2 + chamf, z0 + body_h),
            (-b2, z0 + body_h * 0.55),
            (-b2, z0 + body_h * 0.45),
        ]
        add_polygon_x(self, body_pts, -b2, b2)
        # Recessed pin-1 dimple.
        add_cylinder_z(
            self,
            0.45,
            0.25,
            cx=-b2 + 1.1,
            cy=-b2 + 1.1,
            z0=z0 + body_h - 0.2,
            cut=True,
        )

        # Gull-wing SMD leads on all four sides (1.0 mm span -> 9.0 mm over 7 mm TQFP).
        lead_w = min(0.38, pitch * 0.45)
        lead_span = 1.0
        z_mid = z0 + body_h * 0.5
        x0 = -(per_side - 1) * pitch / 2.0
        for c in range(per_side):
            pos = x0 + c * pitch
            add_gullwing_y(self, pos, b2, -1, lead_w, z_mid, span=lead_span, thickness=0.16)
            add_gullwing_y(self, pos, b2, +1, lead_w, z_mid, span=lead_span, thickness=0.16)
            add_gullwing_x(self, pos, b2, -1, lead_w, z_mid, span=lead_span, thickness=0.16)
            add_gullwing_x(self, pos, b2, +1, lead_w, z_mid, span=lead_span, thickness=0.16)
        self.paint(COLORS.ic_black)

        land = b2 + 0.6
        self._pads: list[Pad] = []
        n = 1
        for c in range(per_side):  # bottom
            self._pads.append(
                Pad(x0 + c * pitch, -land, drill=0.0, pad_diameter=0.45, name=str(n))
            )
            n += 1
        for c in range(per_side):  # right
            self._pads.append(
                Pad(land, x0 + c * pitch, drill=0.0, pad_diameter=0.45, name=str(n))
            )
            n += 1
        for c in range(per_side - 1, -1, -1):  # top
            self._pads.append(
                Pad(x0 + c * pitch, land, drill=0.0, pad_diameter=0.45, name=str(n))
            )
            n += 1
        for c in range(per_side - 1, -1, -1):  # left
            self._pads.append(
                Pad(-land, x0 + c * pitch, drill=0.0, pad_diameter=0.45, name=str(n))
            )
            n += 1
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"QFP-{self.pins}",
            pads=self._pads,
            courtyard=(self.body + 3.0, self.body + 3.0),
        )


__all__ = ["DIP", "SOIC", "QFP"]
