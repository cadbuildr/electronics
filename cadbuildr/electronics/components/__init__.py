"""The component catalogue: individual PCB parts, each carrying its footprint."""

from .passives import (
    Resistor,
    ResistorSMD,
    CeramicCapacitor,
    ElectrolyticCapacitor,
)
from .diodes import LED, Diode
from .connectors import (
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
)
from .ics import DIP, SOIC, QFP
from .misc import Crystal, TactileButton, SlideSwitch, Buzzer
from .displays import DisplayPanel

__all__ = [
    # passives
    "Resistor",
    "ResistorSMD",
    "CeramicCapacitor",
    "ElectrolyticCapacitor",
    # diodes
    "LED",
    "Diode",
    # connectors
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
    # ICs
    "DIP",
    "SOIC",
    "QFP",
    # electromechanical
    "Crystal",
    "TactileButton",
    "SlideSwitch",
    "Buzzer",
    # displays
    "DisplayPanel",
]
