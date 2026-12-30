"""Automotive blade fuses (ISO 8820-3) and a multi-way blade fuse block.

* ``BladeFuse(size, rating)`` — a mini (ATM), regular (ATO / ATC) or maxi
  blade fuse: coloured body with its rating, two blades. ``blades``
  (``FuseBlades(size)``, at the blade tips, +Z down into the socket).
* ``FuseBlock(ways, size, ratings)`` — a vendor-neutral N-way blade fuse
  block (common feed stud, one 6.3 mm Faston output tab per way), the
  fuses plugged into its ``socket_<n>`` (``FuseSocket(size)``, +Z up).
  It is enclosure content: ``bottom`` seat, ``mount_<n>`` / ``mount_<n>_under``
  M4 holes in the end flanges, and a ``feature_fuse<n>`` ``PanelFeature`` over
  each fuse top so a lid gets a window to pull the fuse through.

``FuseSocket`` <-> ``FuseBlades`` is a rigid, face-to-face mate that refuses a
fuse of another size.

Sources: ISO 8820-3:2021 (blade fuse types C / E / F) and the Littelfuse
MINI / ATO / MAXI datasheets for the overall body sizes (mini 10.9 x 3.6 x
16.3 mm, regular 19.1 x 5.1 x 18.5 mm, maxi 29.2 x 8.5 x 34.3 mm overall
including the blades) and the colour code per rating.

Estimated: the split of the overall height between body and blades, the
blade widths, the fuse-block body (per-way pitch = fuse thickness + 6 mm,
14 mm end flanges with M4 holes, 22 mm body, the feed stud and output tab
positions). Real blocks (Blue Sea, Littelfuse, Bussmann) differ in detail;
check the chosen block's drawing before printing a tight case.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Dict, Optional, Sequence

from cadbuildr.foundation import Assembly, Part, make_anchor
from cadbuildr.foundation.interfaces import Interface, PlaneFace, ScrewHole, mate_rule
from cadbuildr.foundation.library import Num, OneOf, part

from ._shapes import box, cyl, hole
from .errors import FootprintError


class FuseSocket(Interface):
    """One way of a fuse holder: the socket mouth (+Z up, out of the holder)."""

    PARAMS = ("size",)
    ROLE = "female"


class FuseBlades(Interface):
    """The blade tips of a blade fuse (+Z down, into the socket)."""

    PARAMS = ("size",)
    ROLE = "male"


@mate_rule(FuseSocket, FuseBlades, joint="rigid", flip=True)
def fuse_in_socket(socket, blades, ctx):
    """A blade fuse plugged into a holder way of the same size."""
    ctx.require(
        str(socket.size) == str(blades.size),
        f"a {blades.size} blade fuse does not fit a {socket.size} socket",
    )
    return None


@dataclass(frozen=True)
class BladeSpec:
    """Overall body length (X), thickness (Y), height incl. blades (Z), the
    plastic body height, the blade width and the blade centre spacing."""

    length: float
    thickness: float
    height: float
    body_h: float
    blade_w: float
    blade_pitch: float
    iso_type: str
    ratings: tuple


BLADE_FUSES: Dict[str, BladeSpec] = {
    "mini": BladeSpec(10.9, 3.6, 16.3, 9.6, 2.8, 7.0, "F", (2, 3, 5, 7.5, 10, 15, 20, 25, 30)),
    "regular": BladeSpec(
        19.1, 5.1, 18.5, 11.6, 5.8, 12.4, "C", (1, 2, 3, 5, 7.5, 10, 15, 20, 25, 30, 35, 40)
    ),
    "maxi": BladeSpec(29.2, 8.5, 34.3, 23.0, 8.0, 19.0, "E", (20, 30, 40, 50, 60, 70, 80)),
}

#: ISO 8820-3 colour code by rating (A).
FUSE_COLOURS: Dict[float, str] = {
    1: "#111111",
    2: "#8c8c8c",
    3: "#7b3fa0",
    5: "#c8a46a",
    7.5: "#7a4a24",
    10: "#d22b2b",
    15: "#2f63c8",
    20: "#e8c81e",
    25: "#eeeeee",
    30: "#3a9a46",
    35: "#2c3e8f",
    40: "#e8892b",
    50: "#d22b2b",
    60: "#2f63c8",
    70: "#7a4a24",
    80: "#eeeeee",
}


def _spec(size: str) -> BladeSpec:
    if size not in BLADE_FUSES:
        raise FootprintError(f"Unknown blade fuse size {size!r}; pick {list(BLADE_FUSES)}")
    return BLADE_FUSES[size]


@part(
    category="Power/Fuses",
    name="Blade fuse",
    standard="ISO 8820-3 blade fuse (mini ATM / regular ATO / maxi)",
    configurations={
        "Regular 10 A": dict(size="regular", rating=10),
        "Mini 5 A": dict(size="mini", rating=5),
        "Maxi 40 A": dict(size="maxi", rating=40),
    },
)
class BladeFuse(Part):
    """An ISO 8820-3 blade fuse; blade tips on ``z = 0``, body above.

    Example::

        from cadbuildr.electronics.fuses import BladeFuse

        BladeFuse(size="regular", rating=10)

    Interfaces (default inputs, mm): ``blades`` FuseBlades at (0, 0, 0), facing
    -Z; ``top`` PlaneFace at (0, 0, 18.5), facing +Z.

    Args:
        size: ``mini`` (ATM, type F), ``regular`` (ATO / ATC, type C) or ``maxi`` (type E).
        rating: current rating in A (one of the size's ISO ratings).
    """

    SIZES: ClassVar[dict] = BLADE_FUSES

    def __init__(self, size: OneOf[list(BLADE_FUSES)] = "regular", rating: float = 10):
        super().__init__()
        s = _spec(size)
        rating = float(rating)
        if rating not in [float(r) for r in s.ratings]:
            raise FootprintError(
                f"no {rating:g} A {size} blade fuse; ISO 8820-3 ratings {list(s.ratings)}"
            )
        self.size, self.rating, self.spec = size, rating, s
        blade_h = s.height - s.body_h
        for sx in (-1.0, 1.0):
            box(self, sx * s.blade_pitch / 2.0, 0.0, s.blade_w, 0.64, 0.0, blade_h + 1.0)
        box(self, 0.0, 0.0, s.length, s.thickness, blade_h, s.height, r=0.6)
        self.paint(FUSE_COLOURS.get(rating, "#cccccc"))
        a = self.add_anchor(make_anchor("blades", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(FuseBlades(size=size), a)
        top = self.add_anchor(make_anchor("top", (0.0, 0.0, s.height)))
        self.add_interface(PlaneFace(name="top"), top)

    def bom_line(self) -> dict:
        return {
            "item": f"Blade fuse {self.size} {self.rating:g} A (ISO 8820-3 type {self.spec.iso_type})",
            "qty": 1,
            "category": "Power/Fuses",
        }


FUSE_BLOCK_WAYS = (2, 4, 6, 8, 10, 12)


class _FuseBlockBody(Part):
    """The moulded body of a ``FuseBlock`` (sockets, flanges, stud, tabs)."""

    def __init__(self, ways: int, size: str):
        super().__init__()
        s = _spec(size)
        self.pitch = pitch = s.thickness + 6.0
        self.flange = flange = 14.0
        self.depth = depth = s.length + 20.0
        self.height = h = 22.0
        span = ways * pitch
        self.length = L = span + 2 * flange
        # body + thinner end flanges
        box(self, 0.0, 0.0, span + 2.0, depth, 0.0, h, r=1.0)
        for sx in (-1.0, 1.0):
            box(self, sx * (L - flange) / 2.0, 0.0, flange, depth, 0.0, 6.0, r=1.0)
        self.paint("#2b2e33")
        sock_y = 3.0
        self.sockets = []
        for i in range(ways):
            x = -span / 2.0 + pitch * (i + 0.5)
            box(self, x, sock_y, s.thickness + 0.4, s.length + 0.6, h - 6.0, h + 0.01, cut=True)
            a = self.add_anchor(make_anchor(f"socket_{i + 1}", (x, sock_y, h)))
            self.add_interface(FuseSocket(size=size), a)
            self.sockets.append(a)
            # 6.3 mm Faston output tab on the -Y edge, standing up
            box(self, x, -depth / 2.0 + 3.0, 6.3, 0.8, h, h + 8.0)
        # common feed stud (M5) on the +X flange
        self.stud = (L / 2.0 - flange / 2.0, depth / 4.0)
        cyl(self, self.stud[0], self.stud[1], 5.0, 6.0, 22.0)
        # M4 mounting holes in the flanges
        self.holes = [(sx * (L / 2.0 - flange / 2.0), -depth / 4.0) for sx in (-1.0, 1.0)]
        for x, y in self.holes:
            hole(self, x, y, 4.5, 0.0, 6.0)
        a = self.add_anchor(make_anchor("bottom", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(PlaneFace(name="bottom"), a)
        for k, (x, y) in enumerate(self.holes, start=1):
            top = self.add_anchor(make_anchor(f"mount_{k}", (x, y, 6.0)))
            self.add_interface(ScrewHole(size="M4", depth=6.0), top, group="mount")
            under = self.add_anchor(make_anchor(f"mount_{k}_under", (x, y, 0.0), z_down=True))
            self.add_interface(ScrewHole(size="M4", depth=6.0), under, group="mount_under")


@part(
    category="Power/Fuses",
    name="Blade fuse block",
    standard="N-way ISO 8820-3 blade fuse block, common feed, 6.3 mm Faston outputs",
    configurations={
        "6-way regular": dict(ways=6, size="regular"),
        "4-way mini": dict(ways=4, size="mini"),
        "12-way regular": dict(ways=12, size="regular"),
    },
)
class FuseBlock(Assembly):
    """An N-way blade fuse block with its fuses plugged in.

    Interfaces (re-exported from the body): ``bottom`` (``PlaneFace``,
    -Z), ``mount_1`` / ``mount_2`` (M4, group ``mount``) and their
    ``_under`` twins (group ``mount_under``), ``socket_<n>`` (``FuseSocket``),
    ``feature_fuse<n>`` (``PanelFeature`` kind ``fuse`` over each fuse top,
    +Z up).

    Example::

        from cadbuildr.electronics.fuses import FuseBlock

        FuseBlock(ways=6, size="regular")

    Other interfaces (default inputs, mm): ``mount_<n>_under`` ScrewHole (n = 1
    to 2), facing -Z; ``feature_fuse1`` PanelFeature at (-27.75, 3, 34.5),
    facing +Z; ``feature_fuse2`` PanelFeature at (-16.65, 3, 34.5), facing +Z;
    ``feature_fuse3`` PanelFeature at (-5.55, 3, 34.5), facing +Z;
    ``feature_fuse4`` PanelFeature at (5.55, 3, 34.5), facing +Z;
    ``feature_fuse5`` PanelFeature at (16.65, 3, 34.5), facing +Z;
    ``feature_fuse6`` PanelFeature at (27.75, 3, 34.5), facing +Z.

    Args:
        ways: number of fused circuits.
        size: blade fuse size (``mini`` / ``regular`` / ``maxi``).
        ratings: per-way ratings in A (one value = all ways; 0 = empty way).
    """

    def __init__(
        self,
        ways: OneOf[list(FUSE_BLOCK_WAYS)] = 6,
        size: OneOf[list(BLADE_FUSES)] = "regular",
        ratings: Optional[Sequence[float]] = None,
    ):
        super().__init__()
        from .enclosures.interfaces import PanelFeature  # enclosures imports this module

        ways = int(ways)
        if ways < 1 or ways > 24:
            raise FootprintError(f"a fuse block has 1-24 ways, got {ways}")
        s = _spec(size)
        if ratings is None:
            ratings = [10 if size != "maxi" else 40]
        ratings = list(ratings)
        if len(ratings) == 1:
            ratings = ratings * ways
        if len(ratings) != ways:
            raise FootprintError(f"{len(ratings)} ratings for {ways} ways")
        self.name.value = f"FuseBlock{ways}"
        self.ways, self.size, self.ratings = ways, size, ratings
        body = self.body = _FuseBlockBody(ways, size)
        self.ground(body)
        self.fuses = []
        for node in body.interfaces:
            n = node.anchor.name.value
            grp = node.group.value if node.group is not None else None
            if n == "bottom" or grp in ("mount", "mount_under"):
                self.expose(node, n, group=grp)
        for i, r in enumerate(ratings, start=1):
            sock = body.interface(f"socket_{i}")
            self.expose(sock, f"socket_{i}", group="sockets")
            if r:
                fuse = BladeFuse(size=size, rating=r)
                self.connect(fuse.interface("blades"), sock, name=f"fuse_{i}")
                self.fuses.append(fuse)
            # the window a lid needs over this way (fuse body footprint)
            seat_depth = 6.0
            top_z = body.height - seat_depth + s.height
            sx = -ways * body.pitch / 2.0 + body.pitch * (i - 0.5)
            fa = body.add_anchor(
                make_anchor(f"feature_fuse{i}", (sx, 3.0, top_z), z_axis=(0.0, 0.0, 1.0), x_axis=(0.0, 1.0, 0.0))
            )
            body.add_interface(
                PanelFeature(kind="fuse", width=round(s.length + 1.0, 2), height=round(s.thickness + 3.0, 2)),
                fa,
                group="features",
            )
            self.expose(body.interface(f"feature_fuse{i}"), f"feature_fuse{i}", group="features")

    def bom(self) -> list:
        lines = [
            {
                "item": f"Blade fuse block, {self.ways}-way {self.size}, common feed, 6.3 mm Faston outputs",
                "qty": 1,
                "category": "Power/Fuses",
            }
        ]
        for f in self.fuses:
            lines.append(f.bom_line())
        return lines


__all__ = [
    "BLADE_FUSES",
    "BladeFuse",
    "BladeSpec",
    "FUSE_BLOCK_WAYS",
    "FUSE_COLOURS",
    "FuseBlades",
    "FuseBlock",
    "FuseSocket",
]
