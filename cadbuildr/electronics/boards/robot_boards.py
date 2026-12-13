"""Boards bought for small robots: the Adafruit BNO055 IMU breakouts and
the Waveshare Bus Servo Adapter (A) (USB / UART bridge + power for Feetech
STS / SCS serial-bus servos).

Board frame: ``PCB`` convention (centred, top at ``z = thickness``);
``mount_<n>`` ScrewHoles, ``port_<ref>`` connector mouths.

Sources:
- Adafruit BNO055 2472 (https://www.adafruit.com/product/2472) and 4646
  (https://www.adafruit.com/product/4646); fab prints in
  https://learn.adafruit.com/adafruit-bno055-absolute-orientation-sensor/downloads:
  2472 1.05 x 0.80 in with 4 holes on 0.85 x 0.60 in; 4646 1.00 x 0.80 in
  with holes on 0.80 x 0.60 in, 0.1 in from the edges, a JST SH 4-pin
  STEMMA QT connector on each short edge; 6-pin row (VIN 3V GND SDA SCL
  RST) on the bottom edge, 4-pin row (PS0 PS1 INT ADR) on the top edge.
  Bosch BNO055 LGA-28 5.2 x 3.8 x 1.13 mm (Bosch BST-BNO055-DS000).
- Waveshare Bus Servo Adapter (A) (https://www.waveshare.com/bus-servo-adapter-a.htm,
  https://www.waveshare.com/wiki/Bus_Servo_Adapter_(A)): 42 x 33 mm, 4 x
  2.5 mm holes on 37 x 28, USB-C, DC5521 jack, screw terminal (9-12.6 V
  in), servo bus port, UART header; 16 g, $4.99.

Estimated: BNO055 hole diameter (2.5, Adafruit standard), header X offsets,
chip position; the adapter's connector positions (not dimensioned: USB-C
on the -X edge, DC jack and terminal on the -Y edge, two 3-pin servo ports
on the +Y edge, 4-pin UART header at +X).
"""

from __future__ import annotations

from typing import ClassVar, Dict

from cadbuildr.foundation import make_anchor
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import OneOf, assembly

from ..components import BarrelJack, PinHeader, ScrewTerminal, SOIC, USBTypeC
from ..components.jst import JSTConnector
from ..constants import INCH
from ..errors import ElectronicsError
from ..pcb import PCB


class FeetechBusSocket(JSTConnector):
    """3-pin Feetech servo-bus socket (Molex 5264-style, 2.5 mm pitch, side
    entry). Drawn as the JST XH 3-pin side-entry housing (same 2.5 mm pitch
    and outline class); the port kind is ``feetech-3p``, which the Feetech
    bus cables plug into."""

    def __init__(self):
        super().__init__("XH", 3, entry="side")

    def add_port(self, kind, *args, **kwargs):
        return super().add_port("feetech-3p", *args, **kwargs)
from ..purchase import Purchase, bom_of
from .._solids import add_box
from ..footprint import ElectronicComponent, Footprint
from .breakouts import _qwiic_pair

__all__ = ["BNO055Breakout", "BNO055_BOARDS", "BusServoAdapter", "Chip"]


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


ADAFRUIT_BLUE = "#1d4f91"

BNO055_BOARDS: Dict[str, Dict] = {
    "Adafruit 2472": dict(
        board=(1.05, 0.80),
        holes=(0.85, 0.60),
        stemma=False,
        purchase=Purchase(
            part_number="2472",
            designation="Adafruit BNO055 absolute orientation sensor breakout (9-DOF)",
            manufacturer="Adafruit",
            vendor="Adafruit",
            url="https://www.adafruit.com/product/2472",
            unit_cost=34.95,
            mass_g=3.0,
            sources=(
                "https://learn.adafruit.com/adafruit-bno055-absolute-orientation-sensor/downloads",
            ),
            category="Sensors/IMU",
        ),
    ),
    "Adafruit 4646": dict(
        board=(1.00, 0.80),
        holes=(0.80, 0.60),
        stemma=True,
        purchase=Purchase(
            part_number="4646",
            designation="Adafruit BNO055 9-DOF absolute orientation IMU, STEMMA QT",
            manufacturer="Adafruit",
            vendor="Adafruit",
            url="https://www.adafruit.com/product/4646",
            unit_cost=29.95,
            mass_g=3.0,
            sources=(
                "https://learn.adafruit.com/adafruit-bno055-absolute-orientation-sensor/downloads",
            ),
            category="Sensors/IMU",
            extra={"mass_note": "estimate (2472 is 3 g)"},
        ),
    ),
}


@assembly(
    category="Modules/Adafruit",
    name="BNO055 IMU breakout",
    standard="Adafruit BNO055 9-DOF breakout (2472 / 4646 STEMMA QT)",
    configurations={k: dict(model=k) for k in BNO055_BOARDS},
)
class BNO055Breakout(PCB):
    """Adafruit BNO055 IMU breakout: four ``mount_<n>`` holes, the two
    header rows (pins down, ``port_J1`` / ``port_J2``), STEMMA QT
    connectors on 4646 (``port_J-QT1`` / ``port_J-QT2``) and ``imu``: a
    ``PlaneFace`` on the chip top whose X / Y axes are the board X / Y (the
    BNO055 axis remap, AXIS_MAP_CONFIG, maps them to the sensor frame).

    Args:
        model: ``Adafruit 2472`` (original) or ``Adafruit 4646`` (STEMMA QT).
        headers: solder the two pin headers (pins down).
    """

    TABLE: ClassVar[Dict] = BNO055_BOARDS

    def __init__(
        self, model: OneOf[BNO055_BOARDS] = "Adafruit 4646", headers: bool = True
    ):
        if model not in self.TABLE:
            raise ElectronicsError(
                f"Unknown BNO055 board {model!r}; pick {list(self.TABLE)}"
            )
        b = self.TABLE[model]
        w, h = (v * INCH for v in b["board"])
        super().__init__(
            w,
            h,
            color="black" if b["stemma"] else ADAFRUIT_BLUE,
            name=f"BNO055 {model}",
            corner_radius=1.5,
        )
        self.model = model
        if b["stemma"]:
            _qwiic_pair(self, w / 2.0)
        self.place(Chip(5.2, 3.8, 1.13), ref="U1", x=0.0, y=0.0)  # BNO055 LGA-28
        if headers:
            self.place(
                PinHeader(positions=6),
                ref="J1",
                x=0.0,
                y=-h / 2.0 + 0.1 * INCH,
                side="bottom",
            )
            self.place(
                PinHeader(positions=4),
                ref="J2",
                x=0.0,
                y=h / 2.0 - 0.1 * INCH,
                side="bottom",
            )
        hx, hy = (v * INCH / 2.0 for v in b["holes"])
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * hx, sy * hy, diameter=2.5)
        node = self.board.add_interface(
            PlaneFace(name="imu"),
            self.board.add_anchor(
                make_anchor("imu", (0.0, 0.0, self.thickness + 1.13))
            ),
        )
        self.expose(node, "imu")

    def __bom__(self):
        return bom_of(self.TABLE[self.model]["purchase"], explode=False)


@assembly(
    category="Modules/Robotics",
    name="Bus servo adapter",
    standard="Waveshare Bus Servo Adapter (A), 42 x 33 mm",
)
class BusServoAdapter(PCB):
    """Waveshare Bus Servo Adapter (A): drives a chain of Feetech STS / SCS
    serial-bus servos from USB-C or a UART, and feeds them from a DC jack or
    a screw terminal.

    Interfaces: ``mount_1..4`` (M2, 37 x 28 pattern); ``port_J-USB``
    (usb-c, -X edge); ``port_J-DC`` (barrel-5.5x2.1, -Y edge);
    ``port_J-PWR`` (screw terminal, -Y edge); ``port_J-SERVO1`` /
    ``port_J-SERVO2`` (3-pin servo bus, +Y edge, mouths outward);
    ``port_J-UART`` (4-pin header, up).
    """

    PURCHASE: ClassVar[Purchase] = Purchase(
        part_number="Bus Servo Adapter (A)",
        designation="Waveshare Bus Servo Adapter (A), USB-C / UART to STS/SCS bus",
        manufacturer="Waveshare",
        vendor="Waveshare",
        url="https://www.waveshare.com/bus-servo-adapter-a.htm",
        unit_cost=4.99,
        mass_g=16.0,
        sources=("https://www.waveshare.com/wiki/Bus_Servo_Adapter_(A)",),
        category="Modules/Robotics",
    )

    def __init__(self):
        w, h = 42.0, 33.0
        super().__init__(w, h, color="#1f4fa0", name="Waveshare Bus Servo Adapter (A)")
        self.place(USBTypeC(), ref="J-USB", x=-w / 2.0 + 3.65, y=0.0, rotation=90)
        self.place(BarrelJack(), ref="J-DC", x=-8.0, y=-h / 2.0 + 7.0)
        self.place(ScrewTerminal(2, pitch=5.08), ref="J-PWR", x=8.0, y=-h / 2.0 + 4.0)
        for i, x in enumerate((-6.0, 6.0), start=1):
            self.place(
                FeetechBusSocket(),
                ref=f"J-SERVO{i}",
                x=x,
                y=h / 2.0 - 3.5,
                rotation=180,
            )
        self.place(
            PinHeader(positions=4), ref="J-UART", x=w / 2.0 - 4.0, y=0.0, rotation=90
        )
        self.place(SOIC(16), ref="U1", x=2.0, y=2.0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(sx * 18.5, sy * 14.0, diameter=2.5)

    def __bom__(self):
        return bom_of(self.PURCHASE, explode=False)
