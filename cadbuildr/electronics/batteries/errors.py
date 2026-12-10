"""Named errors: a battery part that cannot be built says why, loudly."""

from __future__ import annotations

from cadbuildr.electronics.errors import ElectronicsError


class BatteryError(ElectronicsError):
    """Base error of cadbuildr.electronics.batteries."""


class UnknownCellError(BatteryError):
    """The cell (size, SKU or model) is not in the catalogue."""


class UnknownValueError(BatteryError):
    """The published sources mark this figure ``unknown``: no public source was
    found, so the library will not invent it. Pass the value from your own
    datasheet (the message names the input)."""


class DesignationError(BatteryError):
    """A cell designation (IEC 61960 or trade code) cannot be parsed."""


class CurrentLimitError(BatteryError):
    """A strip, busbar or wire carries more current than its sourced rating."""


class LoadError(BatteryError):
    """A rod, plate or closure is loaded past the allowable you gave."""


class LayoutError(BatteryError):
    """A pack layout is impossible (counts, spacing, grid)."""


__all__ = [
    "BatteryError",
    "CurrentLimitError",
    "DesignationError",
    "LayoutError",
    "LoadError",
    "UnknownCellError",
    "UnknownValueError",
]
