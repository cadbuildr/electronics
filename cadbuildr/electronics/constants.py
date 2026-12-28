"""Shared constants for the PCB component library.

Everything is in millimetres. The ``0.1"`` (2.54 mm) grid is the de-facto
standard pitch for through-hole parts, so most footprints are expressed as
multiples of it.
"""

from __future__ import annotations

from dataclasses import dataclass

# --- Grid / units -----------------------------------------------------------

INCH = 25.4
THOU = INCH / 1000.0  # 1 mil
PITCH_100 = 2.54  # 0.1" — the classic header / DIP pitch
PITCH_050 = 1.27  # 0.05" — fine-pitch headers
DIP_ROW_SPACING = 7.62  # 0.3" — standard narrow-DIP row spacing

# --- Board defaults ---------------------------------------------------------

DEFAULT_BOARD_THICKNESS = 1.6  # the ubiquitous FR-4 thickness
DEFAULT_COPPER_THICKNESS = 0.035  # 1 oz copper (used only for visual pads)


@dataclass(frozen=True)
class Colors:
    """Brand-ish palette so boards read clearly in the viewer."""

    board_green: str = "#0b6b3a"
    board_blue: str = "#1b3a6b"
    board_black: str = "#1b1b1b"
    board_red: str = "#8b1a1a"
    copper: str = "#c87533"
    gold: str = "#d4af37"
    silver: str = "#c0c0c0"
    tin: str = "#9aa0a6"
    plastic_black: str = "#161616"
    plastic_blue: str = "#243b6b"
    ceramic_tan: str = "#caa46a"
    resistor_beige: str = "#d8c8a0"
    led_red: str = "#d11a1a"
    led_green: str = "#1ca81c"
    led_yellow: str = "#e8c000"
    led_blue: str = "#1666d0"
    ic_black: str = "#202020"
    metal_shell: str = "#b8bcc2"


COLORS = Colors()

# Map a friendly board-color name to a hex value.
BOARD_COLOR_CHOICES: dict[str, str] = {
    "green": COLORS.board_green,
    "blue": COLORS.board_blue,
    "black": COLORS.board_black,
    "red": COLORS.board_red,
}

LED_COLOR_CHOICES: dict[str, str] = {
    "red": COLORS.led_red,
    "green": COLORS.led_green,
    "yellow": COLORS.led_yellow,
    "blue": COLORS.led_blue,
    "white": "#f4f4f0",
    "orange": "#f07818",
}


# --- Value / size tables (drive the OneOf[...] inputs of the configurables) --


def _e_series(mantissas: tuple[float, ...], decades: range) -> list[str]:
    """Value labels of an E-series over ``decades`` (powers of ten)."""
    out: list[str] = []
    for exp in decades:
        for m in mantissas:
            v = round(m * 10**exp, 6)
            if v >= 1e6:
                label = f"{v / 1e6:g}M"
            elif v >= 1e3:
                label = f"{v / 1e3:g}k"
            else:
                label = f"{v:g}"
            out.append(label)
    return out


E12 = (1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2)

# Resistances, 10 Ω .. 8.2 MΩ (E12). Carried for the BOM / silkscreen only:
# geometry never depends on the value.
RESISTOR_VALUES: list[str] = _e_series(E12, range(1, 7))

# Ceramic capacitances, 10 pF .. 4.7 µF, written the way schematics do.
CAPACITOR_VALUES: list[str] = (
    [f"{v:g}p" for v in (10, 15, 22, 33, 47, 68, 100, 150, 220, 330, 470, 680)]
    + [f"{v:g}n" for v in (1, 2.2, 4.7, 10, 22, 47, 100, 220, 470)]
    + [f"{v:g}u" for v in (1, 2.2, 4.7)]
)

# Aluminium electrolytic values (BOM only) and cans: diameter x height (mm).
ELECTROLYTIC_VALUES: list[str] = [
    "1u",
    "2.2u",
    "4.7u",
    "10u",
    "22u",
    "47u",
    "100u",
    "220u",
    "470u",
    "1000u",
    "2200u",
]
ELECTROLYTIC_CANS: dict[str, dict[str, float]] = {
    "4x5": {"diameter": 4.0, "height": 5.4, "lead_spacing": 1.5},
    "5x11": {"diameter": 5.0, "height": 11.0, "lead_spacing": 2.0},
    "6.3x11": {"diameter": 6.3, "height": 11.0, "lead_spacing": 2.5},
    "8x11.5": {"diameter": 8.0, "height": 11.5, "lead_spacing": 3.5},
    "10x12.5": {"diameter": 10.0, "height": 12.5, "lead_spacing": 5.0},
    "10x16": {"diameter": 10.0, "height": 16.0, "lead_spacing": 5.0},
    "12.5x20": {"diameter": 12.5, "height": 20.0, "lead_spacing": 5.0},
    "16x25": {"diameter": 16.0, "height": 25.0, "lead_spacing": 7.5},
}

# Axial diodes: part number -> JEDEC body (DO-35 glass / DO-41 / DO-201AD).
DIODES: dict[str, dict[str, float | str]] = {
    "1N4148": {"package": "DO-35", "body_d": 1.9, "body_l": 4.0},
    "1N914": {"package": "DO-35", "body_d": 1.9, "body_l": 4.0},
    "1N4001": {"package": "DO-41", "body_d": 2.7, "body_l": 5.2},
    "1N4007": {"package": "DO-41", "body_d": 2.7, "body_l": 5.2},
    "1N5819": {"package": "DO-41", "body_d": 2.7, "body_l": 5.2},
    "1N5408": {"package": "DO-201AD", "body_d": 5.3, "body_l": 9.5},
}

CRYSTAL_FREQUENCIES: list[str] = [
    "4MHz",
    "8MHz",
    "12MHz",
    "16MHz",
    "20MHz",
    "24MHz",
    "25MHz",
    "32.768kHz",
]

# Standard through-hole LED dome diameters (mm).
LED_DIAMETERS: list[float] = [3.0, 5.0, 8.0, 10.0]

# Header pitches (mm): 0.1", 2.0 mm, 0.05".
HEADER_PITCHES: list[float] = [PITCH_100, 2.0, PITCH_050]

# Screw-terminal pitches (mm).
TERMINAL_PITCHES: list[float] = [5.08, 5.0, 3.5, 2.54]

# Tactile switches: footprint size -> body / actuator / lead pattern (mm).
TACTILE_SIZES: dict[str, dict[str, float]] = {
    "6x6": {
        "body": 6.0,
        "height": 3.5,
        "cap_d": 3.4,
        "cap_h": 1.5,
        "pad_x": 6.5,
        "pad_y": 4.5,
    },
    "6x6x4.3": {  # the low plunger: 4.3 mm from the board to its top
        "body": 6.0,
        "height": 3.5,
        "cap_d": 3.4,
        "cap_h": 0.8,
        "pad_x": 6.5,
        "pad_y": 4.5,
    },
    "12x12": {
        "body": 12.0,
        "height": 4.3,
        "cap_d": 6.8,
        "cap_h": 3.0,
        "pad_x": 12.5,
        "pad_y": 5.0,
    },
}

# Pin counts the DIP / SOIC / QFP inputs offer.
DIP_PIN_COUNTS: list[int] = [4, 6, 8, 14, 16, 18, 20, 24, 28, 32, 40]
SOIC_PIN_COUNTS: list[int] = [8, 14, 16, 18, 20, 24, 28]
QFP_PIN_COUNTS: list[int] = [32, 44, 48, 56, 64, 80, 100, 144]

# PCB thicknesses a fab offers (mm).
BOARD_THICKNESSES: list[float] = [0.6, 0.8, 1.0, 1.2, 1.6, 2.0]

# Metric screw a round mounting hole of a given diameter takes (clearance).
MOUNT_SCREWS: tuple[tuple[float, str], ...] = (
    (2.0, "M2"),
    (2.5, "M2.5"),
    (3.0, "M3"),
    (4.0, "M4"),
    (5.0, "M5"),
    (6.0, "M6"),
)


def screw_for_hole(diameter: float) -> str:
    """The largest metric screw that passes a hole of ``diameter`` mm
    (3.2 -> ``M3``, 2.75 -> ``M2.5``)."""
    fits = [size for nominal, size in MOUNT_SCREWS if nominal < diameter]
    if not fits:
        from .errors import ElectronicsError

        raise ElectronicsError(
            f"mounting hole of {diameter} mm is too small for an M2 screw; use >= 2.2 mm"
        )
    return fits[-1]
