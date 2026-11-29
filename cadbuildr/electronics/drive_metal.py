"""Pololu 25D / 37D metal gearmotors and their hardware (wave 2): L-brackets,
universal aluminum mounting hubs, scooter-wheel adapters, the Romi's mini
plastic gearmotor, and a joint-built motor + bracket + hub + wheel assembly.

Frames (mm, +Z up):

* gearmotors (:class:`Gearmotor25D`, :class:`Gearmotor37D`,
  :class:`MiniPlasticGearmotor`): gearbox face at ``y = 0``, output shaft
  along +Y; ``front`` (+Z into the motor) on the gearbox face, on the
  gearbox axis -- a bracket's ``motor`` anchor takes it; ``shaft``
  (``Shaft``) at the face and ``shaft_end`` (``ShaftEnd``) at the tip, on the
  output-shaft axis; ``mount_<n>`` (``ScrewHole`` M3, group ``mount``) on
  the gearbox face's tapped holes, +Y out;
* :class:`MetalGearmotorBracket`: base underside at ``z = 0``, the face
  plate's outer side at ``y = 0``, the base under the motor (-Y);
  ``motor`` (+Y) on the plate's inner side on the gearbox axis,
  ``mount_<n>`` (``ScrewHole`` M3, group ``mount``) on the base holes,
  ``base`` (``PlaneFace``) underneath;
* :class:`UniversalMountingHub` / :class:`ScooterWheelAdapter`: the wheel
  face at ``z = 0``, the body towards +Z (the motor); ``bore`` (``Bore``)
  at ``z = 0``, +Z into the part, takes the motor's ``shaft_end`` flush;
  ``flange`` (+Z out of the wheel face) takes a wheel's ``hub_mount``.

Sources (dimension drawings, Pololu):

* 25D gearmotors, https://www.pololu.com/category/115/25d-mm-gearmotors --
  /file/0J1634/25d-metal-gearmotor-dimension-diagram.pdf: gearbox 25.0 mm
  x L (L = 17 / 19 / 21 / 23 / 25 / 27 mm by ratio, table on the sheet),
  motor 24.4 mm x 30.8 mm, rear 4.2 mm (6.4 mm boss 1.5 mm), 4 mm D-shaft
  12.5 mm long with a 3.5 mm flat, 7.0 mm x 2.5 mm bushing, 2 x M3 8.5 mm
  above / below the shaft, 6 mm deep; with the 48 CPR encoder the end cap
  is 25.0 mm x 14.7 mm (sheet 2). Example: 20.4:1 = "25Dx50L"
  (https://www.pololu.com/product/3203), 99:1 with encoder = "25Dx69L"
  (/product/4847).
* 37D gearmotors, https://www.pololu.com/category/116/37d-mm-gearmotors --
  /file/0J1735/37d-metal-gearmotors-dimension-diagram.pdf: gearbox 36.8 mm
  x L (L = 20.0 / 21.5 / 24.0 / 26.5 mm by ratio), motor 34.8 mm x 30.7 mm,
  rear 5.0 mm (7.8 mm boss 1.6 mm), 6 mm D-shaft 22.0 mm long with a 5.4 mm
  flat, offset 7.0 mm from the gearbox axis, 12.0 mm x 6.0 mm bushing, 6 x
  M3 on a 31.0 mm circle, 3.0 mm deep; the 64 CPR encoder cap is 34.0 mm x
  15.4 mm (sheet 2). Example: 19:1 with encoder = "37Dx68L"
  (https://www.pololu.com/product/4751).
* 25D bracket pair, https://www.pololu.com/product/2676 --
  /file/0J825/2676-bracket-dimensions.pdf: 2 mm aluminum, 25 mm plate
  with an R12.5 top, axis 14.5 mm up, 7.5 mm centre hole and 4 x 3.3 mm
  holes on 17 mm; base 52 x 21.7 mm with 7 x 3.3 mm holes on 6.35 mm (the
  last 7.6 mm from the end) and 12 x R1.7 edge notches from 9.5 mm.
* 37D L-bracket pair, https://www.pololu.com/product/1084 --
  /file/0J764/1084-bracket-dimensions.pdf: 2 mm aluminum, 37.6 mm plate,
  axis 20.8 mm up, 6 x 3.3 mm holes on 31 mm, a 13.2 mm slot with 14 mm
  between its centres for the offset shaft; base 49.2 x 37.6 mm with 14 x
  3.2 mm holes, two rows 31.2 mm apart, 6.4 mm pitch, the last 4.7 mm from
  the end.
* universal aluminum mounting hubs, M3 (https://www.pololu.com/product/1997,
  /1998, /1999) and #4-40 (/product/1081, /1203, /1083) -- drawings
  /file/0J663/, /0J665/, /0J667/: 4 / 5 mm bore: 19 mm x 5 mm, 4 tapped
  holes on a 12.7 mm circle, one radial set screw; 6 mm bore: 25.4 mm x
  5 mm flange with a 12 mm x 4.2 mm boss, 6 tapped holes on 19 mm
  (R9.5), two set screws.
* scooter wheel adapters, https://www.pololu.com/product/2672 (4 mm) and
  /2674 (6 mm) -- /file/0J776/, /0J774/: 22.0 mm x 6.5 mm and 18 mm x
  5.5 mm sections (12 mm overall), 2 x M4 set screws 3.25 mm from each
  end, 3 x M3 on R6.2 at 120 deg; washer 21.9 x 3 mm.
* mini plastic gearmotor (Romi), https://www.pololu.com/product/1520 --
  /file/0J1204/mini-plastic-gearmotor-hp-offset-extended-shaft-dimension-diagram.pdf:
  gearbox 20.0 x 13.8 x 36.5 mm with an R10 top on the 3 mm D output
  shaft (9.7 mm long), motor 27.3 mm deep overall, its axis 11.5 mm up,
  1.5 mm back shaft 5.3 mm long.

Estimated: the D-flat length (from the bushing to the tip), the encoder
end caps as plain cylinders (no leads / connector), the gearbox's
cosmetic grooves (not modelled), the tapped holes drawn at their tap-drill
size (2.5 mm M3, 2.26 mm #4-40), the scooter adapter's set-screw angle, the
mini plastic gearmotor's motor body (20 x 15.4 mm) and terminal tabs.
"""

from __future__ import annotations

import math
from typing import ClassVar

from cadbuildr.foundation import (
    Assembly,
    Circle,
    CompactPolygon,
    Connection,
    Extrusion,
    Part,
    Point,
    RectangleRounded,
    RigidJoint,
    Sketch,
    make_anchor,
)
from cadbuildr.foundation.interfaces import Bore, PlaneFace, ScrewHole, Shaft, ShaftEnd
from cadbuildr.foundation.library import OneOf, assembly, part

from ._solids import add_box, add_box_y, add_cylinder_y, add_cylinder_z, add_obround_y
from .boards.pololu_sensors import ENCODER_MODELS, EncoderMagnetDisc, MicroGearmotorEncoder
from .drive import GEARMOTOR_RATIOS, STEEL, MicroMetalGearmotor, PololuWheel
from .errors import ElectronicsError

ALUMINUM = "#c9ccd1"
CAN_GREY = "#7d7f83"
BLACK = "#1b1b1b"

# gear ratio -> gearbox length L (mm), from the drawings' tables
RATIOS_25D: dict[str, float] = {
    "4.4:1": 17.0, "9.7:1": 17.0, "20.4:1": 19.0, "34:1": 21.0, "47:1": 21.0,
    "75:1": 23.0, "99:1": 23.0, "172:1": 25.0, "227:1": 25.0, "378:1": 27.0, "499:1": 27.0,
}
RATIOS_37D: dict[str, float] = {
    "6.3:1": 20.0, "10:1": 20.0, "19:1": 21.5, "30:1": 21.5, "50:1": 24.0, "70:1": 24.0,
    "100:1": 26.5, "131:1": 26.5, "150:1": 26.5,
}


def _cyl_x(part: Part, r: float, x0: float, x1: float, cy: float = 0.0, cz: float = 0.0,
           cut: bool = False) -> None:
    """Cylinder along X from ``x0`` to ``x1`` (a radial set-screw hole)."""
    sk = Sketch(part.yz())
    part.add_operation(Extrusion(Circle(Point(sk, cy, cz), r), x0, x1, cut=cut))


def _profile_y(part: Part, verts: list, y0: float, y1: float, cut: bool = False) -> None:
    """Extrude an XZ profile (``(x, z[, bulge])`` vertices, true arcs) from
    ``y0`` to ``y1``."""
    sk = Sketch(part.xz())
    shape = CompactPolygon.from_points(sk, [tuple(float(c) for c in v) for v in verts])
    part.add_operation(Extrusion(shape, -y1, -y0, cut=cut))


def _d_flat_y(part: Part, d: float, flat: float, y0: float, y1: float, cx: float, cz: float):
    """Cut a D-flat (leaving ``flat`` across) on a shaft along Y."""
    cut = d - flat
    add_box_y(part, d + 0.4, cut + 0.2, y0, y1 + 0.01, cx=cx,
              cz=cz + d / 2.0 - cut / 2.0 + 0.1, cut=True)


class _MetalGearmotor(Part):
    """Shared body of the round 25D / 37D gearmotors (see the subclasses)."""

    RATIOS: ClassVar[dict] = {}
    GEARBOX_D: ClassVar[float]
    CAN_D: ClassVar[float]
    CAN_L: ClassVar[float]
    REAR_L: ClassVar[float]
    BOSS: ClassVar[tuple[float, float]]
    SHAFT_D: ClassVar[float]
    SHAFT_L: ClassVar[float]
    FLAT: ClassVar[float]
    BUSHING: ClassVar[tuple[float, float]]
    SHAFT_OFFSET: ClassVar[float]
    HOLES: ClassVar[list[tuple[float, float]]]  # (x, z) on the face
    HOLE_DEPTH: ClassVar[float]
    ENCODER: ClassVar[tuple[float, float]]  # end cap (d, length)
    SIZE: ClassVar[str]

    def __init__(self, ratio: str, encoder: bool = False):
        super().__init__()
        if ratio not in self.RATIOS:
            raise ElectronicsError(
                f"Unknown {self.SIZE} gear ratio {ratio!r}; pick {list(self.RATIOS)}"
            )
        self.ratio, self.encoder = ratio, bool(encoder)
        L = self.RATIOS[ratio]
        self.gearbox_length = L
        sz = self.SHAFT_OFFSET
        # gearbox, motor can, rear boss / encoder cap
        add_cylinder_y(self, self.GEARBOX_D / 2.0, -L, 0.0)
        for x, z in self.HOLES:
            add_cylinder_y(self, 1.25, -self.HOLE_DEPTH, 0.01, cx=x, cz=z, cut=True)
        y_can = -L - self.CAN_L
        add_cylinder_y(self, self.CAN_D / 2.0, y_can, -L)
        if self.encoder:
            ed, el = self.ENCODER
            add_cylinder_y(self, ed / 2.0, y_can - el, y_can)
        else:
            bd, bl = self.BOSS
            add_cylinder_y(self, bd / 2.0, y_can - bl, y_can)
            for sx in (-1, 1):  # terminal tabs out to the drawing's rear length
                add_box_y(self, 2.0, 0.4, y_can - self.REAR_L, y_can,
                          cx=sx * self.CAN_D * 0.3, cz=0.0)
        # bushing + D-shaft on the output axis
        bd, bl = self.BUSHING
        add_cylinder_y(self, bd / 2.0, 0.0, bl, cz=sz)
        add_cylinder_y(self, self.SHAFT_D / 2.0, 0.0, self.SHAFT_L, cz=sz)
        _d_flat_y(self, self.SHAFT_D, self.FLAT, bl, self.SHAFT_L, 0.0, sz)
        self.paint(STEEL)

        self.add_anchor(make_anchor("front", (0.0, 0.0, 0.0), z_axis=(0, -1, 0),
                                    x_axis=(1, 0, 0)))
        shaft = self.add_anchor(make_anchor("shaft", (0.0, 0.0, sz), z_axis=(0, 1, 0)))
        self.add_interface(Shaft(d=self.SHAFT_D), shaft)
        tip = self.add_anchor(make_anchor("shaft_end", (0.0, self.SHAFT_L, sz),
                                          z_axis=(0, 1, 0)))
        self.add_interface(ShaftEnd(d=self.SHAFT_D), tip)
        for i, (x, z) in enumerate(self.HOLES, start=1):
            at = self.add_anchor(make_anchor(f"mount_{i}", (x, 0.0, z), z_axis=(0, 1, 0)))
            self.add_interface(ScrewHole(size="M3", depth=self.HOLE_DEPTH), at, group="mount")
        rear_y = y_can - (self.ENCODER[1] if self.encoder else self.BOSS[1])
        self.add_anchor(make_anchor("rear", (0.0, rear_y, 0.0), z_axis=(0, -1, 0)))

    @property
    def length(self) -> float:
        """Gearbox face to the back of the motor (the ``L`` of the product
        name ``<size>x<L>L``; the encoder cap included)."""
        tail = self.ENCODER[1] if self.encoder else 0.0
        return self.gearbox_length + self.CAN_L + tail


@part(
    category="Pololu/Gearmotors",
    name="25D metal gearmotor",
    standard="Pololu 25D mm metal gearmotor, 4 mm D-shaft, optional 48 CPR encoder",
    configurations={
        "20.4:1": dict(ratio="20.4:1"),
        "99:1 with encoder": dict(ratio="99:1", encoder=True),
        "499:1": dict(ratio="499:1"),
    },
)
class Gearmotor25D(_MetalGearmotor):
    """Pololu 25D mm metal gearmotor (drawing: module docstring); the
    output shaft is on the gearbox axis.

    Args:
        ratio: gear ratio (sets the gearbox length L).
        encoder: the 48 CPR encoder version (14.7 mm end cap).
    """

    SIZE = "25D"
    RATIOS = RATIOS_25D
    GEARBOX_D, CAN_D, CAN_L, REAR_L = 25.0, 24.4, 30.8, 4.2
    BOSS = (6.4, 1.5)
    SHAFT_D, SHAFT_L, FLAT = 4.0, 12.5, 3.5
    BUSHING = (7.0, 2.5)
    SHAFT_OFFSET = 0.0
    HOLES = [(0.0, 8.5), (0.0, -8.5)]
    HOLE_DEPTH = 6.0
    ENCODER = (25.0, 14.7)

    def __init__(self, ratio: OneOf[RATIOS_25D] = "20.4:1", encoder: bool = False):
        super().__init__(ratio, encoder)


@part(
    category="Pololu/Gearmotors",
    name="37D metal gearmotor",
    standard="Pololu 37D mm metal gearmotor, 6 mm D-shaft offset 7 mm, optional 64 CPR encoder",
    configurations={
        "19:1": dict(ratio="19:1"),
        "50:1 with encoder": dict(ratio="50:1", encoder=True),
        "150:1": dict(ratio="150:1"),
    },
)
class Gearmotor37D(_MetalGearmotor):
    """Pololu 37D mm metal gearmotor (drawing: module docstring); the
    output shaft sits 7.0 mm above the gearbox axis (+Z), the six M3 holes
    at 0, 60 .. 300 deg on the 31 mm circle.

    Args:
        ratio: gear ratio (sets the gearbox length L).
        encoder: the 64 CPR encoder version (15.4 mm end cap).
    """

    SIZE = "37D"
    RATIOS = RATIOS_37D
    GEARBOX_D, CAN_D, CAN_L, REAR_L = 36.8, 34.8, 30.7, 5.0
    BOSS = (7.8, 1.6)
    SHAFT_D, SHAFT_L, FLAT = 6.0, 22.0, 5.4
    BUSHING = (12.0, 6.0)
    SHAFT_OFFSET = 7.0
    HOLES = [(15.5 * math.cos(math.radians(a)), 15.5 * math.sin(math.radians(a)))
             for a in range(0, 360, 60)]
    HOLE_DEPTH = 3.0
    ENCODER = (34.0, 15.4)

    def __init__(self, ratio: OneOf[RATIOS_37D] = "19:1", encoder: bool = False):
        super().__init__(ratio, encoder)


BRACKETS: dict[str, dict] = {
    "25D": dict(t=2.0, plate_w=25.0, axis=14.5, base_l=52.0, base_w=21.7,
                centre=("hole", 7.5), face_holes=(17.0 / 2.0, [0, 90, 180, 270], 3.3),
                base_holes=dict(xs=[0.0], first=7.6, n=7, pitch=6.35, d=3.3),
                notches=dict(first=9.5, n=6, pitch=6.35, r=1.7)),
    "37D": dict(t=2.0, plate_w=37.6, axis=20.8, base_l=49.2, base_w=37.6,
                centre=("slot", 13.2, 14.0), face_holes=(31.0 / 2.0, list(range(0, 360, 60)), 3.3),
                base_holes=dict(xs=[-15.6, 15.6], first=4.7, n=7, pitch=6.4, d=3.2),
                notches=None),
}


@part(
    category="Pololu/Gearmotors",
    name="25D / 37D gearmotor L-bracket",
    standard="Pololu #2676 (25D) / #1084 (37D) stamped aluminum L-bracket, M3 / #4 screws",
    configurations={"25D": dict(size="25D"), "37D": dict(size="37D")},
)
class MetalGearmotorBracket(Part):
    """One bracket of Pololu's 25D / 37D gearmotor bracket pair (drawings:
    module docstring).

    Args:
        size: ``25D`` or ``37D``.
    """

    SIZES: ClassVar[dict] = BRACKETS

    def __init__(self, size: OneOf[BRACKETS] = "25D"):
        super().__init__()
        if size not in self.SIZES:
            raise ElectronicsError(f"Unknown bracket size {size!r}; pick {list(self.SIZES)}")
        b = self.SIZES[size]
        self.size = size
        t, pw, ax = b["t"], b["plate_w"], b["axis"]
        r = pw / 2.0
        self.axis_height = ax
        # face plate: rectangle up to the axis, R = w/2 arc over the top
        _profile_y(self, [(-r, 0.0), (r, 0.0), (r, ax, 1.0), (-r, ax)], -t, 0.0)
        kind = b["centre"]
        if kind[0] == "hole":
            add_cylinder_y(self, kind[1] / 2.0, -t - 0.1, 0.1, cz=ax, cut=True)
        else:  # vertical obround slot for the offset shaft (centres 14 mm apart)
            w_s, c_s = kind[1], kind[2]
            sk = Sketch(self.xz())
            slot = RectangleRounded(Point(sk, 0.0, ax), w_s, w_s + c_s, w_s / 2.0 * 0.999)
            self.add_operation(Extrusion(slot, -0.1, t + 0.1, cut=True))
        pcd_r, angles, hd = b["face_holes"]
        for a in angles:
            x, z = pcd_r * math.cos(math.radians(a)), ax + pcd_r * math.sin(math.radians(a))
            add_cylinder_y(self, hd / 2.0, -t - 0.1, 0.1, cx=x, cz=z, cut=True)
        # base under the motor
        bl, bw = b["base_l"], b["base_w"]
        add_box(self, bw, bl, t, cy=-bl / 2.0, z0=0.0)
        bh = b["base_holes"]
        ys = [-(bl - bh["first"]) + k * bh["pitch"] for k in range(bh["n"])]
        for x in bh["xs"]:
            for y in ys:
                add_cylinder_z(self, bh["d"] / 2.0, t + 0.2, cx=x, cy=y, z0=-0.1, cut=True)
        if b["notches"]:
            n = b["notches"]
            for k in range(n["n"]):
                y = -(n["first"] + k * n["pitch"])
                for sx in (-1, 1):
                    add_cylinder_z(self, n["r"], t + 0.2, cx=sx * bw / 2.0, cy=y, z0=-0.1,
                                   cut=True)
        self.paint(ALUMINUM)
        i = 0
        for x in bh["xs"]:
            for y in ys:
                i += 1
                at = self.add_anchor(make_anchor(f"mount_{i}", (x, y, t)))
                self.add_interface(ScrewHole(size="M3", depth=t), at, group="mount")
        base = self.add_anchor(make_anchor("base", (0.0, -bl / 2.0, 0.0), z_down=True))
        self.add_interface(PlaneFace(name="base"), base)
        self.add_anchor(make_anchor("motor", (0.0, -t, ax), z_axis=(0, 1, 0), x_axis=(1, 0, 0)))


HUBS: dict[int, dict] = {
    4: dict(d=19.0, t=5.0, boss=None, pcd=12.7, n=4, set_screws=1),
    5: dict(d=19.0, t=5.0, boss=None, pcd=12.7, n=4, set_screws=1),
    6: dict(d=25.4, t=5.0, boss=(12.0, 4.2), pcd=19.0, n=6, set_screws=2),
}
HUB_THREADS: dict[str, float] = {"M3": 2.5, "#4-40": 2.26}  # tap drill


@part(
    category="Pololu/Hubs",
    name="Universal aluminum mounting hub",
    standard="Pololu universal aluminum mounting hub, 4 / 5 / 6 mm bore, M3 or #4-40 holes",
    configurations={
        "4 mm, M3 (#1997)": dict(shaft=4, thread="M3"),
        "5 mm, M3 (#1998)": dict(shaft=5, thread="M3"),
        "6 mm, M3 (#1999)": dict(shaft=6, thread="M3"),
        "6 mm, #4-40 (#1083)": dict(shaft=6, thread="#4-40"),
    },
)
class UniversalMountingHub(Part):
    """Pololu universal aluminum mounting hub (drawings: module docstring):
    ``bore`` takes a motor's ``shaft_end`` (shaft tip flush with the wheel
    face), ``flange`` takes a wheel's ``hub_mount``, ``mount_<n>``
    (``ScrewHole``, group ``mount``) are the tapped holes, +Z out of the
    wheel face.

    Args:
        shaft: bore diameter (mm).
        thread: thread of the mounting / set-screw holes.
    """

    SHAFTS: ClassVar[dict] = HUBS

    def __init__(self, shaft: OneOf[[4, 5, 6]] = 4, thread: OneOf[HUB_THREADS] = "M3"):
        super().__init__()
        shaft = int(shaft)
        if shaft not in self.SHAFTS:
            raise ElectronicsError(f"No Pololu hub for a {shaft} mm shaft; pick {list(HUBS)}")
        if thread not in HUB_THREADS:
            raise ElectronicsError(f"Unknown hub thread {thread!r}; pick {list(HUB_THREADS)}")
        h = self.SHAFTS[shaft]
        self.shaft, self.thread = shaft, thread
        self.pcd, self.holes = h["pcd"], h["n"]
        tap = HUB_THREADS[thread]
        add_cylinder_z(self, h["d"] / 2.0, h["t"], z0=0.0)
        top = h["t"]
        if h["boss"]:
            bd, bh = h["boss"]
            add_cylinder_z(self, bd / 2.0, bh, z0=h["t"])
            top = h["t"] + bh
        self.thickness = top
        add_cylinder_z(self, shaft / 2.0, top + 0.2, z0=-0.1, cut=True)
        angles = [k * 360.0 / h["n"] for k in range(h["n"])]
        for a in angles:
            x = h["pcd"] / 2.0 * math.cos(math.radians(a))
            y = h["pcd"] / 2.0 * math.sin(math.radians(a))
            add_cylinder_z(self, tap / 2.0, h["t"] + 0.2, cx=x, cy=y, z0=-0.1, cut=True)
        # radial set screw(s): mid-flange on the 4 / 5 mm hubs, mid-boss on 6 mm
        zs = (h["t"] + h["boss"][1] / 2.0) if h["boss"] else h["t"] / 2.0
        outer = (h["boss"][0] if h["boss"] else h["d"]) / 2.0
        _cyl_x(self, tap / 2.0, 0.0, outer + 0.5, cz=zs, cut=True)
        if h["set_screws"] > 1:
            sk = Sketch(self.xz())
            self.add_operation(Extrusion(Circle(Point(sk, 0.0, zs), tap / 2.0),
                                         0.0, outer + 0.5, cut=True))
        self.paint(ALUMINUM)
        bore = self.add_anchor(make_anchor("bore", (0.0, 0.0, 0.0)))
        self.add_interface(Bore(d=float(shaft), fit="set-screw"), bore)
        self.add_anchor(make_anchor("flange", (0.0, 0.0, 0.0), z_down=True))
        for i, a in enumerate(angles, start=1):
            x = h["pcd"] / 2.0 * math.cos(math.radians(a))
            y = h["pcd"] / 2.0 * math.sin(math.radians(a))
            at = self.add_anchor(make_anchor(f"mount_{i}", (x, y, 0.0), z_down=True))
            self.add_interface(ScrewHole(size=thread, depth=h["t"]), at, group="mount")


ADAPTERS: dict[int, str] = {4: "https://www.pololu.com/product/2672",
                            6: "https://www.pololu.com/product/2674"}


@part(
    category="Pololu/Hubs",
    name="Aluminum scooter wheel adapter",
    standard="Pololu #2672 (4 mm) / #2674 (6 mm) scooter wheel adapter",
    configurations={"4 mm (25D)": dict(shaft=4), "6 mm (37D)": dict(shaft=6)},
)
class ScooterWheelAdapter(Part):
    """Pololu aluminum scooter wheel adapter: the shaft coupling between a
    25D (4 mm) / 37D (6 mm) gearmotor and a 22 mm-bore scooter / skate
    wheel, clamped by its washer and 3 x M3 screws. ``bore`` (+Z in) at the
    clamp face (``z = 0``) takes the motor's ``shaft_end``; ``clamp`` is the
    face the washer lands on (+Z out).

    Args:
        shaft: bore diameter (mm).
    """

    SHAFTS: ClassVar[dict] = ADAPTERS

    def __init__(self, shaft: OneOf[[4, 6]] = 4):
        super().__init__()
        shaft = int(shaft)
        if shaft not in self.SHAFTS:
            raise ElectronicsError(f"No scooter adapter for a {shaft} mm shaft; pick 4 or 6")
        self.shaft = shaft
        add_cylinder_z(self, 9.0, 5.5, z0=0.0)  # 18 mm section, wheel side
        add_cylinder_z(self, 11.0, 6.5, z0=5.5)  # 22 mm section
        self.length = 12.0
        add_cylinder_z(self, shaft / 2.0, 12.2, z0=-0.1, cut=True)
        for k in range(3):
            a = math.radians(90.0 + 120.0 * k)
            add_cylinder_z(self, 1.25, 5.0, cx=6.2 * math.cos(a), cy=6.2 * math.sin(a),
                           z0=-0.1, cut=True)
        for z in (3.25, 12.0 - 3.25):
            _cyl_x(self, 1.65, 0.0, 11.5, cz=z, cut=True)  # M4 tap drill 3.3
        self.paint(ALUMINUM)
        bore = self.add_anchor(make_anchor("bore", (0.0, 0.0, 0.0)))
        self.add_interface(Bore(d=float(shaft), fit="set-screw"), bore)
        self.add_anchor(make_anchor("clamp", (0.0, 0.0, 0.0), z_down=True))


@part(
    category="Pololu/Gearmotors",
    name="Mini plastic gearmotor (offset output)",
    standard="Pololu #1520 120:1 mini plastic gearmotor HP, offset 3 mm D-shaft, extended back shaft",
)
class MiniPlasticGearmotor(Part):
    """Pololu 120:1 mini plastic gearmotor (the Romi's drive motor; drawing:
    module docstring): output shaft along +Y on the frame's Z = 0 axis,
    the gearbox's R10 top centred on it, the motor behind and below.
    ``shaft`` / ``shaft_end`` (d = 3), ``front`` on the output axis.
    """

    def __init__(self):
        super().__init__()
        gw, gt, gh = 20.0, 13.8, 36.5
        top_r = 10.0
        zb = top_r - gh  # gearbox bottom (-26.5)
        self.bottom_z = zb
        _profile_y(self, [(-gw / 2.0, zb), (gw / 2.0, zb), (gw / 2.0, 0.0, 1.0),
                          (-gw / 2.0, 0.0)], -gt, 0.0)
        zm = zb + 11.5
        add_obround_y(self, 20.0, 15.4, -27.3, -gt, cz=zm)
        add_cylinder_y(self, 0.75, -27.3 - 5.3, -27.3, cz=zm)
        add_cylinder_y(self, 1.5, 0.0, 9.7)
        _d_flat_y(self, 3.0, 2.5, 1.0, 9.7, 0.0, 0.0)
        self.paint(BLACK)
        self.add_anchor(make_anchor("front", (0.0, 0.0, 0.0), z_axis=(0, -1, 0),
                                    x_axis=(1, 0, 0)))
        shaft = self.add_anchor(make_anchor("shaft", (0.0, 0.0, 0.0), z_axis=(0, 1, 0)))
        self.add_interface(Shaft(d=3.0), shaft)
        tip = self.add_anchor(make_anchor("shaft_end", (0.0, 9.7, 0.0), z_axis=(0, 1, 0)))
        self.add_interface(ShaftEnd(d=3.0), tip)


# wheel hub-hole pattern (``PololuWheel.HUB_HOLES``) a hub must match
_HUB_FOR_MOTOR = {"25D": 4, "37D": 6}
_MOTORS = {"25D": Gearmotor25D, "37D": Gearmotor37D}


@assembly(
    category="Pololu/Gearmotors",
    name="Metal gearmotor with bracket, hub and wheel",
    standard="Pololu 25D / 37D gearmotor + L-bracket + universal hub + 60..90 mm wheel",
    configurations={
        "25D 20.4:1 + 70x8 wheel": dict(motor="25D", ratio="20.4:1", wheel="70x8"),
        "37D 30:1 + 90x10 wheel, encoder": dict(motor="37D", ratio="30:1", wheel="90x10",
                                                encoder=True),
    },
)
class MetalGearmotorWheel(Assembly):
    """A 25D / 37D gearmotor in its L-bracket with a universal mounting hub
    and a Pololu wheel, placed by joints only: the bracket is grounded, the
    motor's ``front`` sits on the bracket's ``motor``, the hub's ``bore`` on
    the motor's ``shaft_end``, the wheel's ``hub_mount`` on the hub's
    ``flange``. The wheel's hub-hole pattern must match the hub (60 / 70 mm
    wheels: 4 / 5 mm hub, 12.7 mm; 80 / 90 mm: 6 mm hub, 19 mm).

    Args:
        motor: ``25D`` or ``37D``.
        ratio: gear ratio of that motor.
        wheel: wheel size (``60x8``, ``70x8``, ``80x10``, ``90x10``).
        encoder: the encoder version of the motor.
    """

    def __init__(self, motor: OneOf[["25D", "37D"]] = "25D", ratio: str = "20.4:1",
                 wheel: OneOf[["60x8", "70x8", "80x10", "90x10"]] = "70x8",
                 encoder: bool = False):
        super().__init__()
        if motor not in _MOTORS:
            raise ElectronicsError(f"Unknown gearmotor {motor!r}; pick {list(_MOTORS)}")
        self.motor = _MOTORS[motor](ratio, encoder)
        self.bracket = MetalGearmotorBracket(motor)
        self.hub = UniversalMountingHub(_HUB_FOR_MOTOR[motor])
        self.wheel = PololuWheel(wheel)
        pattern = PololuWheel.HUB_HOLES.get(wheel)
        if pattern is None or abs(pattern[1] - self.hub.pcd) > 0.2:
            fits = [k for k, v in PololuWheel.HUB_HOLES.items()
                    if abs(v[1] - self.hub.pcd) <= 0.2]
            raise ElectronicsError(
                f"the {wheel} wheel's hub holes do not match the {self.hub.shaft} mm hub "
                f"({self.hub.pcd} mm circle); use {fits}"
            )
        self.ground(self.bracket)
        self.add_connection(Connection(
            name="motor-in-bracket",
            joint=RigidJoint(parent_anchor=self.bracket.anchor("motor"),
                             child_anchor=self.motor.anchor("front")),
        ))
        self.connect(self.hub.interface("bore"), self.motor.interface("shaft_end"),
                     name="hub-on-shaft")
        self.add_connection(Connection(
            name="wheel-on-hub",
            joint=RigidJoint(parent_anchor=self.hub.anchor("flange"),
                             child_anchor=self.wheel.anchor("hub_mount")),
        ))


__all__ = [
    "Gearmotor25D",
    "Gearmotor37D",
    "MetalGearmotorBracket",
    "UniversalMountingHub",
    "ScooterWheelAdapter",
    "MiniPlasticGearmotor",
    "MetalGearmotorWheel",
    "RATIOS_25D",
    "RATIOS_37D",
    "BRACKETS",
    "HUBS",
]


@assembly(
    category="Pololu/Gearmotors",
    name="Micro metal gearmotor with magnetic encoder",
    standard="Pololu micro metal gearmotor (extended back shaft) + magnetic encoder kit #3081 / #4760",
    configurations={"100:1, 2 mm pins": dict(ratio="100:1", connector="pins"),
                    "30:1, JST SH": dict(ratio="30:1", connector="jst")},
)
class MicroGearmotorWithEncoder(Assembly):
    """A micro metal gearmotor (extended back shaft) with Pololu's magnetic
    encoder kit, by joints: the motor is grounded, the encoder board's
    ``motor_face`` sits on the motor's ``rear`` boss (arc edge towards the
    chassis, signal pins up, so the board clears the mounting plane), the
    magnetic disc's ``bore`` on the ``back_shaft_end``.

    Args:
        ratio: gear ratio.
        connector: ``pins`` (#3081) or ``jst`` (#4760).
    """

    def __init__(self, ratio: OneOf[GEARMOTOR_RATIOS] = "100:1",
                 connector: OneOf[ENCODER_MODELS] = "pins"):
        super().__init__()
        self.motor = MicroMetalGearmotor(ratio, back_shaft=True)
        self.encoder = MicroGearmotorEncoder(connector)
        self.disc = EncoderMagnetDisc()
        self.ground(self.motor)
        self.add_connection(Connection(
            name="encoder-on-motor",
            joint=RigidJoint(parent_anchor=self.motor.anchor("rear"),
                             child_anchor=self.encoder.anchor("motor_face")),
        ))
        self.connect(self.disc.interface("bore"), self.motor.interface("back_shaft_end"),
                     name="disc-on-back-shaft")


__all__ += ["MicroGearmotorWithEncoder"]
