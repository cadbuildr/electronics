"""CADbuildr electronics — 3D models of common printed-circuit-board components
plus a footprint-driven framework for assembling them into boards.

* **Components** — parametric 3D parts (resistors, capacitors, LEDs, headers,
  USB / Ethernet / JST connectors, ICs, switches, displays...), each of which
  carries its own :class:`~cadbuildr.electronics.footprint.Footprint`, and
  connector ports as interfaces.
* **Assembly** — :class:`~cadbuildr.electronics.pcb.PCB`, a template that owns a
  :class:`~cadbuildr.electronics.board.PCBBoard` and places components with a
  single dual-action call that keeps the board holes and the 3D bodies in sync.
  Mounting holes are ``ScrewHole`` interfaces, so stdlib screws and the
  library's standoffs ``connect`` to them.
* **Catalog** — data-driven package families (``packages.py``: SOIC, QFN, SOT,
  TO-220... as ``OneOf`` tables read from ``data/packages.json``) and parts by MPN.
* **Ready boards, modules, enclosures** — Arduino / Raspberry Pi (5, Zero 2 W,
  Pico, CM4 + IO board) / ESP32 / STM32 Nucleo / Teensy / Feather boards,
  Pololu carriers, STEMMA QT / Qwiic breakouts (BNO055 IMU), OLED / TFT /
  LCD modules, the Waveshare bus-servo adapter, audio amplifier and I2S
  microphone breakouts,
  and an enclosure tray generated from a board's mounting holes and
  connector ports.
* **Bought modules** — switches (Omron SS microswitches, panel slide
  switch), DC barrel plug / socket, USB cable plugs and short cables, a
  microSD card, a 5 V UBEC, a USB-C 2S charger, a speaker, 1 W LEDs,
  diffusers and reflectors. Each carries purchase data (MPN, vendor, link,
  USD price, mass) through ``__bom__`` for ``cadbuildr-bom``.
* **Drive parts** — Pololu micro metal gearmotors, brackets, wheels and
  ball casters, connected through ``Shaft`` / ``Bore`` interfaces.

Every configurable is declared with ``cadbuildr.foundation.library``
(``python -m cadbuildr.foundation.library manifest cadbuildr.electronics``).

Quick start::

    from cadbuildr.foundation import show
    from cadbuildr.electronics import PCB, PinHeader, Resistor, LED

    pcb = PCB(50, 30, color="blue")
    pcb.place(PinHeader(positions=6), ref="J1", x=-18, y=10)
    pcb.place(Resistor("220"), ref="R1", x=0, y=0)
    pcb.place(LED("red"), ref="D1", x=12, y=0)
    show(pcb)
"""

from __future__ import annotations

# Library metadata read by ``python -m cadbuildr.foundation.library manifest``.
LIBRARY_ID = "electronics"
LIBRARY_NAME = "CADbuildr electronics"
LIBRARY_TAB = "Electronics"

from .constants import COLORS, BOARD_COLOR_CHOICES, LED_COLOR_CHOICES  # noqa: E402
from .errors import (  # noqa: E402
    ElectronicsError,
    EnclosureError,
    FootprintError,
    PlacementError,
    UnknownPackage,
    UnknownPart,
)
from . import interfaces  # noqa: E402,F401  (registers the electronics mate rules)
from .interfaces import (
    ConnectorPort,
    HeaderPins,
    HeaderSocket,
    PanelCutout,
)  # noqa: E402
from .footprint import (  # noqa: E402
    ElectronicComponent,
    Footprint,
    Pad,
    footprint,
    grid_pads,
    seat_anchor,
    two_pad,
)
from .board import PCBBoard, RoundedPCBBoard, placement_pose  # noqa: E402
from .pcb import PCB, Components, Placement, BomLine  # noqa: E402
from .components import (  # noqa: E402
    Resistor,
    ResistorSMD,
    CeramicCapacitor,
    ElectrolyticCapacitor,
    LED,
    Diode,
    PinHeader,
    FemaleHeader,
    ScrewTerminal,
    USBTypeA,
    USBMicroB,
    USBTypeC,
    HDMIConnector,
    MicroSDSocket,
    JSTConnector,
    RJ45,
    BarrelJack,
    DIP,
    SOIC,
    QFP,
    Crystal,
    TactileButton,
    RotaryEncoder,
    SlideSwitch,
    Buzzer,
    DisplayPanel,
    RFModule,
    FPCConnector,
    BoardToBoardConnector,
    Trimmer,
)
from .hardware import RoundStandoff, Standoff  # noqa: E402
from .outline import rounded_rect  # noqa: E402
from .drive import (  # noqa: E402
    BallCaster,
    GearmotorBracket,
    GearmotorWheel,
    MicroMetalGearmotor,
    PololuWheel,
)

# Scale layer: data-driven catalog (parts → packages → family generators) and
# the parametric generators behind it. Lets the library grow to catalogue size
# by adding data rows, not classes. See docs/SCALING.md.
from .families import GeneratedComponent, PackageFamily, families  # noqa: E402
from .catalog import (
    Catalog,
    Package,
    Part,
    PackageKey,
    parse_package_case,
)  # noqa: E402
from .packages import (  # noqa: E402
    CatalogPart,
    ChipPackage,
    DualInlinePackage,
    QFNPackage,
    QuadFlatPackage,
    SmallOutlinePackage,
    SOTPackage,
    TOPackage,
)
from .enclosure import BoardInEnclosure, PCBEnclosure  # noqa: E402
from .showcase import MacroKeypad  # noqa: E402
from .power import (  # noqa: E402
    BMS_BOARDS,
    FUSES,
    POWER_CONNECTORS,
    BMSBoard,
    Fuse,
    PowerConnector,
    UnknownDimension,
    balance_header,
    connector_for,
    ring_terminal,
)

from .purchase import Purchase, bom_of  # noqa: E402
from .switches import FrameSlideSwitch, MicroSwitch, PanelSlideSwitch  # noqa: E402
from .accessories import (  # noqa: E402
    DCBarrelPlug,
    DCBarrelSocket,
    MicroSDCard,
    USBCable,
    USBPlug,
)
from .power_modules import UBEC, StepDownModule, USBCCharger  # noqa: E402
from .audio import AudioAmplifier, I2SMicrophone, Speaker  # noqa: E402
from .lighting import AcrylicDisc, LEDReflector, PowerLED  # noqa: E402

# Parametric @cadbuildr_project entry points (best-effort: needs a foundation
# new enough to expose the SDK parameter decorators).
try:
    from .projects import demo_board, header_strip, blinky
except Exception:  # pragma: no cover - older pinned foundations
    demo_board = header_strip = blinky = None  # type: ignore[assignment]

__all__ = [
    "LIBRARY_ID",
    "BMS_BOARDS",
    "BMSBoard",
    "FUSES",
    "Fuse",
    "POWER_CONNECTORS",
    "PowerConnector",
    "UnknownDimension",
    "balance_header",
    "connector_for",
    "ring_terminal",
    "LIBRARY_NAME",
    "LIBRARY_TAB",
    "COLORS",
    "BOARD_COLOR_CHOICES",
    "LED_COLOR_CHOICES",
    # errors
    "ElectronicsError",
    "EnclosureError",
    "FootprintError",
    "PlacementError",
    "UnknownPackage",
    "UnknownPart",
    # interfaces
    "ConnectorPort",
    "PanelCutout",
    "HeaderPins",
    "HeaderSocket",
    # framework
    "ElectronicComponent",
    "Footprint",
    "Pad",
    "footprint",
    "grid_pads",
    "two_pad",
    "seat_anchor",
    "placement_pose",
    "PCBBoard",
    "RoundedPCBBoard",
    "PCB",
    "Components",
    "Placement",
    "BomLine",
    # components
    "Resistor",
    "ResistorSMD",
    "CeramicCapacitor",
    "ElectrolyticCapacitor",
    "LED",
    "Diode",
    "PinHeader",
    "FemaleHeader",
    "ScrewTerminal",
    "USBTypeA",
    "USBMicroB",
    "USBTypeC",
    "HDMIConnector",
    "MicroSDSocket",
    "JSTConnector",
    "RJ45",
    "BarrelJack",
    "DIP",
    "SOIC",
    "QFP",
    "Crystal",
    "TactileButton",
    "RotaryEncoder",
    "SlideSwitch",
    "Buzzer",
    "DisplayPanel",
    "RFModule",
    "FPCConnector",
    "BoardToBoardConnector",
    "Trimmer",
    "RoundStandoff",
    "Standoff",
    "rounded_rect",
    # Pololu drive parts
    "MicroMetalGearmotor",
    "GearmotorBracket",
    "PololuWheel",
    "BallCaster",
    "GearmotorWheel",
    # scale layer
    "GeneratedComponent",
    "PackageFamily",
    "families",
    "Catalog",
    "Package",
    "Part",
    "PackageKey",
    "parse_package_case",
    "CatalogPart",
    "ChipPackage",
    "DualInlinePackage",
    "QFNPackage",
    "QuadFlatPackage",
    "SmallOutlinePackage",
    "SOTPackage",
    "TOPackage",
    # enclosures + showcase
    "PCBEnclosure",
    "BoardInEnclosure",
    "MacroKeypad",
    # bought modules (purchase data for cadbuildr-bom)
    "Purchase",
    "bom_of",
    "MicroSwitch",
    "FrameSlideSwitch",
    "PanelSlideSwitch",
    "DCBarrelPlug",
    "DCBarrelSocket",
    "MicroSDCard",
    "USBCable",
    "USBPlug",
    "UBEC",
    "StepDownModule",
    "USBCCharger",
    "AudioAmplifier",
    "I2SMicrophone",
    "Speaker",
    "AcrylicDisc",
    "LEDReflector",
    "PowerLED",
    # projects
    "demo_board",
    "header_strip",
    "blinky",
]


def __getattr__(name):
    # names that moved to vendor packages (one-release re-export)
    from .boards._moved import resolve

    return resolve(name, __name__)

