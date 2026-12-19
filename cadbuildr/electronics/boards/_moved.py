"""Where each maker's boards live: one vendor package per maker.

``cadbuildr.electronics.boards.<Name>`` and the old ``boards.<module>``
paths resolve here, so existing imports keep working while the vendor
package is installed (with a ``DeprecationWarning`` naming the new import).
"""

from __future__ import annotations

import importlib
import warnings
from typing import Any, Dict, Tuple

# class name -> (distribution, import module)
MOVED: Dict[str, Tuple[str, str]] = {
    "RaspberryPi": ("cadbuildr-vendor-raspberrypi", "cadbuildr.vendors.raspberrypi"),
    "RaspberryPi5": ("cadbuildr-vendor-raspberrypi", "cadbuildr.vendors.raspberrypi"),
    "RaspberryPiZero": ("cadbuildr-vendor-raspberrypi", "cadbuildr.vendors.raspberrypi"),
    "RaspberryPiZero2W": ("cadbuildr-vendor-raspberrypi", "cadbuildr.vendors.raspberrypi"),
    "RaspberryPiPico": ("cadbuildr-vendor-raspberrypi", "cadbuildr.vendors.raspberrypi"),
    "ComputeModule4": ("cadbuildr-vendor-raspberrypi", "cadbuildr.vendors.raspberrypi"),
    "CM4IOBoard": ("cadbuildr-vendor-raspberrypi", "cadbuildr.vendors.raspberrypi"),
    "OrangePi5Pro": ("cadbuildr-vendor-orangepi", "cadbuildr.vendors.orangepi"),
    "ESP32DevKit": ("cadbuildr-vendor-espressif", "cadbuildr.vendors.espressif"),
    "ESP32S3DevKitC1": ("cadbuildr-vendor-espressif", "cadbuildr.vendors.espressif"),
    "ArduinoUno": ("cadbuildr-vendor-arduino", "cadbuildr.vendors.arduino"),
    "ArduinoNano": ("cadbuildr-vendor-arduino", "cadbuildr.vendors.arduino"),
    "ArduinoMega": ("cadbuildr-vendor-arduino", "cadbuildr.vendors.arduino"),
    "ArduinoNanoESP32": ("cadbuildr-vendor-arduino", "cadbuildr.vendors.arduino"),
    "Teensy41": ("cadbuildr-vendor-pjrc", "cadbuildr.vendors.pjrc"),
    "Nucleo64": ("cadbuildr-vendor-st", "cadbuildr.vendors.st"),
    "Feather": ("cadbuildr-vendor-adafruit", "cadbuildr.vendors.adafruit"),
    "FeatherWing": ("cadbuildr-vendor-adafruit", "cadbuildr.vendors.adafruit"),
    "StemmaQTBreakout": ("cadbuildr-vendor-adafruit", "cadbuildr.vendors.adafruit"),
    "BNO055Breakout": ("cadbuildr-vendor-adafruit", "cadbuildr.vendors.adafruit"),
    "BNO055_BOARDS": ("cadbuildr-vendor-adafruit", "cadbuildr.vendors.adafruit"),
    "QwiicBreakout": ("cadbuildr-vendor-sparkfun", "cadbuildr.vendors.sparkfun"),
    "BusServoAdapter": ("cadbuildr-vendor-waveshare", "cadbuildr.vendors.waveshare"),
    "StepperDriverCarrier": ("cadbuildr-vendor-pololu", "cadbuildr.vendors.pololu.boards"),
    "MotorDriverCarrier": ("cadbuildr-vendor-pololu", "cadbuildr.vendors.pololu.boards"),
    "VoltageRegulator": ("cadbuildr-vendor-pololu", "cadbuildr.vendors.pololu.boards"),
}

# names that now live in core, under another module
IN_CORE: Dict[str, str] = {
    "SensorChip": "cadbuildr.electronics.components.module_parts",
    "SENSORS": "cadbuildr.electronics.components.module_parts",
    "Chip": "cadbuildr.electronics.components.module_parts",
    "FeetechBusSocket": "cadbuildr.electronics.components.module_parts",
}


def resolve(name: str, old: str = "cadbuildr.electronics.boards") -> Any:
    """The object ``name`` from its new home, with a ``DeprecationWarning``.
    ``AttributeError`` for a name that never lived in ``boards``."""
    if name in IN_CORE:
        new = IN_CORE[name]
        warnings.warn(f"{old}.{name} moved: import it from {new}", DeprecationWarning, stacklevel=3)
        return getattr(importlib.import_module(new), name)
    if name not in MOVED:
        raise AttributeError(f"module {old!r} has no attribute {name!r}")
    dist, module = MOVED[name]
    try:
        mod = importlib.import_module(module)
    except ImportError as exc:
        raise ImportError(
            f"{name} lives in {dist}: install it (or cadbuildr-electronics[boards]) "
            f"and import it from {module}"
        ) from exc
    warnings.warn(f"{old}.{name} moved: import it from {module}", DeprecationWarning, stacklevel=3)
    return getattr(mod, name)


def installed(names) -> Dict[str, Any]:
    """``{name: class}`` for the board classes whose vendor package is
    installed, imported from the vendor package (no warning)."""
    out: Dict[str, Any] = {}
    for name in names:
        dist_module = MOVED.get(name)
        if dist_module is None:
            continue
        try:
            out[name] = getattr(importlib.import_module(dist_module[1]), name)
        except (ImportError, AttributeError):
            continue
    return out
