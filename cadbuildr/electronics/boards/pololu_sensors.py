"""Pololu sensor carriers (wave 2): QTR reflectance arrays, VL53L0X /
VL53L1X time-of-flight carriers, LSM6DS33 / MinIMU-9 v5 / AltIMU-10 v5 IMU
carriers and the magnetic encoder kit for micro metal gearmotors.

Outlines, header rows and #2 / M2 holes from the Pololu drawings and drill
files (inches, origin lower-left):

* QTR-8A / QTR-8RC, https://www.pololu.com/product/960 and /961 --
  /file/0J1288/qtr-8x-reflectance-sensor-array-dimensions.pdf, drill
  /file/0J925/irs02a02-drill.dxf: 2.95" x 0.5" (74.9 x 12.7 mm), 1.57 mm
  board, eight QRE1113GR on 9.5 mm (0.375"), four 2.18 mm holes 0.1" from
  the header edge at x = 0.1 / 2.1 / 2.3 / 2.85", 27 header holes (1 x 11,
  1 x 8, 1 x 2, 1 x 4 rows);
* QTR-MD-08A / -08RC, https://www.pololu.com/product/4248 and /4148 --
  /file/0J1552/qtr-qtrx-dimensions.pdf (sheet "QTR Reflectance Sensor
  Array", W = 61.0 mm, P = 8.00 mm, N = 8, B = 17.80 mm, C = 19):
  61.0 x 20.0 mm, 1.02 mm board, two 2.18 mm holes 2.5 mm from the top
  corners, sensor row 12.15 mm up, header 1.27 mm up from B to B;
* VL53L0X / VL53L1X carriers, https://www.pololu.com/product/2490 and
  /3415 -- /file/0J1194/vl53l0x-vl53l1x-vl53l3cx-vl53l4cd-carrier-dimension-diagram.pdf,
  drill /file/0J1193/irs11a-drill.dxf: 0.5" x 0.7", 1 x 7 row, two holes;
* LSM6DS33 carrier, https://www.pololu.com/product/2736 (/file/0J1093/,
  drill imu03a): 0.4" x 0.9", 1 x 9 row, one hole; MinIMU-9 v5
  (/product/2738, /file/0J1107/, drill imu04a): 0.8" x 0.5", one hole;
  AltIMU-10 v5 (/product/2739, /file/0J1105/, drill imu05a): 1.0" x 0.5",
  two holes;
* magnetic encoder kit, https://www.pololu.com/product/3081 (/file/0J1252/,
  drill /file/0J1256/enc03b-drill.dxf): 11.6 x 10.6 mm, 0.79 mm board,
  arc top, 1.63 mm shaft hole 5.9 mm up, six 0.89 mm holes on 2 mm, 4.8 mm
  below the shaft, motor terminal slots 3.4 mm either side; its magnetic
  disc 7.7 mm x 2.0 mm on a 1.0 mm bore; the top-entry version
  (/product/4760, /file/0J1721/pololu-4760-4761-dimensions.pdf): 11.6 x
  12.8 mm, semicircular top on the shaft, JST SH 6-pin top-entry header.

Each reflectance sensor and ToF window is a ``ConnectorPort`` (``port_U<n>``,
kinds ``reflectance`` / ``optical``) facing out of the component side; the
top-entry encoder's JST SH exports ``port_J1``.

Estimated: chip positions on the ToF / IMU boards, the QTR-MD sensor body
(2.5 x 2.0 x 1.5 mm, height from the drawing's profile), the second QTR-MD
header row alignment (from B on the left), the encoder's motor-terminal
slots drilled as 1.02 mm round holes, the 4760's 0.4 mm corner notches and
its connector position.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.interfaces import Bore
from cadbuildr.foundation.library import OneOf, assembly, part

from .._solids import add_box, add_cylinder_z
from ..components.jst import JSTConnector
from ..constants import INCH
from ..footprint import ElectronicComponent, Footprint, Pad
from ..packages import SOTPackage
from ..pcb import PCB
from ._pololu import (
    POLOLU_GREEN,
    board_xy,
    build_carrier,
    check_model,
    column,
    drill_pad,
    row,
)
from .breakouts import SensorChip

QTR_RED = "#8b1a1a"

# Fairchild QRE1113GR (https://www.pololu.com/file/0J117/QRE1113GR.pdf):
# 2.9 x 3.6 x 1.7 mm SMT reflective sensor.
REFLECTANCE_SENSORS: dict[str, tuple[float, float, float]] = {
    "QRE1113": (2.9, 3.6, 1.7),
    "QTR": (2.5, 2.0, 1.5),
}


class ReflectanceSensor(ElectronicComponent):
    """An IR emitter / phototransistor pair (QRE1113GR or Pololu's QTR
    sensor); ``port`` (kind ``reflectance``) is its face, +Z out."""

    def __init__(self, kind: str = "QRE1113"):
        super().__init__()
        l, w, h = REFLECTANCE_SENSORS[kind]
        self.kind, self._l, self._w = kind, l, w
        add_box(self, l, w, h, z0=0.0)
        self.paint("#151515")
        self._pads = [Pad(sx * (l / 2.0 - 0.3), sy * (w / 2.0 - 0.4), pad_diameter=0.6,
                          name=str(i)) for i, (sx, sy) in enumerate(
                              ((-1, -1), (1, -1), (1, 1), (-1, 1)), 1)]
        self.add_port("reflectance", l, w, (0.0, 0.0, h), (0.0, 0.0, 1.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name=f"REFL_{self.kind}", pads=self._pads,
                         courtyard=(self._l + 0.4, self._w + 0.4))


def _qtr8_spec() -> dict:
    return dict(
        size=(2.95, 0.5),
        headers=[
            ("J1", *row(0.15, 0.825, 11)),
            ("J2", *row(0.05, 1.125, 8)),
            ("J3", *row(0.05, 0.275, 2)),
            ("J4", *row(0.05, 2.425, 4)),
        ],
        holes=[(0.1, 0.1), (2.1, 0.1), (2.3, 0.1), (2.85, 0.1)],
        sensors=dict(kind="QRE1113", n=8, pitch=0.375 * INCH, y=0.5 - 2.8 / INCH),
        thickness=1.6,
    )


def _qtr_md_spec() -> dict:
    w, h = 61.0 / INCH, 20.0 / INCH
    b = 17.80 / INCH
    return dict(
        size=(w, h),
        headers=[("J1", *row(1.27 / INCH, b, 11)), ("J2", *row(3.81 / INCH, b, 8))],
        holes=[(2.5 / INCH, h - 2.5 / INCH), (w - 2.5 / INCH, h - 2.5 / INCH)],
        sensors=dict(kind="QTR", n=8, pitch=8.0, y=12.15 / INCH),
        thickness=1.0,
    )


QTR_MODELS: dict[str, dict] = {
    "QTR-8A": _qtr8_spec(),
    "QTR-8RC": _qtr8_spec(),
    "QTR-MD-08A": _qtr_md_spec(),
    "QTR-MD-08RC": _qtr_md_spec(),
}


@assembly(
    category="Sensors/Pololu",
    name="QTR reflectance sensor array",
    standard='Pololu QTR-8A / QTR-8RC (2.95" x 0.5") and QTR-MD-08A / -08RC (61 x 20 mm)',
    configurations={k: dict(model=k) for k in ("QTR-8A", "QTR-MD-08RC")},
)
class QTRSensorArray(PCB):
    """Pololu 8-channel QTR reflectance array: sensors ``port_U1`` ..
    ``port_U8`` on the component side (mount that side towards the floor),
    headers pins-down, ``mount_<n>`` #2 / M2 holes.

    Args:
        model: ``QTR-8A``, ``QTR-8RC``, ``QTR-MD-08A`` or ``QTR-MD-08RC``.
    """

    MODELS: ClassVar[dict] = QTR_MODELS

    def __init__(self, model: OneOf[QTR_MODELS] = "QTR-8A"):
        spec = check_model("QTR array", model, self.MODELS)
        w, h = spec["size"]
        super().__init__(w * INCH, h * INCH, thickness=spec["thickness"], color=QTR_RED,
                         name=f"Pololu {model}")
        self.model, self.spec = model, spec
        build_carrier(self, spec)
        s = spec["sensors"]
        _, y = board_xy(spec, 0.0, s["y"])
        for i in range(s["n"]):
            x = (i - (s["n"] - 1) / 2.0) * s["pitch"]
            self.place(ReflectanceSensor(s["kind"]), ref=f"U{i + 1}", x=x, y=y)

    @property
    def sensor_pitch(self) -> float:
        return float(self.spec["sensors"]["pitch"])


TOF_MODELS: dict[str, str] = {"VL53L0X": "VL53L0X", "VL53L1X": "VL53L1X"}


@assembly(
    category="Sensors/Pololu",
    name="VL53L0X / VL53L1X time-of-flight carrier",
    standard='Pololu #2490 / #3415, 0.5" x 0.7", #2 / M2 holes',
    configurations={k: dict(sensor=k) for k in TOF_MODELS},
)
class ToFSensorCarrier(PCB):
    """Pololu time-of-flight distance sensor carrier: ``port_U1`` is the
    sensor's optical window (kind ``optical``, +Z), a 1 x 7 row pins-down,
    two #2 / M2 ``mount_<n>`` holes on the right edge.

    Args:
        sensor: ``VL53L0X`` (200 cm) or ``VL53L1X`` (400 cm).
    """

    MODELS: ClassVar[dict] = TOF_MODELS
    SPEC: ClassVar[dict] = dict(
        size=(0.5, 0.7),
        headers=[("J1", *column(0.05, 0.05, 7))],
        holes=[(0.4, 0.1), (0.4, 0.6)],
    )

    def __init__(self, sensor: OneOf[TOF_MODELS] = "VL53L1X"):
        check_model("ToF sensor", sensor, self.MODELS)
        w, h = self.SPEC["size"]
        super().__init__(w * INCH, h * INCH, thickness=1.0, color=POLOLU_GREEN,
                         name=f"Pololu {sensor} carrier")
        self.sensor, self.spec = sensor, self.SPEC
        build_carrier(self, self.SPEC)
        x, y = board_xy(self.SPEC, 0.27, 0.35)
        self.place(SensorChip(sensor), ref="U1", x=x, y=y, rotation=90)


IMU_MODELS: dict[str, dict] = {
    "LSM6DS33": dict(
        size=(0.4, 0.9),
        headers=[("J1", *column(0.05, 0.05, 9))],
        holes=[(0.3, 0.1)],
        chips=[("U1", "LSM6DS33", (0.25, 0.5))],
    ),
    "MinIMU-9 v5": dict(
        size=(0.8, 0.5),
        headers=[("J1", *column(0.05, 0.05, 5))],
        pads=[(0.15, 0.25, 0.04)],
        holes=[(0.7, 0.4)],
        chips=[("U1", "LSM6DS33", (0.33, 0.25)), ("U2", "LIS3MDL", (0.55, 0.2))],
    ),
    "AltIMU-10 v5": dict(
        size=(1.0, 0.5),
        headers=[("J1", *column(0.05, 0.05, 5))],
        pads=[(0.15, 0.25, 0.04)],
        holes=[(0.7, 0.4), (0.9, 0.1)],
        chips=[("U1", "LSM6DS33", (0.33, 0.25)), ("U2", "LIS3MDL", (0.55, 0.2)),
               ("U3", "LPS25H", (0.86, 0.3))],
    ),
}


@assembly(
    category="Sensors/Pololu",
    name="Pololu IMU carrier",
    standard="Pololu LSM6DS33 carrier (#2736), MinIMU-9 v5 (#2738), AltIMU-10 v5 (#2739)",
    configurations={k: dict(model=k) for k in IMU_MODELS},
)
class IMUCarrier(PCB):
    """Pololu IMU carrier: a 0.1" row pins-down, #2 / M2 ``mount_<n>``
    hole(s), the ST sensor chips on top.

    Args:
        model: ``LSM6DS33``, ``MinIMU-9 v5`` or ``AltIMU-10 v5``.
    """

    MODELS: ClassVar[dict] = IMU_MODELS

    def __init__(self, model: OneOf[IMU_MODELS] = "MinIMU-9 v5"):
        spec = check_model("IMU carrier", model, self.MODELS)
        w, h = spec["size"]
        super().__init__(w * INCH, h * INCH, thickness=1.0, color=POLOLU_GREEN,
                         name=f"Pololu {model}")
        self.model, self.spec = model, spec
        build_carrier(self, spec)
        for ref, chip, (cx, cy) in spec["chips"]:
            x, y = board_xy(spec, cx, cy)
            self.place(SensorChip(chip), ref=ref, x=x, y=y)


# Encoder board outlines, shaft-centred (mm, CCW, (x, y, bulge)).
# 3081: arc of r = 5.93 through (±5.8, 0) and (0, 4.7) -> 156.1 deg sweep.
_ARC_3081 = 0.8104
ENCODER_MODELS: dict[str, dict] = {
    "pins": dict(
        outline=[(-5.8, -5.9), (5.8, -5.9), (5.8, 0.0, _ARC_3081), (-5.8, 0.0)],
        size=(11.6, 10.6), connector=None,
        url="https://www.pololu.com/file/0J1252/magnetic-encoder-pair-kit-for-micro-metal-gearmotors-hpcb-compatible-dimension-diagram.pdf",
    ),
    "jst": dict(
        outline=[(-5.8, -7.0), (5.8, -7.0), (5.8, 0.0, 1.0), (-5.8, 0.0)],
        size=(11.6, 12.8), connector=(0.0, -4.6),
        url="https://www.pololu.com/file/0J1721/pololu-4760-4761-dimensions.pdf",
    ),
}


@assembly(
    category="Sensors/Pololu",
    name="Magnetic encoder board for micro metal gearmotors",
    standard="Pololu #3081 (2 mm pins) / #4760 (JST SH top entry), 12 CPR",
    configurations={"2 mm pins (#3081)": dict(connector="pins"),
                    "JST SH top entry (#4760)": dict(connector="jst")},
)
class MicroGearmotorEncoder(PCB):
    """The encoder PCB of Pololu's magnetic encoder kit: shaft-centred
    frame (the motor's extended back shaft passes the 1.63 mm hole at the
    origin), the two Hall sensors 90 deg apart above it, the six signal
    holes on 2 mm (or a JST SH 6-pin top-entry header, ``port_J1``) below.
    Anchor ``motor_face`` (on the PCB; +Z out of the underside, into the
    motor) sits on a micro metal gearmotor's ``rear``.

    Args:
        connector: ``pins`` (#3081, bare 2 mm holes) or ``jst`` (#4760).
    """

    MODELS: ClassVar[dict] = ENCODER_MODELS

    def __init__(self, connector: OneOf[ENCODER_MODELS] = "pins"):
        spec = check_model("encoder connector", connector, self.MODELS)
        w, h = spec["size"]
        super().__init__(w, h, thickness=0.8, color=POLOLU_GREEN, outline=spec["outline"],
                         name=f"Pololu magnetic encoder ({connector})")
        self.connector, self.spec = connector, spec
        drill_pad(self, "shaft_hole", 0.0, 0.0, 1.63)
        for sx in (-1, 1):
            drill_pad(self, f"motor_{'m1' if sx < 0 else 'm2'}", sx * 3.4, 0.0, 1.02)
        for i, sx in enumerate((-1, 1), start=1):
            self.place(SOTPackage("SOT-23-3"), ref=f"U{i}", x=sx * 3.25, y=2.4,
                       rotation=-45.0 * sx)
        if spec["connector"] is None:
            for k in range(6):
                drill_pad(self, f"pin_{k + 1}", (k - 2.5) * 2.0, -4.8, 0.89)
        else:
            cx, cy = spec["connector"]
            self.place(JSTConnector("SH", 6, entry="top"), ref="J1", x=cx, y=cy)
        self.add_anchor(
            make_anchor("motor_face", (0.0, 0.0, 0.0), z_axis=(0, 0, -1), x_axis=(-1, 0, 0))
        )


@part(
    category="Sensors/Pololu",
    name="Encoder magnetic disc",
    standard="Pololu magnetic encoder disc, 7.7 x 2.0 mm, 1.0 mm bore",
)
class EncoderMagnetDisc(Part):
    """The 6-pole magnetic disc of the micro metal gearmotor encoder kit
    (drawing w1r02a, https://www.pololu.com/file/0J1252/): 7.7 mm x 2.0 mm
    with a 1.0 mm press-fit bore. ``bore`` (``Bore``, d = 1.0) at its
    outer face (z = 2), +Z into the disc: it takes the motor's
    ``back_shaft_end`` flush."""

    D: ClassVar[float] = 7.7
    T: ClassVar[float] = 2.0

    def __init__(self):
        super().__init__()
        add_cylinder_z(self, self.D / 2.0, self.T, z0=0.0)
        add_cylinder_z(self, 0.5, self.T + 0.2, z0=-0.1, cut=True)
        self.paint("#2a2a2a")
        bore = self.add_anchor(make_anchor("bore", (0.0, 0.0, self.T), z_down=True))
        self.add_interface(Bore(d=1.0, fit="press"), bore)


__all__ = [
    "QTRSensorArray",
    "ToFSensorCarrier",
    "IMUCarrier",
    "MicroGearmotorEncoder",
    "EncoderMagnetDisc",
    "ReflectanceSensor",
    "QTR_MODELS",
    "IMU_MODELS",
    "ENCODER_MODELS",
]
