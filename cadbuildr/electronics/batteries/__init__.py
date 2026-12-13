"""cadbuildr.electronics.batteries: cells, pack internals and pack checks.

Every number carries a published source key; see ``sources.SOURCES``.
"""

from .cells import (
    CELLS,
    COIN,
    CYLINDRICAL,
    FASTON,
    POUCH,
    POUCH_CELLS,
    PRIMARY,
    PRISMATIC,
    SIZE_REFERENCE,
    SLA,
    TOP_LENGTH_DELTA,
    CoinCell,
    CylindricalCell,
    PouchCell,
    PrimaryCell,
    PrismaticCell,
    SLABlock,
    cylindrical,
    cylindrical_envelope,
    pocket_envelope,
    prismatic,
)
from .designation import Designation, parse
from .holders import WIRED_HOLDERS, WiredCellHolder
from .interconnect import (
    BUSBAR_AMPACITY,
    STRIP_TABLE_A,
    STRIP_TABLE_B,
    Busbar,
    NickelStrip,
    busbar_for,
    strip_grade,
    strip_layers,
    strip_rating,
)
from .pack import (
    FITS,
    VENT_CLEARANCE,
    CellHolder,
    CellPack,
    CompressionFixture,
    cell_grid,
    holder_pitch,
)
from .errors import (
    BatteryError,
    CurrentLimitError,
    DesignationError,
    LayoutError,
    LoadError,
    UnknownCellError,
    UnknownValueError,
)
from .sources import SOURCES
from .checks import (
    AIR_BATTERY_WH,
    AIR_CELL_WH,
    CREEPAGE_63V,
    energy_wh,
    pack_issues,
    required_creepage,
)

LIBRARY_ID = "electronics.batteries"
LIBRARY_NAME = "Batteries"
LIBRARY_TAB = "Batteries"

TOOLBAR = {
    "tab": LIBRARY_TAB,
    "sections": [
        {
            "id": "cells",
            "label": "Cells",
            "items": [
                "CylindricalCell",
                "PrismaticCell",
                "PouchCell",
                "CoinCell",
                "PrimaryCell",
                "SLABlock",
            ],
        },
        {
            "id": "pack",
            "label": "Pack internals",
            "items": [
                "CellHolder",
                "WiredCellHolder",
                "CellPack",
                "NickelStrip",
                "Busbar",
                "CompressionFixture",
            ],
        },
    ],
}

__all__ = [
    "AIR_BATTERY_WH",
    "AIR_CELL_WH",
    "CREEPAGE_63V",
    "energy_wh",
    "pack_issues",
    "required_creepage",
    "BUSBAR_AMPACITY",
    "STRIP_TABLE_A",
    "STRIP_TABLE_B",
    "Busbar",
    "NickelStrip",
    "busbar_for",
    "strip_grade",
    "strip_layers",
    "strip_rating",
    "FITS",
    "VENT_CLEARANCE",
    "CellHolder",
    "WIRED_HOLDERS",
    "WiredCellHolder",
    "CellPack",
    "CompressionFixture",
    "cell_grid",
    "holder_pitch",
    "LoadError",
    "BatteryError",
    "CELLS",
    "COIN",
    "CYLINDRICAL",
    "CoinCell",
    "CurrentLimitError",
    "CylindricalCell",
    "Designation",
    "DesignationError",
    "FASTON",
    "LayoutError",
    "POUCH",
    "POUCH_CELLS",
    "PRIMARY",
    "PRISMATIC",
    "PouchCell",
    "PrimaryCell",
    "PrismaticCell",
    "SIZE_REFERENCE",
    "SLA",
    "SLABlock",
    "SOURCES",
    "TOOLBAR",
    "TOP_LENGTH_DELTA",
    "UnknownCellError",
    "UnknownValueError",
    "cylindrical",
    "cylindrical_envelope",
    "parse",
    "pocket_envelope",
    "prismatic",
]
