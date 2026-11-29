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
from .displays import CharacterLCD, OledModule, TFTModule
from .raspberry_pi5 import RaspberryPi5
from .raspberry_pi_zero import RaspberryPiZero2W
from .compute_module import CM4IOBoard, ComputeModule4
from .esp32_s3 import ESP32S3DevKitC1
from .arduino_nano_esp32 import ArduinoNanoESP32
from .nucleo import Nucleo64
from .teensy import Teensy41
from .pololu import MotorDriverCarrier, StepperDriverCarrier, VoltageRegulator
from .breakouts import FeatherWing, QwiicBreakout, SensorChip, StemmaQTBreakout
from .pololu_drivers import JrkG2, SingleMotorDriver, TB67H420FTGCarrier, TicStepperController
from .pololu_sensors import (
    EncoderMagnetDisc,
    IMUCarrier,
    MicroGearmotorEncoder,
    QTRSensorArray,
    ReflectanceSensor,
    ToFSensorCarrier,
)
from .pololu_power import PowerSwitch, SMDPushbutton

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
    "TFTModule",
    "RaspberryPi5",
    "RaspberryPiZero2W",
    "ComputeModule4",
    "CM4IOBoard",
    "ESP32S3DevKitC1",
    "ArduinoNanoESP32",
    "Nucleo64",
    "Teensy41",
    "StepperDriverCarrier",
    "MotorDriverCarrier",
    "VoltageRegulator",
    "FeatherWing",
    "StemmaQTBreakout",
    "QwiicBreakout",
    "SensorChip",
    "SingleMotorDriver",
    "TB67H420FTGCarrier",
    "TicStepperController",
    "JrkG2",
    "QTRSensorArray",
    "ToFSensorCarrier",
    "IMUCarrier",
    "MicroGearmotorEncoder",
    "EncoderMagnetDisc",
    "ReflectanceSensor",
    "PowerSwitch",
    "SMDPushbutton",
]
