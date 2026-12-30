"""Cell interconnect: nickel strip (current check against table B) and
copper busbars for prismatic cells (ampacity, slotted holes).

Sources:

- Nickel strip current, conservative "table B" [S76]
  https://www.large-battery.com/blog/sizing-nickel-strips/ ; the more
  permissive "table A" [S72] https://zbotic.in/battery-tab-nickel-strip-width-and-thickness-selection/
  is kept for reference only. Design to table B.
- Copper busbar ampacity: Mersen's reproduction of the copper.org table,
  60 Hz, 30 degC rise over 40 degC ambient, bar on edge [S77][S78]
  https://mersen.com/en/products/bus-bars/copper-ampacity
- LFP busbars: clear the M6 thread, slot the holes for tolerance and
  swelling, torque <= 6-8 N.m [S33][S35].

The "1.2-2 A/mm2" rule and the "2 x 20 mm LFP busbar" are unsourced folklore
in the map and are deliberately not encoded.
"""

from __future__ import annotations

import math
from typing import Dict, Optional, Tuple

from cadbuildr.foundation import Part
from cadbuildr.foundation.holes import clearance_diameter
from cadbuildr.foundation.library import Num, OneOf
from cadbuildr.electronics._library import part  # ids electronics.batteries:<Class>
from cadbuildr.stdlib.choices import pick

from ._geom import box, cylinders, datum, slab
from .cells import prismatic
from .errors import CurrentLimitError, UnknownValueError

NICKEL = "#b9bcc0"
COPPER = "#c77b4a"

# (thickness, width) mm -> (optimal below, acceptable, poor above) A  [S76]
STRIP_TABLE_B: Dict[Tuple[float, float], Tuple[float, float, float]] = {
    (0.10, 5.0): (2.1, 3.0, 4.2),
    (0.10, 7.0): (3.0, 4.5, 6.0),
    (0.15, 7.0): (4.7, 7.0, 9.4),
    (0.20, 7.0): (6.4, 9.6, 12.8),
    (0.30, 7.0): (10.0, 15.0, 20.0),
}
# Table A max continuous (min, max) A [S72]: about 2x more permissive. Reference only.
STRIP_TABLE_A: Dict[Tuple[float, float], Tuple[float, float]] = {
    (0.10, 5.0): (3.0, 5.0),
    (0.15, 8.0): (8.0, 10.0),
    (0.20, 10.0): (12.0, 15.0),
}
# Stock strip [S74][S75]
STRIP_THICKNESSES = (0.10, 0.15, 0.20, 0.30)
STRIP_WIDTHS = (5.0, 7.0, 8.0)
# Resistivity, ohm.m [S72][S73]: pure Ni 6.93-6.99e-8; Ni-plated steel ~16e-8.
RESISTIVITY = {"nickel": 6.99e-8, "nickel_plated_steel": 16e-8}


def strip_rating(thickness: float, width: float) -> Tuple[float, float, float]:
    """Table B (optimal, acceptable, poor) for a strip; UnknownValueError for
    a size table B does not list."""
    key = (round(float(thickness), 2), round(float(width), 1))
    if key not in STRIP_TABLE_B:
        raise UnknownValueError(
            f"nickel strip {key[0]} x {key[1]} mm is not in table B [S76]; "
            f"pick one of {sorted(STRIP_TABLE_B)}"
        )
    return STRIP_TABLE_B[key]


def strip_grade(
    current: float, thickness: float = 0.2, width: float = 7.0, layers: int = 1
) -> str:
    """``optimal`` / ``acceptable`` for ``current`` A shared by ``layers``
    stacked strips; CurrentLimitError above table B's acceptable figure."""
    opt, acc, poor = strip_rating(thickness, width)
    i = float(current) / max(1, int(layers))
    if i <= opt:
        return "optimal"
    if i <= acc:
        return "acceptable"
    raise CurrentLimitError(
        f"{i:.1f} A per {thickness} x {width} mm strip is above table B's acceptable "
        f"{acc} A (poor above {poor} A) [S76]: stack layers, pick a thicker strip, or use copper"
    )


def strip_layers(current: float, thickness: float = 0.2, width: float = 7.0) -> int:
    """Fewest stacked strips that keep ``current`` within table B acceptable."""
    acc = strip_rating(thickness, width)[1]
    return max(1, math.ceil(float(current) / acc - 1e-9))


@part(
    category="Batteries",
    name="Nickel strip",
    standard="Pure nickel strip (stock sizes, table B rating)",
    configurations={
        "0.2 x 7, 40 mm": dict(),
        "0.15 x 7, 2 layers": dict(thickness=0.15, layers=2),
    },
)
class NickelStrip(Part):
    """A straight nickel strip lying flat (length along X, z = 0 the face
    against the cells, ``cell_face`` ``PlaneFace``). ``self.rating`` is the
    table B row [S76]; ``layers`` stacks strips.

    Example::

        from cadbuildr.electronics.batteries import NickelStrip

        NickelStrip()

    Args:
        length: strip length.
        width: stock width (table B lists 5 and 7 mm).
        thickness: stock thickness.
        layers: stacked layers.
    """

    def __init__(
        self,
        length: Num(min=5, max=500, step=1) = 40.0,
        width: OneOf[[5.0, 7.0]] = 7.0,
        thickness: OneOf[[0.10, 0.15, 0.20, 0.30]] = 0.20,
        layers: Num(min=1, max=4, step=1, unit=None, integer=True) = 1,
    ):
        self.rating = strip_rating(thickness, width)
        self.layers = int(layers)
        t = float(thickness) * self.layers
        box(self, (-length / 2, -width / 2, 0.0), (length / 2, width / 2, t))
        self.paint(NICKEL)
        datum(self, "cell_face", 0.0, True)
        self.size = (float(length), float(width), t)


# --------------------------------------------------------------------------- #
# Copper busbar
# --------------------------------------------------------------------------- #

INCH = 25.4
# (thickness in, width in) -> ampacity A [S77][S78]
BUSBAR_AMPACITY: Dict[str, Tuple[float, float, float]] = {
    "1/8 x 1/2": (1 / 8, 1 / 2, 153.0),
    "1/8 x 1": (1 / 8, 1.0, 270.0),
    "1/4 x 1": (1 / 4, 1.0, 400.0),
    "1/4 x 2": (1 / 4, 2.0, 710.0),
}


def busbar_for(current: float) -> str:
    """Smallest listed bar whose ampacity covers ``current`` A."""
    for name, (_, _, amp) in sorted(BUSBAR_AMPACITY.items(), key=lambda kv: kv[1][2]):
        if amp >= current:
            return name
    raise CurrentLimitError(
        f"{current} A is above every listed busbar (max 710 A) [S77]"
    )


@part(
    category="Batteries",
    name="Busbar",
    standard="Copper busbar for prismatic LFP cells (slotted, ampacity-checked)",
    configurations={
        "LF280K series link": dict(),
        "LF304, 200 A": dict(model="EVE LF304", current=200.0),
    },
)
class Busbar(Part):
    """A flat copper busbar joining a pole of one prismatic cell to the
    next cell's pole in a face-to-face stack (cells along Y), with slotted
    clearance holes for the pole thread.

    Hole pitch: the sources state "pole c-c + gap" for cells placed end
    to end along their length (``layout="inline"``); for the usual
    face-to-face stack (``layout="stack"``) the next pole is one cell
    thickness + ``gap`` away (derived from the same table). Holes are slotted
    along the pitch by ``slot`` for tolerance and swelling [S33][S35].

    Frame: centred, z = 0 the face on the poles (``pole_face``); holes
    ``hole_1`` / ``hole_2`` (``PlaneFace`` at the hole centres).

    Example::

        from cadbuildr.electronics.batteries import Busbar

        Busbar()

    Args:
        model: prismatic cell (``PRISMATIC``).
        bar: copper section (``BUSBAR_AMPACITY``, inches).
        current: continuous current to check (A).
        gap: cell-to-cell gap.
        layout: ``stack`` (face to face) or ``inline`` (end to end).
        slot: extra slot length along the pitch (default 2.0 = the +/-1.0 mm
            thickness tolerance of the LF280K [S33], derived).
    """

    def __init__(
        self,
        model: OneOf[
            ["EVE LF280K", "EVE LF304", "EVE MB31", "EVE LF105"]
        ] = "EVE LF280K",
        bar: OneOf[list(BUSBAR_AMPACITY)] = "1/8 x 1",
        current: Optional[float] = None,
        gap: Num(min=0, max=20, step=0.5) = 2.0,
        layout: OneOf[["stack", "inline"]] = "stack",
        slot: Num(min=0, max=6, step=0.5) = 2.0,
    ):
        bar = pick("bar", bar, BUSBAR_AMPACITY)
        layout = pick("layout", layout, ["stack", "inline"])
        s = prismatic(model)
        if s.pole_cc is None:
            raise UnknownValueError(
                f"pole c-c of {model} is unknown; pick another model"
            )
        t_in, w_in, amp = BUSBAR_AMPACITY[bar]
        self.ampacity, self.bar = amp, bar
        if current is not None and float(current) > amp:
            raise CurrentLimitError(
                f"{current} A exceeds the {bar} in copper bar's {amp} A [S77]; use {busbar_for(float(current))}"
            )
        thread = s.thread or "M6"  # retail LF304 / MB31 come with M6 studs [S36][S38]
        hole = clearance_diameter(float(thread[1:]))
        self.pitch = (s.t + gap) if layout == "stack" else (s.pole_cc + gap)
        T, W = t_in * INCH, w_in * INCH
        L = self.pitch + W  # half a bar width of copper past each hole centre
        slab(self, L, W, 0.0, T, r=min(3.0, W / 4))
        for k, sx in enumerate((-1.0, 1.0), start=1):
            x = sx * self.pitch / 2
            if slot > 0:
                box(
                    self,
                    (x - slot / 2, -hole / 2, -0.01),
                    (x + slot / 2, hole / 2, T + 0.01),
                    cut=True,
                )
                cylinders(
                    self,
                    [(x - slot / 2, 0.0), (x + slot / 2, 0.0)],
                    hole / 2,
                    -0.01,
                    T + 0.01,
                    cut=True,
                )
            else:
                cylinders(self, [(x, 0.0)], hole / 2, -0.01, T + 0.01, cut=True)
            datum(self, f"hole_{k}", 0.0, True, xy=(x, 0.0))
        self.paint(COPPER)
        datum(self, "pole_face", 0.0, True)
        self.size, self.hole, self.torque_max = (L, W, T), hole, s.torque_max
        self.current = None if current is None else float(current)

    def __checks__(self) -> list:
        from .checks import busbar_issues

        return busbar_issues(self)


__all__ = [
    "BUSBAR_AMPACITY",
    "Busbar",
    "NickelStrip",
    "RESISTIVITY",
    "STRIP_TABLE_A",
    "STRIP_TABLE_B",
    "busbar_for",
    "strip_grade",
    "strip_layers",
    "strip_rating",
]
