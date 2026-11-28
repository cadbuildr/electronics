"""Ready boards and modules: recognisable approximations of well-known
open-hardware boards (outline, mounting holes and connector positions are
real; the population is stylised), each a ``PCB`` subclass that exposes
``mount_<n>`` / ``port_<ref>`` interfaces."""

from .arduino_uno import ArduinoUno
from .arduino_nano import ArduinoNano
from .arduino_mega import ArduinoMega
from .raspberry_pi import RaspberryPi
from .raspberry_pi_pico import RaspberryPiPico
from .raspberry_pi_zero import RaspberryPiZero
from .esp32_devkit import ESP32DevKit
from .feather import Feather
from .displays import CharacterLCD, OledModule

__all__ = [
    "ArduinoUno",
    "ArduinoNano",
    "ArduinoMega",
    "RaspberryPi",
    "RaspberryPiPico",
    "RaspberryPiZero",
    "ESP32DevKit",
    "Feather",
    "OledModule",
    "CharacterLCD",
]
