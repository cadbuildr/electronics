"""PCB mounting hardware: hex standoffs (spacers) that hold a board off a
plate, connected through foundation interfaces.

A standoff's **top** end (``top``, +Z up, a female thread) is a ``NutSeat``:
connect it to a board's ``mount_<n>_under`` ``ScrewHole`` and the standoff
hangs under the hole. Its **bottom** end (``bottom``, +Z down) is another
``NutSeat`` (female-female: it sits on a plate's ``ScrewHole``) or a
``ScrewHead`` shoulder (male-female: its stud goes into the plate hole)::

    asm.ground(pcb)
    asm.connect_all(lambda: Standoff("M3", 10), pcb.group("mount_under"), own="top")
    asm.connect_all(lambda: DIN912Screw("M3", 6), pcb.group("mount"))   # stdlib
"""

from __future__ import annotations

import math
from typing import ClassVar

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Hexagon,
    Part,
    Point,
    Sketch,
    make_anchor,
)
from cadbuildr.foundation.interfaces import NutSeat, ScrewHead
from cadbuildr.foundation.library import Num, OneOf, part
from cadbuildr.stdlib.choices import pick

from .errors import ElectronicsError

BRASS = "#c9a23a"
NYLON = "#efefe8"


@part(
    category="Hardware/Standoffs",
    name="Hex standoff",
    standard="M2 / M2.5 / M3 brass or nylon PCB spacer",
    configurations={
        "M3 x 10 F-F": dict(size="M3", length=10, style="female-female"),
        "M2.5 x 11 M-F (Raspberry Pi)": dict(
            size="M2.5", length=11, style="male-female"
        ),
        "M2 x 6 F-F": dict(size="M2", length=6, style="female-female"),
    },
)
class Standoff(Part):
    """Hex PCB standoff along +Z from z=0 (bottom) to ``length`` (top).

    Example::

        from cadbuildr.electronics import Standoff

        Standoff(size="M3", length=10, style="female-female")

    Args:
        size: thread size.
        length: body length (the gap it makes).
        style: ``female-female`` or ``male-female`` (threaded stud at the bottom).
        material: brass or nylon (colour only), or any other text (it only names
            the part in the BOM).
    """

    SIZES: ClassVar[dict] = {
        # across flats, tapped bore, stud length (male)
        "M2": dict(af=4.0, bore=1.6, stud=3.5),
        "M2.5": dict(af=5.0, bore=2.05, stud=5.0),
        "M3": dict(af=5.5, bore=2.5, stud=6.0),
    }

    def __init__(
        self,
        size: OneOf[SIZES] = "M3",
        length: Num(min=2, max=60, step=1) = 10,
        style: OneOf[["female-female", "male-female"]] = "female-female",
        material: OneOf[["brass", "nylon"]] = "brass",
    ):
        style = pick("style", style, ['female-female', 'male-female'], ElectronicsError)
        if size not in self.SIZES:
            raise ElectronicsError(
                f"Unknown standoff size {size!r}; pick {list(self.SIZES)}"
            )
        if style not in ("female-female", "male-female"):
            raise ElectronicsError(f"Unknown standoff style {style!r}")
        if length <= 0:
            raise ElectronicsError(f"Standoff length must be > 0 (got {length})")
        s = self.SIZES[size]
        self.size, self.length, self.style = size, float(length), style
        radius = s["af"] / math.sqrt(3.0)  # circumradius of the hex
        self.add_operation(
            Extrusion(
                Hexagon(center=Point(Sketch(self.xy()), 0, 0), radius=radius),
                float(length),
            )
        )
        self.add_operation(
            Extrusion(
                Circle(Point(Sketch(self.xy()), 0, 0), s["bore"] / 2.0),
                0.0 if style == "female-female" else float(length) * 0.5,
                float(length),
                cut=True,
            )
        )
        if style == "male-female":
            stud_d = float(size.lstrip("M"))
            self.add_operation(
                Extrusion(
                    Circle(Point(Sketch(self.xy()), 0, 0), stud_d / 2.0),
                    -s["stud"],
                    0.0,
                )
            )
        self.paint(BRASS if material == "brass" else NYLON)

        top = self.add_anchor(make_anchor("top", (0.0, 0.0, float(length))))
        bottom = self.add_anchor(make_anchor("bottom", (0.0, 0.0, 0.0), z_down=True))
        self.add_anchor(make_anchor("axis", (0.0, 0.0, 0.0)))
        self.add_interface(NutSeat(size=size), top)
        if style == "female-female":
            self.add_interface(NutSeat(size=size), bottom)
        else:
            self.add_interface(ScrewHead(size=size, length=s["stud"]), bottom)


@part(
    category="Hardware/Standoffs",
    name="Round standoff",
    standard="M2 / M2.5 / M3 round brass spacer, threaded through",
    configurations={"M2 x 6": dict(size="M2", length=6), "M3 x 10": dict(size="M3", length=10)},
)
class RoundStandoff(Part):
    """Round standoff along +Z from z=0 (``bottom``) to ``length`` (``top``),
    threaded through. Both ends are a ``NutSeat``, as on :class:`Standoff`.

    Makers differ in the outside diameter for one thread: 3 to 4 mm are sold for
    M2. The defaults are the slim ones; pass the ``d`` of the part you have. The
    bore is drawn at the tap drill diameter.

    Example::

        from cadbuildr.electronics import RoundStandoff

        RoundStandoff(size="M2", length=6)

    Args:
        size: thread size.
        length: body length.
        d: outside diameter; default by size (mm).
    """

    SIZES: ClassVar[dict] = {
        # outside diameter (est.), tap drill
        "M2": dict(d=3.0, bore=1.6),
        "M2.5": dict(d=4.0, bore=2.05),
        "M3": dict(d=5.0, bore=2.5),
    }

    def __init__(
        self,
        size: OneOf[SIZES] = "M2",
        length: Num(min=2, max=60, step=0.5) = 6,
        d: float | None = None,
    ):
        super().__init__()
        if size not in self.SIZES:
            raise ElectronicsError(
                f"Unknown standoff size {size!r}; pick {list(self.SIZES)}"
            )
        spec = self.SIZES[size]
        d = float(spec["d"] if d is None else d)
        if length <= 0:
            raise ElectronicsError(f"Standoff length must be > 0 (got {length})")
        if d <= float(size.lstrip("M")):
            raise ElectronicsError(f"A {size} standoff needs d above its thread (got {d})")
        self.size, self.length, self.d, self.bore = size, float(length), d, spec["bore"]
        for radius, z0, z1, cut in (
            (d / 2.0, 0.0, self.length, False),
            (self.bore / 2.0, -0.01, self.length + 0.01, True),
        ):
            circle = Circle(Point(Sketch(self.xy()), 0, 0), radius)
            self.add_operation(Extrusion(circle, z0, z1, cut=cut))
        self.paint(BRASS)
        top = self.add_anchor(make_anchor("top", (0.0, 0.0, self.length)))
        bottom = self.add_anchor(make_anchor("bottom", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(NutSeat(size=size), top)
        self.add_interface(NutSeat(size=size), bottom)


__all__ = ["RoundStandoff", "Standoff"]
