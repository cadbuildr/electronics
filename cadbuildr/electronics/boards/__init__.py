"""Boards and modules.

Generic display modules live here (:mod:`.displays`: I2C OLED, HD44780
character LCD, ILI9341 TFT). Each maker's boards live in that maker's
vendor package, one install per maker:

=============================  ==========================================
``cadbuildr-vendor-raspberrypi``  Raspberry Pi 4 / 5, Zero / Zero 2 W, Pico, CM4 + IO board
``cadbuildr-vendor-orangepi``     Orange Pi 5 Pro
``cadbuildr-vendor-espressif``    ESP32-DevKitC, ESP32-S3-DevKitC-1
``cadbuildr-vendor-arduino``      Uno, Nano, Mega, Nano ESP32
``cadbuildr-vendor-pjrc``         Teensy 4.1
``cadbuildr-vendor-st``           Nucleo-64
``cadbuildr-vendor-adafruit``     Feather, FeatherWing, STEMMA QT and BNO055 breakouts
``cadbuildr-vendor-sparkfun``     Qwiic breakouts
``cadbuildr-vendor-waveshare``    Bus Servo Adapter (A)
``cadbuildr-vendor-pololu``       stepper / motor driver carriers, regulators
=============================  ==========================================

Every board is a :class:`~cadbuildr.electronics.pcb.PCB` subclass exposing
``mount_<n>`` / ``port_<ref>`` interfaces, so an enclosure, a bracket or a
harness takes any of them. ``from cadbuildr.electronics.boards import
RaspberryPi5`` still resolves while the vendor package is installed, with a
``DeprecationWarning`` naming the new import
(``from cadbuildr.vendors.raspberrypi import RaspberryPi5``);
``cadbuildr-electronics[boards]`` installs every maker package.
"""

from ._moved import MOVED, resolve
from .displays import CharacterLCD, OledModule, TFTModule


def __getattr__(name):
    return resolve(name, __name__)


__all__ = ["CharacterLCD", "OledModule", "TFTModule"]
