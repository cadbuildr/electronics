"""Parts that module and breakout boards are built from: sensor packages,
plain chip bodies, power inductor blocks, the Qwiic / STEMMA QT connector
pair and the Feetech servo-bus socket.

Sensor packages: Bosch BME280 LGA 2.5 x 2.5 x 0.93 mm, ST LSM6DSOX LGA-14
2.5 x 3.0 x 0.83 mm, ST VL53L1X 4.9 x 2.5 x 1.56 mm (with its optical
window as an up-facing ``ConnectorPort``), Sensirion SHT40 DFN 1.5 x 1.5 x
0.5 mm (manufacturer datasheets).

Qwiic (SparkFun) and STEMMA QT (Adafruit) use the same JST SH 4-pin
side-entry connector (SM04B-SRSS-TB), one on each short edge.
"""

from __future__ import annotations

from typing import Any

from .._solids import add_box
from ..errors import ElectronicsError
from ..footprint import ElectronicComponent, Footprint, Pad
from .jst import JSTConnector

# sensor -> body (l, w, h), optical window (w, h) or None, vendor URL
SENSORS: dict[str, dict] = {
    "BME280": dict(body=(2.5, 2.5, 0.93), window=None,
                   url="https://www.bosch-sensortec.com/products/environmental-sensors/humidity-sensors-bme280/"),
    "LSM6DSOX": dict(body=(3.0, 2.5, 0.83), window=None,
                     url="https://www.st.com/resource/en/datasheet/lsm6dsox.pdf"),
    "VL53L1X": dict(body=(4.9, 2.5, 1.56), window=(4.0, 1.8),
                    url="https://www.st.com/resource/en/datasheet/vl53l1x.pdf"),
    "SHT40": dict(body=(1.5, 1.5, 0.5), window=None,
                  url="https://sensirion.com/products/catalog/SHT40"),
}


class SensorChip(ElectronicComponent):
    """A sensor package body (LGA / DFN) from :data:`SENSORS`; optical
    sensors export their window as ``port`` (kind ``optical``, +Z)."""

    def __init__(self, sensor: str = "BME280"):
        super().__init__()
        if sensor not in SENSORS:
            raise ElectronicsError(f"Unknown sensor {sensor!r}; pick {list(SENSORS)}")
        s = SENSORS[sensor]
        l, w, h = s["body"]
        self.sensor, self._l, self._w = sensor, l, w
        add_box(self, l, w, h, z0=0.0)
        self.paint("#8a8f96" if sensor == "BME280" else "#202020")
        self._pads = [Pad(sx * (l / 2.0 - 0.25), sy * (w / 2.0 - 0.25), pad_diameter=0.35,
                          name=str(i)) for i, (sx, sy) in enumerate(
                              ((-1, -1), (1, -1), (1, 1), (-1, 1)), 1)]
        if s["window"]:
            ww, wh = s["window"]
            self.add_port("optical", ww, wh, (0.0, 0.0, h), (0.0, 0.0, 1.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name=f"SENSOR_{self.sensor}", pads=self._pads,
                         courtyard=(self._l + 0.5, self._w + 0.5))


class Chip(ElectronicComponent):
    """A plain package body ``l`` x ``w`` x ``h`` (LGA / QFN / MEMS mic) for
    module boards whose exact land pattern does not matter."""

    def __init__(
        self, l: float = 3.0, w: float = 3.0, h: float = 1.0, color: str = "#202020"
    ):
        super().__init__()
        self._l, self._w = float(l), float(w)
        add_box(self, self._l, self._w, float(h), z0=0.0)
        self.paint(color)
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"CHIP_{self._l:g}x{self._w:g}",
            pads=[],
            courtyard=(self._l + 0.5, self._w + 0.5),
        )


class PowerInductor(ElectronicComponent):
    """Shielded SMD power inductor block, ``size`` square by ``height``."""

    def __init__(self, size: float = 7.3, height: float = 7.2):
        super().__init__()
        self._size = size
        add_box(self, size, size, height, z0=0.0)
        self.paint("#2a2a2a")
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="L_SMD_POWER", pads=[], courtyard=(self._size, self._size))


class FeetechBusSocket(JSTConnector):
    """3-pin Feetech servo-bus socket (Molex 5264-style, 2.5 mm pitch, side
    entry). Drawn as the JST XH 3-pin side-entry housing (same 2.5 mm pitch
    and outline class); the port kind is ``feetech-3p``, which the Feetech
    bus cables plug into."""

    def __init__(self):
        super().__init__("XH", 3, entry="side")

    def add_port(self, kind, *args, **kwargs):
        return super().add_port("feetech-3p", *args, **kwargs)


def qwiic_pair(pcb: Any, half_width: float) -> None:
    """A Qwiic / STEMMA QT JST SH 4-pin side-entry connector on each X edge
    of ``pcb`` (refs ``J-QT1`` / ``J-QT2``), mouths outward."""
    sh = JSTConnector("SH", 4, entry="side")
    depth = sh.size[1]
    for ref, sx, rot in (("J-QT1", -1, -90), ("J-QT2", 1, 90)):
        pcb.place(JSTConnector("SH", 4, entry="side"), ref=ref,
                  x=sx * (half_width - depth / 2.0), y=0.0, rotation=rot)


__all__ = ["Chip", "FeetechBusSocket", "PowerInductor", "SENSORS", "SensorChip", "qwiic_pair"]
