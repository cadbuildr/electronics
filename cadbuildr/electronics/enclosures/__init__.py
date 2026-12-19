"""Enclosures generated around what goes inside.

``Enclosure(contents=[...], style=...)`` reads each content's extents,
seat, mounting holes (``ScrewHole`` group ``mount_under``) and openings
(``ConnectorPort`` / ``PanelFeature``) and builds a case in a manufacturing
style: a 3D-printed shell, a sheet-metal U + lid, a laser-cut flat-pack box
or an extruded-aluminium project box. Bosses go under the holes, cutouts on
the wall each port faces, windows over LEDs and buttons — and every one is
loop-checked with ``connect``, so a moved connector fails loudly.
"""

from . import interfaces  # noqa: F401  (registers the enclosure mate rules)
from .contents import BOARD_MOUNTS, ContentInfo, ensure_board_interfaces, read_content
from .enclosure import BOARDS, BoardEnclosure, Enclosure, parse_ip
from .errors import ContentsError, EnclosureError, FitError
from .fit import Fit, compute_fit
from .hardware import (
    BatteryHolder,
    ButtonCap,
    CableGland,
    DEGASSING_VENTS,
    GLANDS,
    MEMBRANE_VENTS,
    MembraneVent,
    DinRail,
    gland_for,
    HeatSetInsert,
    RackPanel,
    Spacer,
)
from .styles import (
    EXTRUDED_SERIES,
    STYLES,
    ExtrudedBox,
    FlatPackBox,
    PrintedShell,
    RackShell,
    SheetMetalShell,
    Style,
    make_style,
)
from .din import DinHousing
from .displays import DISPLAYS, DisplayModule, WindowPane
from .panel_parts import PANEL_PARTS, PanelMountPart
from .stack import PiHat, PiHatStack, Stack
from .showcase import SensorBreakout, WeatherStation
from .battery import (
    POUCH_CELLS,
    CellPack,
    CellTestFixture,
    CellTray,
    PouchCell,
    PrismaticCell,
)

LIBRARY_ID = "electronics.enclosures"
LIBRARY_NAME = "Enclosures"
LIBRARY_TAB = "Enclosures"

__all__ = [
    "BOARDS",
    "CellPack",
    "CellTestFixture",
    "CellTray",
    "POUCH_CELLS",
    "PouchCell",
    "PrismaticCell",
    "DISPLAYS",
    "DinHousing",
    "DisplayModule",
    "PANEL_PARTS",
    "PanelMountPart",
    "PiHat",
    "PiHatStack",
    "RackShell",
    "SensorBreakout",
    "Stack",
    "WeatherStation",
    "WindowPane",
    "BOARD_MOUNTS",
    "BatteryHolder",
    "BoardEnclosure",
    "ButtonCap",
    "CableGland",
    "DEGASSING_VENTS",
    "GLANDS",
    "MEMBRANE_VENTS",
    "MembraneVent",
    "gland_for",
    "parse_ip",
    "ContentInfo",
    "ContentsError",
    "DinRail",
    "Enclosure",
    "EnclosureError",
    "Fit",
    "FitError",
    "HeatSetInsert",
    "PrintedShell",
    "SheetMetalShell",
    "FlatPackBox",
    "ExtrudedBox",
    "EXTRUDED_SERIES",
    "RackPanel",
    "STYLES",
    "Spacer",
    "Style",
    "compute_fit",
    "ensure_board_interfaces",
    "make_style",
    "read_content",
]


def __getattr__(name: str):
    # FuseRack / SLABatteryBox: still importable here for one release
    if name in ("FuseRack", "SLABatteryBox", "GLAND_THREADS"):
        import warnings

        from . import power_boxes

        warnings.warn(
            f"cadbuildr.electronics.enclosures.{name} is deprecated and leaves the library in 0.8; "
            "build the case from Enclosure (see the sbc-enclosures project for a fuse rack and an SLA box)",
            DeprecationWarning,
            stacklevel=2,
        )
        return getattr(power_boxes, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
