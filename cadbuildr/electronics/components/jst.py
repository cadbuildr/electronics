"""JST wire-to-board headers: PH (2.0 mm), XH (2.5 mm), SH (1.0 mm) and GH
(1.25 mm), top entry (vertical) or side entry (right angle).

Every housing is hollow: the plug cavity is cut out of the housing and the
contacts stand (top entry) or lie (side entry) in it. Dimensions follow the
JST catalogue drawings; formulas per series are in :data:`SERIES` with the
datasheet each row comes from:

* PH — https://www.jst-mfg.com/product/pdf/eng/ePH.pdf (B{n}B-PH-K-S,
  S{n}B-PH-K-S): width ``(n-1)*2.0 + 3.9``, top-entry 4.5 deep x 6.0 tall;
* XH — https://www.jst-mfg.com/product/pdf/eng/eXH.pdf (B{n}B-XH-A,
  S{n}B-XH-A): width ``(n-1)*2.5 + 4.9``, top-entry 5.75 deep x 7.0 tall;
* SH — https://www.jst-mfg.com/product/pdf/eng/eSH.pdf (BM{n}B-SRSS-TB,
  SM{n}B-SRSS-TB, the Qwiic / STEMMA QT connector): body ``(n-1)*1.0 + 3.0``,
  ``n + 4`` over the fixing tabs, side entry 4.25 deep x 2.9 tall;
* GH — https://www.jst-mfg.com/product/pdf/eng/eGH.pdf (BM{n}B-GHS-TBT,
  SM{n}B-GHS-TB): 1.25 mm pitch.

Estimated: side-entry PH / XH depth and height, top-entry SH, all GH body
sizes except the pitch, wall / floor thicknesses (0.6 mm PH / XH, 0.4 mm
SH / GH), contact sections, the polarisation slot, the SMD land sizes, and
the pin row centred in the housing depth.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation.library import Num, OneOf, part

from .._solids import add_box, add_box_y, add_pin_z
from ..errors import FootprintError
from ..footprint import ElectronicComponent, Footprint, Pad, grid_pads

JST_NATURAL = "#f2efe6"

# series -> pitch, valid circuit counts per entry, THT drill (0 = SMD),
# contact section, and per-entry housing: width = (n-1)*pitch + extra,
# depth (along Y), height (Z), part-number pattern.
SERIES: dict[str, dict] = {
    "PH": dict(
        pitch=2.0,
        counts={"top": (2, 16), "side": (2, 16)},
        drill=0.75,
        post=0.64,
        wall=0.6,
        top=dict(extra=3.9, depth=4.5, height=6.0, pn="B{n}B-PH-K-S"),
        side=dict(extra=3.9, depth=6.0, height=4.8, pn="S{n}B-PH-K-S"),
        tabs=0.0,
    ),
    "XH": dict(
        pitch=2.5,
        counts={"top": (2, 20), "side": (2, 20)},
        drill=1.0,
        post=0.64,
        wall=0.6,
        top=dict(extra=4.9, depth=5.75, height=7.0, pn="B{n}B-XH-A"),
        side=dict(extra=4.9, depth=9.2, height=5.75, pn="S{n}B-XH-A"),
        tabs=0.0,
    ),
    "SH": dict(
        pitch=1.0,
        counts={"top": (2, 15), "side": (2, 20)},
        drill=0.0,
        post=0.3,
        wall=0.4,
        top=dict(extra=3.0, depth=3.0, height=4.25, pn="BM{n:02d}B-SRSS-TB"),
        side=dict(extra=3.0, depth=4.25, height=2.9, pn="SM{n:02d}B-SRSS-TB"),
        tabs=1.0,
    ),
    "GH": dict(
        pitch=1.25,
        counts={"top": (2, 15), "side": (2, 15)},
        drill=0.0,
        post=0.4,
        wall=0.4,
        top=dict(extra=3.0, depth=4.0, height=4.25, pn="BM{n:02d}B-GHS-TBT"),
        side=dict(extra=3.0, depth=5.0, height=4.25, pn="SM{n:02d}B-GHS-TB"),
        tabs=1.2,
    ),
}

ENTRIES = ["top", "side"]


@part(
    category="Connectors/Board-to-wire",
    name="JST connector",
    standard="JST PH / XH / SH / GH, top or side entry",
    configurations={
        "PH 2-pin (LiPo)": dict(series="PH", positions=2),
        "XH 4-pin": dict(series="XH", positions=4),
        "SH 4-pin side (Qwiic / STEMMA QT)": dict(series="SH", positions=4, entry="side"),
        "GH 6-pin side": dict(series="GH", positions=6, entry="side"),
    },
)
class JSTConnector(ElectronicComponent):
    """JST wire-to-board header with a hollow housing.

    ``entry="top"`` (vertical): the plug comes in from the top, ``port``
    points +Z. ``entry="side"`` (right angle): the mouth faces local -Y,
    ``port`` points -Y (put it on a board edge).

    Example::

        from cadbuildr.electronics import JSTConnector

        JSTConnector(series="PH", positions=2)

    Args:
        series: JST family (PH 2.0 mm, XH 2.5 mm through-hole; SH 1.0 mm,
            GH 1.25 mm SMD with fixing tabs).
        positions: number of contacts (PH 2-16, XH 2-20, SH 2-15 top /
            2-20 side, GH 2-15).
        entry: ``top`` (vertical) or ``side`` (right angle).
    """

    SERIES: ClassVar[dict] = SERIES
    ENTRIES: ClassVar[list] = ENTRIES

    def __init__(
        self,
        series: OneOf[SERIES] = "PH",
        positions: Num(min=2, max=20, step=1, unit=None, integer=True) = 2,
        entry: OneOf[ENTRIES] = "top",
    ):
        super().__init__()
        if series not in self.SERIES:
            raise FootprintError(
                f"Unknown JST series {series!r}; pick {list(self.SERIES)}"
            )
        if entry not in self.ENTRIES:
            raise FootprintError(f"Unknown JST entry {entry!r}; pick {self.ENTRIES}")
        s = self.SERIES[series]
        positions = int(positions)
        lo, hi = s["counts"][entry]
        if not lo <= positions <= hi:
            raise FootprintError(
                f"JST {series} {entry}-entry comes with {lo}..{hi} circuits, got {positions}"
            )
        h = s[entry]
        self.series, self.positions, self.entry = series, positions, entry
        self.pitch = s["pitch"]
        self.part_number = h["pn"].format(n=positions)
        width = (positions - 1) * s["pitch"] + h["extra"]
        depth, height = h["depth"], h["height"]
        self._width, self._depth, self._height = width, depth, height
        smd = s["drill"] == 0.0
        wall, post = s["wall"], s["post"]
        pitch = s["pitch"]
        xs = [(-(positions - 1) / 2.0 + i) * pitch for i in range(positions)]

        if entry == "top":
            add_box(self, width, depth, height, z0=0.0)
            floor = 1.0 if not smd else 0.6
            add_box(
                self,
                width - 2 * wall,
                depth - 2 * wall,
                height - floor + 0.01,
                z0=floor,
                cut=True,
            )
            # polarisation slot in the back wall
            add_box(self, 1.0, wall + 0.02, height * 0.5, cy=depth / 2.0 - wall / 2.0,
                    z0=height * 0.5 + 0.01, cut=True)
            for x in xs:
                add_pin_z(self, x, 0.0, post, top=height - 1.0,
                          bottom=-3.4 if not smd else 0.0)
            pad_y = 0.0 if not smd else -(depth / 2.0 + 0.8)
        else:
            y0, y1 = -depth / 2.0, depth / 2.0
            add_box(self, width, depth, height, z0=0.0)
            roof = 0.6 if not smd else 0.4
            add_box_y(
                self,
                width - 2 * wall,
                height - roof - wall,
                y0 - 0.01,
                y1 - wall,
                cz=wall + (height - roof - wall) / 2.0,
                cut=True,
            )
            cz = wall + (height - roof - wall) / 2.0
            for x in xs:
                add_box_y(self, post, post, y0 + 1.0, y1, cx=x, cz=cz)
                if not smd:
                    add_pin_z(self, x, y1 - 1.0, post, top=cz, bottom=-3.4)
            pad_y = y1 - 1.0 if not smd else y1 + 0.8
            if smd:
                for x in xs:  # contact feet out of the back onto the lands
                    add_box(self, post, 1.2, 0.2, cx=x, cy=y1 + 0.6, z0=0.0)
        tab = s["tabs"]
        if tab:
            for sx in (-1, 1):
                add_box(self, tab, min(depth, 2.0), 1.2, cx=sx * (width / 2.0 + tab / 2.0), z0=0.0)
        self.paint(JST_NATURAL)

        self._pads = [
            Pad(x, pad_y, drill=s["drill"],
                pad_diameter=0.6 if smd else s["drill"] + 0.5, name=str(i + 1))
            for i, x in enumerate(xs)
        ]
        if tab:
            self._pads += [
                Pad(sx * (width / 2.0 + tab / 2.0), 0.0, drill=0.0, pad_diameter=1.6,
                    name=f"MP{k}")
                for k, sx in enumerate((-1, 1), 1)
            ]
        kind = f"jst-{series.lower()}-{positions}"
        if entry == "top":
            self.add_port(kind, width - 1.0, depth - 1.0, (0.0, 0.0, float(height)),
                          (0.0, 0.0, 1.0))
        else:
            self.add_port(kind, width - 1.0, height - 1.0,
                          (0.0, -depth / 2.0, height / 2.0), (0.0, -1.0, 0.0))
        self.add_seat()

    @property
    def size(self) -> tuple[float, float, float]:
        """Housing ``(width, depth, height)`` in mm (tabs excluded)."""
        return (self._width, self._depth, self._height)

    def footprint(self) -> Footprint:
        tabs = 2 * self.SERIES[self.series]["tabs"]
        extra_y = 2.0 if self.SERIES[self.series]["drill"] == 0.0 else 0.0
        return Footprint(
            name=f"JST_{self.series}_{self.part_number}",
            pads=self._pads,
            courtyard=(self._width + tabs + 0.5, self._depth + extra_y + 0.5),
        )


def jst_pin_grid(series: str, positions: int) -> list[Pad]:
    """The through-hole / SMD contact row of a JST ``series`` header (pads
    centred on the origin) — handy for a cable-side model."""
    s = SERIES[series]
    return grid_pads(1, positions, s["pitch"], s["pitch"], drill=s["drill"])


__all__ = ["JSTConnector", "SERIES", "jst_pin_grid"]
