"""Pololu pushbutton power switches (wave 2).

From the Pololu dimension drawings and drill files (inches, origin
lower-left):

* Mini Pushbutton Power Switch with Reverse Voltage Protection, LV / SV,
  https://www.pololu.com/product/2808 and /2809 --
  /file/0J1101/mini-pushbutton-power-switch-with-reverse-voltage-protection-dimension-diagram.pdf,
  drill /file/0J1097/psw03a-drill.dxf: 0.6" x 0.7" (15.2 x 17.8 mm),
  1.02 mm board, 13 header holes (a 1 x 7 row at x = 0.05" and a 1 x 6
  row at x = 0.55" from y = 0.15"), pushbutton 1.9 mm over the board;
* Big Pushbutton Power Switch with Reverse Voltage Protection, MP / HP,
  https://www.pololu.com/product/2812 and /2813 --
  /file/0J1102/big-pushbutton-power-switch-with-reverse-voltage-protection-dimension-diagram.pdf,
  drill /file/0J1099/psw03b-drill.dxf: 0.8" x 1.0" (20.3 x 25.4 mm),
  1.57 mm board, two 1 x 8 rows 0.7" apart, four 2.18 mm power pads on
  5.00 mm along the top edge (for a 5 mm terminal block), MOSFETs 2.4 mm
  tall.

The on-board pushbutton is ``port_SW1`` (kind ``button-smd``, +Z up) for an
enclosure button hole; a fitted terminal block (``terminal_blocks=True``,
Big switch only) is ``port_J-PWR``.

Estimated: the SMD pushbutton body (3.0 x 2.6 mm) and its position, the
MOSFET packages (modelled as SOT-223) and positions.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import OneOf, assembly

from .._solids import add_box
from ..constants import COLORS, INCH
from ..errors import ElectronicsError
from ..footprint import ElectronicComponent, Footprint, Pad
from ..packages import SOTPackage
from ..pcb import PCB
from ._pololu import POLOLU_GREEN, board_xy, build_carrier, check_model, column


class SMDPushbutton(ElectronicComponent):
    """A small side-legged SMD pushbutton (power switch boards):
    ``port`` (``actuator``) on top, kind ``button-smd``.

    Args:
        height: top of the plunger above the board.
    """

    def __init__(self, height: float = 1.9, body: tuple[float, float] = (3.0, 2.6)):
        super().__init__()
        bw, bd = body
        self._body = body
        add_box(self, bw, bd, height - 0.4, z0=0.0)
        add_box(self, 1.4, 1.2, 0.4, z0=height - 0.4)
        self.paint(COLORS.plastic_black)
        self._pads = [Pad(sx * (bw / 2.0 + 0.3), 0.0, pad_diameter=0.8, name=str(i))
                      for i, sx in enumerate((-1, 1), 1)]
        self.add_port("button-smd", 1.4, 1.2, (0.0, 0.0, height), (0.0, 0.0, 1.0),
                      name="actuator")
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="SW_SMD_PUSH", pads=self._pads,
                         courtyard=(self._body[0] + 1.2, self._body[1] + 0.4))


SWITCH_MODELS: dict[str, dict] = {
    "Mini LV": dict(
        size=(0.6, 0.7), t=1.0,
        headers=[("J1", *column(0.05, 0.05, 7)), ("J2", *column(0.55, 0.15, 6))],
        button=(0.3, 0.1, 1.9), fets=[],
    ),
    "Mini SV": dict(
        size=(0.6, 0.7), t=1.0,
        headers=[("J1", *column(0.05, 0.05, 7)), ("J2", *column(0.55, 0.15, 6))],
        button=(0.3, 0.1, 1.9), fets=[],
    ),
    "Big MP": dict(
        size=(0.8, 1.0), t=1.6,
        headers=[("J1", *column(0.05, 0.1, 8)), ("J2", *column(0.75, 0.1, 8))],
        terminals=[("J-PWR", (0.1047, 0.91), (0.6953, 0.91), 4, 5.0)],
        terminal_drill=2.18,
        button=(0.4, 0.12, 1.9), fets=[(0.27, 0.62), (0.53, 0.62)],
    ),
    "Big HP": dict(
        size=(0.8, 1.0), t=1.6,
        headers=[("J1", *column(0.05, 0.1, 8)), ("J2", *column(0.75, 0.1, 8))],
        terminals=[("J-PWR", (0.1047, 0.91), (0.6953, 0.91), 4, 5.0)],
        terminal_drill=2.18,
        button=(0.4, 0.12, 1.9), fets=[(0.27, 0.62), (0.53, 0.62)],
    ),
}


@assembly(
    category="Modules/Pololu",
    name="Pushbutton power switch",
    standard='Pololu Mini (0.6" x 0.7", #2808/2809) / Big (0.8" x 1.0", #2812/2813) pushbutton power switch',
    configurations={"Mini LV": dict(model="Mini LV"), "Big MP": dict(model="Big MP"),
                    "Big MP with terminal block": dict(model="Big MP", terminal_blocks=True)},
)
class PowerSwitch(PCB):
    """Pololu pushbutton power switch with reverse voltage protection:
    ``port_SW1`` (the pushbutton), 0.1" rows pins-down, and on the Big
    version four 5 mm power pads (``port_J-PWR`` with ``terminal_blocks``).

    Args:
        model: ``Mini LV``, ``Mini SV``, ``Big MP`` or ``Big HP``.
        terminal_blocks: fit the 5 mm terminal block (Big only).
    """

    MODELS: ClassVar[dict] = SWITCH_MODELS

    def __init__(self, model: OneOf[SWITCH_MODELS] = "Mini LV", terminal_blocks: bool = False):
        spec = check_model("power switch", model, self.MODELS)
        if terminal_blocks and not spec.get("terminals"):
            raise ElectronicsError(f"the {model} switch has no terminal-block pads")
        w, h = spec["size"]
        super().__init__(w * INCH, h * INCH, thickness=spec["t"], color=POLOLU_GREEN,
                         name=f"Pololu {model} pushbutton power switch")
        self.model, self.spec = model, spec
        build_carrier(self, spec, terminal_blocks=terminal_blocks)
        bx, by, bh = spec["button"]
        x, y = board_xy(spec, bx, by)
        self.place(SMDPushbutton(bh), ref="SW1", x=x, y=y)
        for i, (fx, fy) in enumerate(spec["fets"], start=1):
            x, y = board_xy(spec, fx, fy)
            self.place(SOTPackage("SOT-223"), ref=f"Q{i}", x=x, y=y, rotation=90)


__all__ = ["PowerSwitch", "SMDPushbutton", "SWITCH_MODELS"]
