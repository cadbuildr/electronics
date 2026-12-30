"""Worked projects built only from library parts (each a configurable)."""

from __future__ import annotations

from cadbuildr.foundation.library import Num, assembly

from .components import Diode, JSTConnector, TactileButton, USBTypeC
from .errors import ElectronicsError
from .packages import QFNPackage, ChipPackage
from .pcb import PCB

KEY_PITCH = 19.05  # 0.75", the standard keyboard key spacing


@assembly(
    category="Showcase",
    name="Macro keypad",
    configurations={
        "3 x 4": dict(rows=3, cols=4),
        "2 x 3": dict(rows=2, cols=3),
        "4 x 4 numpad": dict(rows=4, cols=4),
    },
)
class MacroKeypad(PCB):
    """A matrix macro keypad: 12 mm switches on 19.05 mm key pitch, one
    1N4148 per key, an RP2040 (QFN-56) with USB-C on the top edge, a JST-PH
    expansion port and four M3 corner holes. Put it in a case with
    ``BoardInEnclosure(board="MacroKeypad")``.

    Example::

        from cadbuildr.electronics import MacroKeypad

        MacroKeypad(rows=3, cols=4)

    Other interfaces (default inputs, mm): ``bottom`` PlaneFace at (0, 0, 0),
    facing -Z; ``port_<ref>`` ConnectorPort (SW1, SW2, SW3, SW4, SW5, SW6, SW7,
    SW8, SW9, SW10, SW11, SW12, J-EXT), facing +Z; ``port_J-USB`` ConnectorPort
    at (0, 41.58, 3.23), facing +Y; ``mount_<n>`` ScrewHole (n = 1 to 4),
    facing +Z; ``mount_<n>_under`` ScrewHole (n = 1 to 4), facing -Z.

    Args:
        rows: key rows.
        cols: key columns.
    """

    def __init__(
        self,
        rows: Num(min=1, max=8, step=1, unit=None, integer=True) = 3,
        cols: Num(min=1, max=10, step=1, unit=None, integer=True) = 4,
    ):
        rows, cols = int(rows), int(cols)
        if rows < 1 or cols < 1:
            raise ElectronicsError(
                f"MacroKeypad needs at least one key (got {rows} x {cols})"
            )
        top_band = 22.0
        width = cols * KEY_PITCH + 8.0
        height = rows * KEY_PITCH + top_band + 4.0
        super().__init__(
            width, height, color="black", name=f"Macro keypad {rows}x{cols}"
        )
        self.rows, self.cols = rows, cols

        x0 = -(cols - 1) * KEY_PITCH / 2.0
        y_top = height / 2.0 - top_band - KEY_PITCH / 2.0
        for r in range(rows):
            for c in range(cols):
                n = r * cols + c + 1
                x, y = x0 + c * KEY_PITCH, y_top - r * KEY_PITCH
                self.place(TactileButton("12x12"), ref=f"SW{n}", x=x, y=y)
                self.place(Diode("1N4148"), ref=f"D{n}", x=x, y=y - 8.0, side="bottom")

        # Controller strip along the top edge.
        y_ctrl = height / 2.0 - top_band / 2.0
        self.place(USBTypeC(), ref="J-USB", x=0.0, y=height / 2.0 - 3.65)
        self.place(QFNPackage("QFN-56_7x7"), ref="U1", x=-14.0, y=y_ctrl - 2.0)
        self.place(ChipPackage("C_0603"), ref="C1", x=-6.0, y=y_ctrl - 2.0)
        self.place(JSTConnector("PH", 4), ref="J-EXT", x=14.0, y=y_ctrl - 2.0)

        inset = 3.5
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.mounting_hole(
                    sx * (width / 2.0 - inset), sy * (height / 2.0 - inset)
                )


__all__ = ["MacroKeypad", "KEY_PITCH"]
