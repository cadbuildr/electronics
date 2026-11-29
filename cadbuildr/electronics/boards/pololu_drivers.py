"""Pololu motor drivers and controllers (wave 2): DRV8874 / DRV8876 /
MAX14870 single brushed-DC carriers, the TB67H420FTG dual/single carrier,
Tic stepper motor controllers and Jrk G2 motor controllers.

Every outline, header row, mounting hole, power pad and USB position comes
from the product's Pololu dimension drawing and drill file (inches, origin
at the lower-left corner, transcribed in each ``MODELS`` table):

* DRV8874 / DRV8876 carrier, https://www.pololu.com/product/4035 and
  /product/4036 -- drawing /file/0J1882/drv887x-single-brushed-dc-motor-driver-carrier-dimensions.pdf,
  drill /file/0J1884/md41a-drill.dxf: 0.6" x 0.7" (15.2 x 17.8 mm), two
  1 x 7 rows 0.5" apart, no mounting holes; the DRV8876 (QFN) version,
  /product/4037 (drawing /file/0J1879/, drill md41b) shares the outline;
* MAX14870 carrier, https://www.pololu.com/product/2961 -- /file/0J1337/
  (drill /file/0J1030/md30a-drill.dxf): 0.6" x 0.5", two 1 x 5 rows;
* TB67H420FTG carrier, https://www.pololu.com/product/2999 -- /file/0J1503/
  (drill /file/0J1505/md35a-drill.dxf): 1.0" x 1.2" (25.4 x 30.5 mm),
  a 1 x 12 and a 1 x 7 row, six 0.060" motor / power pads on 3.5 mm, two
  0.086" holes for #2 screws;
* Tic T825 / T500 / 36v4, https://www.pololu.com/product/3131, /3135,
  /3141 -- /file/0J1747/tic-stepper-motor-controller-dimensions.pdf:
  38.1 x 26.7 mm (1.50" x 1.05"), USB Micro-B 1.4 mm past the top edge,
  two 2.18 mm holes for #2 / M2 screws, power / motor pads (0.060") on
  3.5 mm from 1.75 mm;
* Jrk G2 21v3 / 18v19 / 24v13 / 18v27 / 24v21, https://www.pololu.com/product/3142,
  /3146, /3147, /3149 -- drawings /file/0J1547/, /0J1488/, /0J1489/ and
  drills /file/0J1546/umc06a, /0J1490/umc05a, /0J1492/umc04a: 1.0" /
  1.4" / 1.7" x 1.2", USB Micro-B at 0.3", #2 holes, motor / power pads
  0.060" on 3.5 mm (21v3) or 0.110" on 5 mm.

Headers are soldered pins-down (``side="bottom"``); the terminal blocks
Pololu ships loose are fitted with ``terminal_blocks=True`` (else the pads
are bare drilled holes). The USB connector exports ``port_J-USB``
(``usb-micro-b``), fitted terminal blocks ``port_J-MOT`` / ``port_J-PWR``
(``screw-terminal``).

Estimated: chip packages and positions (the population is stylised), the
Tic's 21st control-header hole and its sixth power pad (not modelled), the
Jrk's 2 x 3 block modelled as one 2 x 3 header.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import OneOf, assembly

from ..components import PinHeader
from ..packages import QFNPackage, SmallOutlinePackage
from ..pcb import PCB
from ._pololu import (
    POLOLU_BLUE,
    POLOLU_GREEN,
    build_carrier,
    check_model,
    column,
    row,
)


def _htssop16():
    return SmallOutlinePackage("HTSSOP-16")


def _htssop28():
    return SmallOutlinePackage("HTSSOP-28")


def _qfn16():
    return QFNPackage("QFN-16_3x3")


def _dfn8():
    return QFNPackage("DFN-8_2x3")


def _qfn20():
    return QFNPackage("QFN-20_4x4")


def _qfn28():
    return QFNPackage("QFN-28_5x5")


def _qfn56():
    return QFNPackage("QFN-56_7x7")


def _hdr_2x3():
    return PinHeader(positions=3, rows=2)


def _drv887x(chip) -> dict:
    return dict(
        size=(0.6, 0.7),
        headers=[("J1", *column(0.05, 0.05, 7)), ("J2", *column(0.55, 0.05, 7))],
        parts=[("U1", chip, (0.3, 0.26), 90.0)],
        url="https://www.pololu.com/file/0J1882/drv887x-single-brushed-dc-motor-driver-carrier-dimensions.pdf",
    )


SINGLE_DRIVERS: dict[str, dict] = {
    "DRV8874": _drv887x(_htssop16),
    "DRV8876": _drv887x(_htssop16),
    "DRV8876 QFN": _drv887x(_qfn16),
    "MAX14870": dict(
        size=(0.6, 0.5),
        headers=[("J1", *column(0.05, 0.05, 5)), ("J2", *column(0.55, 0.05, 5))],
        parts=[("U1", _dfn8, (0.24, 0.31), 0.0)],
        url="https://www.pololu.com/file/0J1337/max14870-single-brushed-dc-motor-driver-carrier-dimensions.pdf",
    ),
}


@assembly(
    category="Modules/Pololu",
    name="Single brushed DC motor driver carrier",
    standard='Pololu DRV8874 / DRV8876 (0.6" x 0.7") and MAX14870 (0.6" x 0.5") carriers',
    configurations={k: dict(chip=k) for k in SINGLE_DRIVERS},
)
class SingleMotorDriver(PCB):
    """Pololu single brushed-DC motor driver carrier (see the module
    docstring for the drawings): two 0.1" rows 0.5" apart, pins down.

    Args:
        chip: ``DRV8874``, ``DRV8876``, ``DRV8876 QFN`` or ``MAX14870``.
    """

    MODELS: ClassVar[dict] = SINGLE_DRIVERS

    def __init__(self, chip: OneOf[SINGLE_DRIVERS] = "DRV8874"):
        spec = check_model("motor driver", chip, self.MODELS)
        w, h = spec["size"]
        # 1.02 mm (0.040") board per the drawings' profile view
        super().__init__(w * 25.4, h * 25.4, thickness=1.0, color=POLOLU_GREEN,
                         name=f"Pololu {chip} carrier")
        self.chip, self.spec = chip, spec
        build_carrier(self, spec)


TB67H420FTG_SPEC: dict = dict(
    size=(1.0, 1.2),
    headers=[("J1", *column(0.05, 0.05, 12)), ("J2", *column(0.95, 0.35, 7))],
    holes=[(0.9, 0.1), (0.9, 1.1)],
    terminals=[("J-MOT", (0.835, 0.255), (0.835, 0.944), 6, 3.5)],
    terminal_drill=0.060 * 25.4,
    parts=[("U1", _qfn56, (0.5, 0.47), 0.0)],
)


@assembly(
    category="Modules/Pololu",
    name="TB67H420FTG dual/single motor driver carrier",
    standard='Pololu #2999, 1.0" x 1.2", #2 holes',
    configurations={"Bare pads": dict(), "With terminal blocks": dict(terminal_blocks=True)},
)
class TB67H420FTGCarrier(PCB):
    """Pololu TB67H420FTG dual/single motor driver carrier: 1 x 12 and 1 x 7
    rows, six motor / power pads on 3.5 mm, ``mount_1`` / ``mount_2`` (#2).

    Args:
        terminal_blocks: fit the 3.5 mm terminal block (``port_J-MOT``).
    """

    SPEC: ClassVar[dict] = TB67H420FTG_SPEC

    def __init__(self, terminal_blocks: bool = False):
        w, h = self.SPEC["size"]
        super().__init__(w * 25.4, h * 25.4, color=POLOLU_GREEN,
                         name="Pololu TB67H420FTG carrier")
        self.spec = self.SPEC
        build_carrier(self, self.SPEC, terminal_blocks=terminal_blocks)


def _tic(chip, color) -> dict:
    return dict(
        size=(1.5, 1.05),
        headers=[
            ("J1", *column(0.05, 0.1, 10)),
            ("J2", *row(1.0, 0.55, 5)),
            ("J3", *column(1.45, 0.1, 5)),
        ],
        holes=[(0.2, 0.1), (1.4, 0.95)],
        terminals=[("J-PWR", (1.35, 1.75 / 25.4), (1.35, 15.75 / 25.4), 5, 3.5)],
        terminal_drill=0.060 * 25.4,
        usb=(0.3, 1.4),
        parts=[("U1", chip, (0.75, 0.45), 90.0)],
        color=color,
    )


TIC_MODELS: dict[str, dict] = {
    "T825": _tic(_htssop28, POLOLU_BLUE),
    "T500": _tic(_qfn20, POLOLU_GREEN),
    "36v4": _tic(_qfn28, POLOLU_GREEN),
}


@assembly(
    category="Modules/Pololu",
    name="Tic stepper motor controller",
    standard="Pololu Tic T825 / T500 / 36v4, 38.1 x 26.7 mm, USB Micro-B",
    configurations={k: dict(model=k) for k in TIC_MODELS},
)
class TicStepperController(PCB):
    """Pololu Tic USB multi-interface stepper motor controller:
    ``port_J-USB`` (Micro-B, top edge), two #2 / M2 ``mount_<n>`` holes,
    control headers pins-down, motor / power pads (``port_J-PWR`` with
    ``terminal_blocks=True``).

    Args:
        model: ``T825`` (DRV8825), ``T500`` (MP6500) or ``36v4``.
        terminal_blocks: fit the 3.5 mm power / motor terminal block.
    """

    MODELS: ClassVar[dict] = TIC_MODELS

    def __init__(self, model: OneOf[TIC_MODELS] = "T825", terminal_blocks: bool = False):
        spec = check_model("Tic", model, self.MODELS)
        w, h = spec["size"]
        super().__init__(w * 25.4, h * 25.4, color=spec["color"], name=f"Tic {model}")
        self.model, self.spec = model, spec
        build_carrier(self, spec, terminal_blocks=terminal_blocks)


def _jrk(width: float, big: bool) -> dict:
    """Jrk G2 spec: the 21v3 (``big=False``, 1.0" wide) or the 1.4" / 1.7"
    high-power boards with their right-hand 1 x 8 row and 5 mm pads."""
    common = [
        ("J1", *column(0.05, 0.25, 10)),
        ("J3", *row(0.05, 0.45, 3 if big else 4)),
    ]
    spec = dict(
        size=(width, 1.2),
        usb=(0.3, 1.4),
        parts=[("J2", _hdr_2x3, (0.3, 0.15), 90.0, "bottom"), ("U1", _qfn28, (0.45, 0.6), 0.0)],
    )
    if big:
        tx = width - 0.1
        spec.update(
            headers=common + [("J4", *column(width - 0.205, 0.2487, 8))],
            holes=[(0.1, 0.1), (0.6, 1.1), (tx, 0.1), (tx, 1.1)],
            terminals=[("J-PWR", (tx, 0.305), (tx, 0.8956), 4, 5.0)],
            terminal_drill=0.110 * 25.4,
            pads=[(0.8468, 0.05, 0.040)],
        )
    else:
        spec.update(
            headers=common,
            holes=[(0.1, 0.1), (0.9, 0.1), (0.9, 1.1)],
            terminals=[("J-PWR", (0.925, 0.3933), (0.925, 0.8067), 4, 3.5)],
            terminal_drill=0.060 * 25.4,
            pads=[(0.85, 0.25, 0.04), (0.95, 0.25, 0.04), (0.85, 0.95, 0.04), (0.95, 0.95, 0.04)],
        )
    return spec


JRK_MODELS: dict[str, dict] = {
    "21v3": _jrk(1.0, big=False),
    "18v19": _jrk(1.4, big=True),
    "24v13": _jrk(1.4, big=True),
    "18v27": _jrk(1.7, big=True),
    "24v21": _jrk(1.7, big=True),
}


@assembly(
    category="Modules/Pololu",
    name="Jrk G2 motor controller",
    standard='Pololu Jrk G2 21v3 (1.0" x 1.2"), 18v19 / 24v13 (1.4" x 1.2"), 18v27 / 24v21 (1.7" x 1.2")',
    configurations={k: dict(model=k) for k in ("21v3", "18v19", "24v21")},
)
class JrkG2(PCB):
    """Pololu Jrk G2 USB motor controller with feedback: ``port_J-USB``
    (Micro-B), three / four #2 ``mount_<n>`` holes, control headers
    pins-down, motor / power pads (``port_J-PWR`` with
    ``terminal_blocks=True``).

    Args:
        model: ``21v3``, ``18v19``, ``24v13``, ``18v27`` or ``24v21``.
        terminal_blocks: fit the power / motor terminal block.
    """

    MODELS: ClassVar[dict] = JRK_MODELS

    def __init__(self, model: OneOf[JRK_MODELS] = "21v3", terminal_blocks: bool = False):
        spec = check_model("Jrk G2", model, self.MODELS)
        w, h = spec["size"]
        super().__init__(w * 25.4, h * 25.4, color=POLOLU_GREEN, name=f"Jrk G2 {model}")
        self.model, self.spec = model, spec
        build_carrier(self, spec, terminal_blocks=terminal_blocks)


__all__ = [
    "SingleMotorDriver",
    "TB67H420FTGCarrier",
    "TicStepperController",
    "JrkG2",
    "SINGLE_DRIVERS",
    "TIC_MODELS",
    "JRK_MODELS",
]
