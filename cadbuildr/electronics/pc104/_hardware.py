"""Fasteners used by the PC/104 templates (private): stdlib catalogue parts, named
``<PN> <NOUN>, <MODIFIER>`` so the tree reads like the bill of materials.

Only three screw kinds are used across a satellite (the DFA "few fastener
kinds" rule): M3 threaded rod (the PC/104 tie rods), ISO 7045 M3 x 10 pan
head screws (end frames to rails) and ISO 7045 M2 x 6 pan head screws
(panels and daughter modules). Nuts and washers follow from them.

Every helper returns the part already placed: ``place(asm, part, at,
down=True)`` grounds a screw so its head seats at ``at`` and its shank
runs along -Z (``down=False``: along +Z, head below).
"""

from __future__ import annotations

import math
from typing import Any, Sequence

from cadbuildr.foundation import Part

from ._geom import cyl, hole, paint, set_name
from .._library import part

__all__ = [
    "M2_SCREW_LENGTH",
    "SPACER_OD",
    "StackSpacer",
    "rod",
    "screw",
    "standoff",
]

#: The one M2 screw length used (panels <= 2.5 mm, daughter modules).
M2_SCREW_LENGTH = 6
#: Round stack spacer outside diameter (aluminium, M3 clearance bore).
SPACER_OD = 5.5
SPACER_BORE = 3.2
ALUMINIUM_GREY = "#a9aeb5"


def _rx180() -> tuple:
    return (180.0, 0.0, 0.0)


def screw(
    asm: Any,
    size: str,
    length: float,
    at: Sequence[float],
    down: bool = True,
    axis: str = "z",
) -> Any:
    """An ISO 7045 pan head screw whose head seats at ``at``.

    ``down=True``: the shank runs from the seat along -``axis`` (driven in
    from the + side); ``down=False``: along +``axis``. ``axis`` is ``x``,
    ``y`` or ``z``.
    """
    from cadbuildr.stdlib.fasteners.screws_and_bolts.pan_head_screws_part import (
        PanHeadScrew,
    )

    s = PanHeadScrew(size=size, length=int(length), with_thread=False)
    set_name(s, f"ISO7045-{size}X{int(length)}", "SCREW", "PAN HEAD")
    x, y, z = (float(v) for v in at)
    L = float(int(length))
    # stdlib frame: tip at z = 0, head seat at z = L, head above
    if axis == "z":
        if down:
            asm.ground(s, at=(x, y, z - L))
        else:
            asm.ground(s, at=(x, y, z + L), rot_deg=_rx180())
    elif axis == "x":
        # +Z of the screw -> +X (head towards +X) when driven along -X
        if down:
            asm.ground(s, at=(x - L, y, z), rot_deg=(0.0, 90.0, 0.0))
        else:
            asm.ground(s, at=(x + L, y, z), rot_deg=(0.0, -90.0, 0.0))
    elif axis == "y":
        if down:
            asm.ground(s, at=(x, y - L, z), rot_deg=(-90.0, 0.0, 0.0))
        else:
            asm.ground(s, at=(x, y + L, z), rot_deg=(90.0, 0.0, 0.0))
    else:
        raise ValueError(f"screw axis {axis!r}: x, y or z")
    return s


def rod(asm: Any, size: str, length: float, x: float, y: float, z0: float) -> Any:
    """A DIN 976 threaded rod (stud) from ``z0`` up, ``length`` rounded up
    to the next whole millimetre."""
    from cadbuildr.stdlib.fasteners.threaded_rods.metric_part import (
        MetricThreadedRod,
    )

    L = int(math.ceil(length - 1e-6))
    r = MetricThreadedRod(size=size, length=L, with_thread=False)
    set_name(r, f"DIN976-{size}X{L}", "BOLT", "STUD, THREADED ROD")
    asm.ground(r, at=(x, y, z0))
    return r


def standoff(asm: Any, size: str, length: float, x: float, y: float, z0: float) -> Any:
    """A female-female hex standoff (stdlib) from ``z0`` up."""
    from cadbuildr.stdlib.fasteners.standoffs.hex_standoff_part import HexStandoff

    so = HexStandoff(size=size, length=length, kind="female-female")
    set_name(so, f"HEX-{size}X{int(round(length))}-FF", "STANDOFF", "HEX")
    asm.ground(so, at=(x, y, z0))
    return so


@part(
    category="Electronics/PC104",
    name="Stack spacer",
    description="A round aluminium spacer of the PC/104 tie-rod stack: M3 clearance bore, cut to the gap it sets.",
)
class StackSpacer(Part):
    """Round spacer, ``length`` along +Z from z = 0, on an M3 tie rod.

    Example::

        from cadbuildr.electronics.pc104._hardware import StackSpacer

        StackSpacer(length=13.64)

    Args:
        length: spacer length (mm).
    """

    def __init__(self, length: float = 13.64):
        cyl(self, 0.0, 0.0, SPACER_OD, 0.0, length)
        hole(self, 0.0, 0.0, SPACER_BORE, 0.0, length)
        paint(self, ALUMINIUM_GREY, material="Al 6061-T6")
        self.length = float(length)


def spacer(asm: Any, length: float, x: float, y: float, z0: float) -> Any:
    s = StackSpacer(round(float(length), 2))
    set_name(s, f"SPACER-M3-{int(round(length * 10))}", "STANDOFF", "ROUND")
    asm.ground(s, at=(x, y, z0))
    return s
