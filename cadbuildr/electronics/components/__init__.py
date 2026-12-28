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
    AudioJack,
)
from .ics import DIP, SOIC, QFP
from .misc import Crystal, RotaryEncoder, TactileButton, SlideSwitch, Buzzer
from .displays import DisplayPanel
from .modules import BoardToBoardConnector, FPCConnector, RFModule, Trimmer
from .module_parts import SENSORS, Chip, FeetechBusSocket, PowerInductor, SensorChip, qwiic_pair

__all__ = [
    # module / breakout parts
    "SENSORS",
    "Chip",
    "FeetechBusSocket",
    "PowerInductor",
    "SensorChip",
    "qwiic_pair",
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
    "AudioJack",
    # ICs
    "DIP",
    "SOIC",
    "QFP",
    # electromechanical
    "Crystal",
    "TactileButton",
    "RotaryEncoder",
    "SlideSwitch",
    "Buzzer",
    # displays
    "DisplayPanel",
    # on-board modules / fine-pitch connectors
    "RFModule",
    "FPCConnector",
    "BoardToBoardConnector",
    "Trimmer",
]
