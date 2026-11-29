"""Shared builder for Pololu carrier boards drawn from Pololu's drill files.

Pololu publishes, for each carrier, a dimension drawing (PDF) and a drill
file (``<devcode>-drill.dxf``, inches, origin at the board's lower-left
corner, one crosshair per drilled hole whose arm length is the drill
diameter). The board specs below are transcribed from those files: board
size, 0.1" header rows (0.040" drills), #2 / M2 mounting holes (0.086"
drills), larger power pads and the USB connector position.

A spec is plain data so every board class stays a thin ``PCB`` subclass:

* ``size``: ``(W, H)`` in inches;
* ``headers``: ``(ref, (x0, y0), (x1, y1), n)`` -- a 1 x ``n`` 0.1" row from
  its first to its last pin (drill-file inches), soldered pins-down
  (``side="bottom"``) like Pololu's breadboard carriers;
* ``holes``: mounting-hole centres (inches, 0.086" drill unless
  ``hole_d`` says otherwise);
* ``pads``: ``(x, y, drill)`` power / motor pads (inches) drilled as bare
  holes (their terminal blocks ship loose);
* ``terminals``: ``(ref, (x0, y0), (x1, y1), n, pitch_mm)`` where a terminal
  block fits when ``terminal_blocks=True``; wires enter from the nearest
  board edge;
* ``usb``: ``(x_in, overhang_mm)`` a USB Micro-B on the top edge;
* ``parts``: ``(ref, factory, (x, y), rotation[, side])`` other parts
  (2-row headers; chips, whose positions are estimated from the drawings).
"""

from __future__ import annotations

import math
from typing import Any, Callable

from cadbuildr.foundation import make_anchor

from ..components import PinHeader, ScrewTerminal, USBMicroB
from ..constants import INCH
from ..errors import ElectronicsError
from ..pcb import PCB

POLOLU_GREEN = "#106b3f"
POLOLU_BLUE = "#1d3d8f"
POLOLU_PURPLE = "#5a2a82"
MOUNT_DRILL = 0.086 * INCH  # #2 / M2 holes on every Pololu carrier
PITCH = 0.1


def board_xy(spec: dict, x_in: float, y_in: float) -> tuple[float, float]:
    """Drill-file inches (origin lower-left) -> board-centred millimetres."""
    w, h = spec["size"]
    return (x_in - w / 2.0) * INCH, (y_in - h / 2.0) * INCH


def _row_pose(spec: dict, p0, p1, n: int, pitch_mm: float) -> tuple[float, float, float]:
    """Centre (mm) and rotation of a 1 x n row from its first to last pin;
    checks the drill-file spacing against the pitch."""
    (x0, y0), (x1, y1) = board_xy(spec, *p0), board_xy(spec, *p1)
    length = math.hypot(x1 - x0, y1 - y0)
    if n > 1 and abs(length - (n - 1) * pitch_mm) > 0.05:
        raise ElectronicsError(
            f"row {p0}..{p1} is {length:.2f} mm long, not {n - 1} x {pitch_mm} mm"
        )
    rot = 0.0 if abs(y1 - y0) < 1e-6 else 90.0
    return (x0 + x1) / 2.0, (y0 + y1) / 2.0, rot


def drill_pad(pcb: PCB, name: str, x: float, y: float, diameter: float) -> None:
    """A bare plated hole at board ``(x, y)`` mm (a power pad, an unused
    header position): an anchor on the top face and a through ``Hole``."""
    board = pcb.board
    at = board.add_anchor(make_anchor(name, (x, y, board.thickness)))
    board.add_operations(board.drill_operations(at, diameter))


def build_carrier(pcb: PCB, spec: dict, terminal_blocks: bool = False) -> None:
    """Populate ``pcb`` from a carrier ``spec`` (see the module docstring)."""
    w, h = spec["size"]
    for ref, p0, p1, n in spec.get("headers", ()):
        x, y, rot = _row_pose(spec, p0, p1, n, 2.54)
        pcb.place(PinHeader(positions=n), ref=ref, x=x, y=y, rotation=rot, side="bottom")
    for i, (hx, hy) in enumerate(spec.get("holes", ()), start=1):
        x, y = board_xy(spec, hx, hy)
        pcb.mounting_hole(x, y, diameter=spec.get("hole_d", MOUNT_DRILL))
    terminals = spec.get("terminals", ())
    for ref, p0, p1, n, pitch in terminals:
        if terminal_blocks:
            x, y, rot = _row_pose(spec, p0, p1, n, pitch)
            # wires come in from the closer board edge
            if rot:
                outward_x = x > 0
                rot = 90.0 if outward_x else -90.0
            else:
                rot = 0.0 if y < 0 else 180.0
            pcb.place(ScrewTerminal(positions=n, pitch=pitch), ref=ref, x=x, y=y, rotation=rot)
        else:
            (x0, y0), (x1, y1) = board_xy(spec, *p0), board_xy(spec, *p1)
            for k in range(n):
                t = k / (n - 1) if n > 1 else 0.0
                drill_pad(pcb, f"pad_{ref}_{k + 1}", x0 + t * (x1 - x0), y0 + t * (y1 - y0),
                          spec.get("terminal_drill", 1.52))
    for k, (px, py, d) in enumerate(spec.get("pads", ()), start=1):
        x, y = board_xy(spec, px, py)
        drill_pad(pcb, f"pad_{k}", x, y, d * INCH)
    if spec.get("usb") is not None:
        ux, overhang = spec["usb"]
        x, _ = board_xy(spec, ux, 0.0)
        # USBMicroB: 5 mm deep body, mouth at local +Y
        pcb.place(USBMicroB(), ref="J-USB", x=x, y=h * INCH / 2.0 + overhang - 2.5)
    for ref, factory, (px, py), rot, *side in spec.get("parts", ()):
        x, y = board_xy(spec, px, py)
        pcb.place(factory(), ref=ref, x=x, y=y, rotation=rot, side=side[0] if side else "top")


def check_model(cls_name: str, model: str, models: dict) -> dict:
    if model not in models:
        raise ElectronicsError(f"Unknown {cls_name} {model!r}; pick {list(models)}")
    return models[model]


def column(x: float, y0: float, n: int, step: float = PITCH) -> tuple:
    """((x, y0), (x, y0 + (n-1) step), n): a vertical row spec fragment."""
    return (x, y0), (x, round(y0 + (n - 1) * step, 4)), n


def row(y: float, x0: float, n: int, step: float = PITCH) -> tuple:
    """((x0, y), (x0 + (n-1) step, y), n): a horizontal row spec fragment."""
    return (x0, y), (round(x0 + (n - 1) * step, 4), y), n


Factory = Callable[[], Any]
