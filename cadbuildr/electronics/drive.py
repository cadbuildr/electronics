"""Small-robot drive parts from Pololu: micro metal gearmotors, their
mounting brackets, wheels for 3 mm D-shafts and ball casters.

Frames (+Z up, the chassis plane at ``z = 0`` unless noted):

* :class:`MicroMetalGearmotor` lies on the chassis, output shaft along +Y;
  ``shaft`` (``Shaft``, d = 3) at the gearbox face, ``shaft_end``
  (``ShaftEnd``) at the tip, ``base`` (``PlaneFace``) underneath;
* :class:`GearmotorBracket` straddles the gearbox; ``mount_1`` /
  ``mount_2`` are ``ScrewHole`` (M2 / #2) through its feet, ``base`` its
  underside, ``motor`` the gearbox-face anchor a motor's ``front`` sits on;
* :class:`PololuWheel` axis along +Z; ``bore`` (``Bore``, d = 3) at the hub
  face takes a ``ShaftEnd``;
* :class:`BallCaster` hangs under the chassis: ``top`` (``PlaneFace``) at
  ``z = 0``, the ball below, ``mount_1`` / ``mount_2`` ``ScrewHole``s.

:class:`GearmotorWheel` assembles motor, bracket and wheel with joints only.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation import (
    Assembly,
    Connection,
    Part,
    RigidJoint,
    Sketch,
    anchor_plane,
    make_anchor,
)
from cadbuildr.foundation.gen.models import Sphere
from cadbuildr.foundation.interfaces import Bore, PlaneFace, ScrewHole, Shaft, ShaftEnd
from cadbuildr.foundation.library import OneOf, assembly, part

from ._solids import (
    add_box,
    add_box_y,
    add_cylinder_y,
    add_cylinder_z,
    add_obround_y,
    add_revolved_z,
)
from .constants import COLORS
from .errors import ElectronicsError

STEEL = "#9aa0a6"
GEARBOX_BRASS = "#c8a050"
BLACK = "#1b1b1b"

# Pololu micro metal gearmotor ratios (rounded labels of the catalogue).
GEARMOTOR_RATIOS: list[str] = [
    "5:1", "10:1", "15:1", "30:1", "50:1", "75:1", "100:1",
    "150:1", "210:1", "250:1", "298:1", "380:1", "1000:1",
]


@part(
    category="Pololu/Gearmotors",
    name="Micro metal gearmotor",
    standard="Pololu micro metal gearmotor, 10 x 12 mm, 3 mm D-shaft",
    configurations={
        "50:1": dict(ratio="50:1"),
        "100:1": dict(ratio="100:1"),
        "1000:1": dict(ratio="1000:1"),
        "100:1 extended back shaft": dict(ratio="100:1", back_shaft=True),
    },
)
class MicroMetalGearmotor(Part):
    """Pololu micro metal gearmotor (no encoder).

    From the Pololu dimension drawing "Micro Metal Gearmotors with precious
    metal brushes (LP, MP and HP), NO encoder"
    (https://www.pololu.com/file/0J949/micro-metal-gearmotors-dimensions.pdf):
    12.0 x 10.0 mm gearbox section, gearbox length L = 9 mm (12.5 mm for
    1000:1), 15 mm motor can, 3.0 mm D-shaft 10 mm long with the flat at
    2.5 mm, a 4.0 mm x 0.7 mm bushing, the 5 mm x 1.2 mm rear boss, two
    1.5 mm terminals 7 mm apart, two M1.6 holes 4.5 mm either side of the
    shaft on the gearbox face; the optional extended back shaft is 1 mm x
    4.5 mm (Pololu product page, https://www.pololu.com/product/3065).

    Estimated: the can section (an obround of 12 x 10 mm), the terminal tab
    length (2.5 mm), the M1.6 holes 2.5 mm deep.

    Example::

        from cadbuildr.electronics import MicroMetalGearmotor

        MicroMetalGearmotor(ratio="50:1")

    Other interfaces (default inputs, mm): ``shaft_end`` ShaftEnd at (0, 10,
    5), facing +Y; ``base`` PlaneFace at (0, -4.5, 0), facing -Z.

    Args:
        ratio: gear ratio (sets the gearbox length).
        back_shaft: extended rear motor shaft (for an encoder disc).
    """

    RATIOS: ClassVar[list] = GEARMOTOR_RATIOS
    W: ClassVar[float] = 12.0
    H: ClassVar[float] = 10.0
    CAN_L: ClassVar[float] = 15.0
    SHAFT_D: ClassVar[float] = 3.0
    SHAFT_L: ClassVar[float] = 10.0
    D_FLAT: ClassVar[float] = 2.5

    def __init__(self, ratio: OneOf[GEARMOTOR_RATIOS] = "100:1", back_shaft: bool = False):
        super().__init__()
        if ratio not in self.RATIOS:
            raise ElectronicsError(f"Unknown gearmotor ratio {ratio!r}; pick {self.RATIOS}")
        self.ratio, self.back_shaft = ratio, bool(back_shaft)
        L = 12.5 if ratio == "1000:1" else 9.0
        self.gearbox_length = L
        zc = self.H / 2.0
        self.axis_z = zc
        # gearbox (front face at y = 0) with its two M1.6 tapped holes
        add_box_y(self, self.W, self.H, -L, 0.0, cz=zc)
        for sx in (-1, 1):
            add_cylinder_y(self, 0.8, -2.5, 0.01, cx=sx * 4.5, cz=zc, cut=True)
        # motor can, rear boss, terminals, optional back shaft
        y_can = -L - self.CAN_L
        add_obround_y(self, self.W, self.H, y_can, -L, cz=zc)
        add_cylinder_y(self, 2.5, y_can - 1.2, y_can, cz=zc)
        for sx in (-1, 1):
            add_box_y(self, 1.5, 0.3, y_can - 2.5, y_can, cx=sx * 3.5, cz=zc + 2.5)
        if self.back_shaft:
            add_cylinder_y(self, 0.5, y_can - 1.2 - 4.5, y_can - 1.2, cz=zc)
        # bushing + D-shaft (the flat: 0.5 mm off the top, past the bushing)
        add_cylinder_y(self, 2.0, 0.0, 0.7, cz=zc)
        add_cylinder_y(self, self.SHAFT_D / 2.0, 0.0, self.SHAFT_L, cz=zc)
        flat_cut = self.SHAFT_D - self.D_FLAT
        add_box_y(self, self.SHAFT_D + 0.2, flat_cut + 0.1, 1.0, self.SHAFT_L + 0.01,
                  cz=zc + self.SHAFT_D / 2.0 - flat_cut / 2.0 + 0.05, cut=True)
        self.paint(STEEL)

        shaft = self.add_anchor(make_anchor("shaft", (0.0, 0.0, zc), z_axis=(0, 1, 0)))
        self.add_interface(Shaft(d=self.SHAFT_D), shaft)
        tip = self.add_anchor(
            make_anchor("shaft_end", (0.0, self.SHAFT_L, zc), z_axis=(0, 1, 0))
        )
        self.add_interface(ShaftEnd(d=self.SHAFT_D), tip)
        base = self.add_anchor(make_anchor("base", (0.0, -L / 2.0, 0.0), z_down=True))
        self.add_interface(PlaneFace(name="base"), base)
        # seat-style anchor (+Z into the motor) on the gearbox face, at the
        # chassis plane: a bracket's ``motor`` anchor (+Z out) takes it
        self.add_anchor(
            make_anchor("front", (0.0, 0.0, 0.0), z_axis=(0, -1, 0), x_axis=(1, 0, 0))
        )

    @property
    def body_length(self) -> float:
        """Gearbox face to the rear boss (the drawing's OL: 25.6 mm max,
        29.1 mm for 1000:1)."""
        return self.gearbox_length + self.CAN_L + 1.2


@part(
    category="Pololu/Gearmotors",
    name="Micro metal gearmotor bracket",
    standard="Pololu #989 / #1086 bracket, #2 (M2) screws",
)
class GearmotorBracket(Part):
    """Pololu micro metal gearmotor bracket (one of the pair): a strap over
    the 12 x 10 mm gearbox with two feet for #2-56 / M2 screws
    (https://www.pololu.com/product/989).

    Overall 26.5 mm across the feet, 11.7 mm tall (1.7 mm over the
    gearbox) and 8.3 mm along the motor, measured from Pololu's published
    bracket STEP model (https://www.pololu.com/file/0J1723/micro-metal-gearmotor-bracket.step,
    not redistributed).

    Estimated: 0.85 mm strap wall, 6 mm tall feet, screw holes 2.3 mm on
    20.1 mm centres.

    Example::

        from cadbuildr.electronics import GearmotorBracket

        GearmotorBracket()

    Interfaces (default inputs, mm): ``mount_<n>`` ScrewHole (n = 1 to 2),
    facing +Z; ``base`` PlaneFace at (0, 0, 0), facing -Z.
    """

    SPAN: ClassVar[float] = 26.5
    HEIGHT: ClassVar[float] = 11.7
    DEPTH: ClassVar[float] = 8.3
    HOLE_X: ClassVar[float] = 10.05

    def __init__(self):
        super().__init__()
        wall, gw, gh = 0.85, MicroMetalGearmotor.W, MicroMetalGearmotor.H
        outer_w = gw + 2 * wall
        add_box(self, outer_w, self.DEPTH, self.HEIGHT, z0=0.0)
        add_box(self, gw, self.DEPTH + 0.2, gh, z0=-0.01, cut=True)
        foot_w = self.SPAN / 2.0 - outer_w / 2.0
        for sx in (-1, 1):
            cx = sx * (outer_w / 2.0 + foot_w / 2.0)
            add_box(self, foot_w, self.DEPTH, 6.0, cx=cx, z0=0.0)
            add_cylinder_z(self, 1.15, 6.2, cx=sx * self.HOLE_X, z0=-0.1, cut=True)
        self.paint(BLACK)
        for i, sx in enumerate((-1, 1), start=1):
            top = self.add_anchor(make_anchor(f"mount_{i}", (sx * self.HOLE_X, 0.0, 6.0)))
            self.add_interface(ScrewHole(size="M2", depth=6.0), top, group="mount")
        base = self.add_anchor(make_anchor("base", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(PlaneFace(name="base"), base)
        # where the gearmotor's ``front`` sits: gearbox face flush with the
        # bracket's front, motor axis on the bracket's axis
        self.add_anchor(make_anchor("motor", (0.0, self.DEPTH / 2.0, 0.0), z_axis=(0, 1, 0)))


# Pololu wheels for 3 mm D-shafts: diameter x width (product pages, e.g.
# https://www.pololu.com/product/1087, /1090, /1429, /1430).
WHEELS: dict[str, dict[str, float]] = {
    "32x7": dict(d=32.0, w=7.0),
    "40x7": dict(d=40.0, w=7.0),
    "42x19": dict(d=42.0, w=19.0),
    "60x8": dict(d=60.0, w=8.0),
    "70x8": dict(d=70.0, w=8.0),
    "80x10": dict(d=80.0, w=10.0),
    "90x10": dict(d=90.0, w=10.0),
}


@part(
    category="Pololu/Wheels",
    name="Pololu wheel (3 mm D-shaft)",
    standard="Pololu wheels 32 x 7 .. 90 x 10 mm, press fit on a 3 mm D-shaft",
    configurations={k: dict(size=k) for k in ("32x7", "42x19", "60x8", "90x10")},
)
class PololuWheel(Part):
    """A Pololu plastic wheel with its silicone tyre and a D-shaped 3 mm
    press-fit bore (diameter x width per the Pololu product pages, URLs in
    ``WHEELS``). A body of revolution about +Z: tyre, a central web, the
    hub; the D-bore is cut through the hub.

    Estimated: tyre thickness (8 % of the diameter, at least 2 mm), web
    thickness (1.6 mm), hub diameter (8 mm).

    Example::

        from cadbuildr.electronics import PololuWheel

        PololuWheel(size="32x7")

    Args:
        size: diameter x width in mm.
    """

    SIZES: ClassVar[dict] = WHEELS

    def __init__(self, size: OneOf[WHEELS] = "60x8"):
        super().__init__()
        if size not in self.SIZES:
            raise ElectronicsError(f"Unknown wheel {size!r}; pick {list(self.SIZES)}")
        s = self.SIZES[size]
        self.size = size
        d, w = s["d"], s["w"]
        self.diameter, self.width = d, w
        r = d / 2.0
        tyre = max(2.0, 0.08 * d)
        rim_in = r - tyre - 1.0
        hub_r, bore_r, web = 4.0, 1.5, 1.6
        zc = w / 2.0
        c = 0.6  # tyre edge chamfer
        add_revolved_z(
            self,
            [
                (bore_r, 0.0), (hub_r, 0.0), (hub_r, zc - web / 2.0),
                (rim_in, zc - web / 2.0), (rim_in, 0.0), (r - c, 0.0), (r, c),
                (r, w - c), (r - c, w), (rim_in, w), (rim_in, zc + web / 2.0),
                (hub_r, zc + web / 2.0), (hub_r, w), (bore_r, w),
            ],
        )
        # D-flat: fill a 0.5 mm segment of the bore back in
        add_box(self, 3.2, 0.5, w, cy=bore_r - 0.25, z0=0.0)
        self.paint(BLACK)
        bore = self.add_anchor(make_anchor("bore", (0.0, 0.0, 0.0)))
        self.add_interface(Bore(d=3.0, fit="press"), bore)
        self.add_anchor(make_anchor("outer", (0.0, 0.0, w)))


# Pololu ball casters: ball, hole spacing, overall length, housing diameter,
# overall height (mount face to ball bottom, no spacers), housing height,
# tab thickness. Pololu drawings 0J1636 (3/8") and 0J1638 (1/2").
CASTERS: dict[str, dict[str, float | str]] = {
    '3/8"': dict(ball=9.525, spacing=13.5, length=19.1, housing=12.1, height=10.1,
                 housing_h=5.7, tab=1.5,
                 url="https://www.pololu.com/file/0J1636/pololu-ball-caster-with-0-375in-ball.pdf"),
    '1/2"': dict(ball=12.7, spacing=14.7, length=20.3, housing=15.2, height=13.5,
                 housing_h=7.6, tab=2.1,
                 url="https://www.pololu.com/file/0J1638/pololu-ball-caster-with-0-500in-ball.pdf"),
}


@part(
    category="Pololu/Casters",
    name="Pololu ball caster",
    standard='Pololu ball caster 3/8" / 1/2" ball, #2 / M2 screws',
    configurations={'3/8" ball': dict(ball='3/8"'), '1/2" ball': dict(ball='1/2"')},
)
class BallCaster(Part):
    """Pololu ball caster (no spacers): a two-hole mounting tab, the round
    housing and the ball, hanging under the chassis (mount face ``z = 0``).

    From the Pololu drawings (URLs in ``CASTERS``): hole spacing 13.5 / 14.7
    mm, 2.3 mm holes, tab ends R2.8, overall length 19.1 / 20.3 mm, housing
    12.1 / 15.2 mm, overall height 10.1 / 13.5 mm (0.4" / 0.53"), tab
    1.5 / 2.1 mm thick.

    Estimated: the housing height (5.7 / 7.6 mm, the drawing's unlabelled
    dimension), the ball seat (a 0.2 mm clearance pocket).

    Example::

        from cadbuildr.electronics import BallCaster

        BallCaster(ball='3/8"')

    Interfaces (default inputs, mm): ``top`` PlaneFace at (0, 0, 0), facing +Z;
    ``mount_<n>`` ScrewHole (n = 1 to 2), facing -Z.

    Args:
        ball: ball diameter.
    """

    BALLS: ClassVar[dict] = CASTERS

    def __init__(self, ball: OneOf[CASTERS] = '3/8"'):
        super().__init__()
        if ball not in self.BALLS:
            raise ElectronicsError(f"Unknown caster ball {ball!r}; pick {list(self.BALLS)}")
        c = self.BALLS[ball]
        self.ball = ball
        rb = float(c["ball"]) / 2.0
        H, hh, t = float(c["height"]), float(c["housing_h"]), float(c["tab"])
        self.height = H
        # tab: an obround plate (R2.8 ends) with the two holes
        from cadbuildr.foundation import Point, RectangleRounded, Extrusion

        sk = Sketch(self.xy())
        self.add_operation(
            Extrusion(RectangleRounded(Point(sk, 0.0, 0.0), float(c["length"]), 5.6, 2.79),
                      -t, 0.0)
        )
        for sx in (-1, 1):
            add_cylinder_z(self, 1.15, t + 0.2, cx=sx * float(c["spacing"]) / 2.0,
                           z0=-t - 0.1, cut=True)
        # housing with the ball pocket, then the ball
        add_cylinder_z(self, float(c["housing"]) / 2.0, hh, z0=-hh)
        zc = -H + rb
        add_cylinder_z(self, rb + 0.2, hh, z0=-hh - 0.01, cut=True)
        at = self.add_anchor(make_anchor("ball_centre", (0.0, 0.0, zc)))
        self.add_operation(Sphere(center=Sketch(anchor_plane(at)).origin, radius=rb))
        self.paint(STEEL)
        top = self.add_anchor(make_anchor("top", (0.0, 0.0, 0.0)))
        self.add_interface(PlaneFace(name="top"), top)
        for i, sx in enumerate((-1, 1), start=1):
            hole = self.add_anchor(
                make_anchor(f"mount_{i}", (sx * float(c["spacing"]) / 2.0, 0.0, -t),
                            z_down=True)
            )
            self.add_interface(ScrewHole(size="M2", depth=t), hole, group="mount")
        self.add_anchor(make_anchor("contact", (0.0, 0.0, -H), z_down=True))


@assembly(
    category="Pololu/Gearmotors",
    name="Gearmotor with wheel",
    standard="Pololu micro metal gearmotor + bracket + wheel",
    configurations={
        "100:1 + 60x8 wheel": dict(ratio="100:1", wheel="60x8"),
        "30:1 + 32x7 wheel": dict(ratio="30:1", wheel="32x7"),
    },
)
class GearmotorWheel(Assembly):
    """A micro metal gearmotor in its bracket with a wheel pressed on the
    shaft — placed by joints only: the bracket is grounded, the motor's
    ``front`` sits on the bracket's ``motor`` anchor, the wheel's ``bore``
    on the motor's ``shaft_end``.

    Example::

        from cadbuildr.electronics import GearmotorWheel

        GearmotorWheel(ratio="100:1", wheel="60x8")

    Connect ``base`` to the face it is mounted on::

        robot.connect(drive.interface("base"), plate.site("left", 30, 40))

    Interfaces: ``base`` PlaneFace under the bracket (under the motor with
    ``bracket=False``), at the origin, facing -Z; ``mount_1`` / ``mount_2``
    ScrewHole (M2) in the bracket's feet, facing +Z. The shaft points along +Y.

    Args:
        ratio: gear ratio.
        wheel: wheel size.
        bracket: include the mounting bracket.
    """

    def __init__(
        self,
        ratio: OneOf[GEARMOTOR_RATIOS] = "100:1",
        wheel: OneOf[WHEELS] = "60x8",
        bracket: bool = True,
    ):
        super().__init__()
        self.motor = MicroMetalGearmotor(ratio)
        self.wheel = PololuWheel(wheel)
        if self.wheel.diameter / 2.0 <= MicroMetalGearmotor.H / 2.0:
            raise ElectronicsError(f"wheel {wheel} does not clear the chassis")
        if bracket:
            self.bracket = GearmotorBracket()
            self.ground(self.bracket)
            self.add_connection(
                Connection(
                    name="motor-in-bracket",
                    joint=RigidJoint(
                        parent_anchor=self.bracket.anchor("motor"),
                        child_anchor=self.motor.anchor("front"),
                    ),
                )
            )
        else:
            self.bracket = None
            self.ground(self.motor)
        # The wheel's outer face is flush with the shaft tip; a wheel wider than
        # the shaft stands further out, 1 mm clear of the gearbox.
        seat = self.motor.interface("shaft_end")
        out = self.wheel.width + 1.0 - MicroMetalGearmotor.SHAFT_L
        if out > 0:
            seat = self.motor.add_interface(
                ShaftEnd(d=MicroMetalGearmotor.SHAFT_D),
                self.motor.anchor("shaft_end").offset([0.0, 0.0, out], name="wheel_seat"),
            )
        self.connect(self.wheel.interface("bore"), seat, name="wheel-on-shaft")
        mounted = self.bracket or self.motor
        self.expose(mounted.interface("base"), "base")
        if self.bracket:
            for hole in ("mount_1", "mount_2"):
                self.expose(self.bracket.interface(hole), hole, group="mount")


__all__ = [
    "MicroMetalGearmotor",
    "GearmotorBracket",
    "PololuWheel",
    "BallCaster",
    "GearmotorWheel",
    "GEARMOTOR_RATIOS",
    "WHEELS",
    "CASTERS",
]
