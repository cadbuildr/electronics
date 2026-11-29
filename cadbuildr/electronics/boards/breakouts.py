"""Adafruit / SparkFun format boards: FeatherWings, STEMMA QT and Qwiic
sensor breakouts.

* FeatherWings use the Feather standard (Adafruit "Feather Specification",
  https://learn.adafruit.com/adafruit-feather/feather-specification):
  2.0" x 0.9" (50.8 x 22.86 mm), a 16-pin and a 12-pin 0.1" row 0.8"
  apart (the 12-pin row starting 0.2" further right), 0.1" corner holes.
  Bigger wings (TFT 2.4": 65.0 x 53.0 x 9.5 mm, https://www.adafruit.com/product/3315)
  carry the same rows as sockets.
* STEMMA QT breakouts: Adafruit's 1.0" x 0.7" (25.4 x 17.8 mm) format with
  a JST SH 4-pin side-entry connector (SM04B-SRSS-TB) on each short edge
  (https://learn.adafruit.com/introducing-adafruit-stemma-qt).
* Qwiic breakouts: SparkFun's inch-grid boards with a Qwiic (JST SH 4-pin,
  SM04B-SRSS-TB) connector on each side (https://www.sparkfun.com/qwiic).

Sensor packages: Bosch BME280 LGA 2.5 x 2.5 x 0.93 mm, ST LSM6DSOX LGA-14
2.5 x 3.0 x 0.83 mm, ST VL53L1X 4.9 x 2.5 x 1.56 mm (with its optical
window as an up-facing ``ConnectorPort``), Sensirion SHT40 DFN 1.5 x 1.5 x
0.5 mm (manufacturer datasheets).

Estimated: mounting-hole sizes and positions of the STEMMA QT (2.5 mm,
0.1" in) and Qwiic (3.3 mm, 0.15" in) boards, header rows, button and
sensor positions, the 128x32 OLED wing's buttons.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import OneOf, assembly

from .._solids import add_box
from ..components import DisplayPanel, FemaleHeader, PinHeader, TactileButton
from ..components.jst import JSTConnector
from ..constants import INCH
from ..errors import ElectronicsError
from ..footprint import ElectronicComponent, Footprint, Pad
from ..pcb import PCB

FEATHER_W = 2.0 * INCH
FEATHER_H = 0.9 * INCH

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


# Chips that only appear on other vendors' carriers (Pololu), kept out of
# ``SENSORS`` so the breakout configurations above stay the real products.
# ST datasheets: VL53L0X optical LGA12 4.4 x 2.4 x 1.0 mm
# (https://www.st.com/resource/en/datasheet/vl53l0x.pdf), LSM6DS33 LGA-16
# 3 x 3 x 0.86 mm (https://www.pololu.com/file/0J1087/LSM6DS33.pdf),
# LIS3MDL LGA-12 2 x 2 x 1 mm (https://www.pololu.com/file/0J1089/LIS3MDL.pdf),
# LPS25H HCLGA-10 2.5 x 2.5 x 1 mm (https://www.pololu.com/file/0J761/LPS25H.pdf).
EXTRA_CHIPS: dict[str, dict] = {
    "VL53L0X": dict(body=(4.4, 2.4, 1.0), window=(3.6, 1.6),
                    url="https://www.st.com/resource/en/datasheet/vl53l0x.pdf"),
    "LSM6DS33": dict(body=(3.0, 3.0, 0.86), window=None,
                     url="https://www.pololu.com/file/0J1087/LSM6DS33.pdf"),
    "LIS3MDL": dict(body=(2.0, 2.0, 1.0), window=None,
                    url="https://www.pololu.com/file/0J1089/LIS3MDL.pdf"),
    "LPS25H": dict(body=(2.5, 2.5, 1.0), window=None,
                   url="https://www.pololu.com/file/0J761/LPS25H.pdf"),
}


class SensorChip(ElectronicComponent):
    """A sensor package body (LGA / DFN) from :data:`SENSORS` (or
    :data:`EXTRA_CHIPS`); optical sensors export their window as ``port``
    (kind ``optical``, +Z).

    Estimated: the VL53L0X window size (the two apertures' envelope)."""

    def __init__(self, sensor: str = "BME280"):
        super().__init__()
        table = {**SENSORS, **EXTRA_CHIPS}
        if sensor not in table:
            raise ElectronicsError(f"Unknown sensor {sensor!r}; pick {list(table)}")
        s = table[sensor]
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


def _qwiic_pair(pcb: PCB, half_width: float) -> None:
    """A JST SH 4-pin side-entry connector on each X edge, mouths outward."""
    sh = JSTConnector("SH", 4, entry="side")
    depth = sh.size[1]
    for ref, sx, rot in (("J-QT1", -1, -90), ("J-QT2", 1, 90)):
        pcb.place(JSTConnector("SH", 4, entry="side"), ref=ref,
                  x=sx * (half_width - depth / 2.0), y=0.0, rotation=rot)


@assembly(
    category="Modules/Adafruit",
    name="STEMMA QT sensor breakout",
    standard='Adafruit STEMMA QT 1.0" x 0.7" breakout, 2 x JST SH 4-pin',
    configurations={k: dict(sensor=k) for k in SENSORS},
)
class StemmaQTBreakout(PCB):
    """Adafruit STEMMA QT sensor breakout: ports ``port_J-QT1`` /
    ``port_J-QT2`` (the two SH connectors) and, for an optical sensor,
    ``port_U1`` (its window).

    Args:
        sensor: the sensor on board.
    """

    SENSORS: ClassVar[dict] = SENSORS

    def __init__(self, sensor: OneOf[SENSORS] = "BME280"):
        if sensor not in self.SENSORS:
            raise ElectronicsError(f"Unknown sensor {sensor!r}; pick {list(self.SENSORS)}")
        w, h = 1.0 * INCH, 0.7 * INCH
        super().__init__(w, h, color="black", name=f"STEMMA QT {sensor}",
                         corner_radius=1.5)
        self.sensor = sensor
        _qwiic_pair(self, w / 2.0)
        self.place(SensorChip(sensor), ref="U1", x=0.0, y=1.5)
        self.place(PinHeader(positions=7), ref="J1", x=0.0, y=-h / 2.0 + 1.27,
                   side="bottom")
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * (w / 2.0 - 0.1 * INCH), sy * (h / 2.0 - 0.1 * INCH),
                                   diameter=2.5)


QWIIC_SIZES: dict[str, tuple[float, float]] = {
    "1x1": (1.0, 1.0),
    "1.5x1": (1.5, 1.0),
    "2x1": (2.0, 1.0),
}


@assembly(
    category="Modules/SparkFun",
    name="Qwiic sensor breakout",
    standard='SparkFun Qwiic inch-grid breakout (1" x 1" ...), 2 x Qwiic',
    configurations={
        "1x1 BME280": dict(sensor="BME280", size="1x1"),
        "1x1 VL53L1X": dict(sensor="VL53L1X", size="1x1"),
    },
)
class QwiicBreakout(PCB):
    """SparkFun Qwiic sensor breakout on the inch grid: Qwiic connectors on
    the left and right edges, a 1x5 0.1" row on the bottom edge, a 4-40 /
    M3 hole in each corner.

    Args:
        sensor: the sensor on board.
        size: board size in inches (X x Y).
    """

    SENSORS: ClassVar[dict] = SENSORS
    SIZES: ClassVar[dict] = QWIIC_SIZES

    def __init__(self, sensor: OneOf[SENSORS] = "BME280", size: OneOf[QWIIC_SIZES] = "1x1"):
        if sensor not in self.SENSORS:
            raise ElectronicsError(f"Unknown sensor {sensor!r}; pick {list(self.SENSORS)}")
        if size not in self.SIZES:
            raise ElectronicsError(f"Unknown Qwiic size {size!r}; pick {list(self.SIZES)}")
        w, h = (v * INCH for v in self.SIZES[size])
        super().__init__(w, h, color="red", name=f"Qwiic {sensor}")
        self.sensor, self.size = sensor, size
        _qwiic_pair(self, w / 2.0)
        self.place(SensorChip(sensor), ref="U1", x=0.0, y=2.0)
        self.place(PinHeader(positions=5), ref="J1", x=0.0, y=-h / 2.0 + 1.27,
                   side="bottom")
        inset = 0.15 * INCH
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * (w / 2.0 - inset), sy * (h / 2.0 - inset),
                                   diameter=3.3)


WINGS: dict[str, dict] = {
    # Adafruit #2900 FeatherWing OLED 128x32: 22.9 x 50.9 mm
    "OLED 128x32": dict(w=FEATHER_W, h=FEATHER_H, panel="oled_0.91", sockets=False),
    # Adafruit #3315 TFT FeatherWing 2.4": 65.0 x 53.0 mm
    "TFT 2.4": dict(w=65.0, h=53.0, panel="tft_2.4", sockets=True),
}


@assembly(
    category="Boards/Feather",
    name="FeatherWing",
    standard='Feather standard 2.0" x 0.9" rows; OLED 128x32 / TFT 2.4" wings',
    configurations={k: dict(kind=k) for k in WINGS},
)
class FeatherWing(PCB):
    """A FeatherWing add-on: the Feather 16 + 12 pin rows on the underside
    (male pins for a stacking wing, sockets for a wing a Feather plugs
    into), and a display whose active area is ``port_DS1``.

    Args:
        kind: ``OLED 128x32`` (Feather-sized) or ``TFT 2.4`` (65 x 53 mm,
            the Feather plugs into its sockets).
    """

    KINDS: ClassVar[dict] = WINGS

    def __init__(self, kind: OneOf[WINGS] = "OLED 128x32"):
        if kind not in self.KINDS:
            raise ElectronicsError(f"Unknown FeatherWing {kind!r}; pick {list(self.KINDS)}")
        k = self.KINDS[kind]
        super().__init__(k["w"], k["h"], color="black", name=f"FeatherWing {kind}")
        self.kind = kind
        row = 0.4 * INCH  # the rows are 0.8" apart
        hdr = FemaleHeader if k["sockets"] else PinHeader
        self.place(hdr(positions=16), ref="J1", x=0.0, y=-row, side="bottom")
        self.place(hdr(positions=12), ref="J2", x=0.2 * INCH, y=row, side="bottom")
        if kind == "OLED 128x32":
            self.place(DisplayPanel(k["panel"]), ref="DS1", x=-3.0, y=0.0)
            for i, x in enumerate((15.5, 21.0), start=1):
                self.place(TactileButton(), ref=f"SW{i}", x=x, y=0.0)
            hole = (FEATHER_W / 2.0 - 0.1 * INCH, FEATHER_H / 2.0 - 0.1 * INCH)
        else:
            self.place(DisplayPanel(k["panel"]), ref="DS1", x=0.0, y=0.0, rotation=90)
            hole = (k["w"] / 2.0 - 2.5, k["h"] / 2.0 - 2.5)
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * hole[0], sy * hole[1], diameter=2.5)


__all__ = ["StemmaQTBreakout", "QwiicBreakout", "FeatherWing", "SensorChip", "SENSORS",
           "EXTRA_CHIPS"]
