"""Pololu robot chassis (wave 2): the Romi chassis as a joint-built
assembly and the 3pi+ robot as a keep-out envelope.

Frames: ground at ``z = 0``, +Y forward, the drive-wheel axis on the X axis.

* Romi chassis kit, https://www.pololu.com/product/3500 -- "a diameter of
  6.5 in (165 mm) and an integrated battery holder for six AA batteries";
  163 x 149 x 70 mm overall (specs tab); top-down drawing
  /file/0J1205/romi-scale-top-down.pdf: 163 mm plate, 149 mm across the
  wheels, wheel cut-outs 72 mm long; kit contents: two 120:1 mini plastic
  gearmotors (offset output, extended back shaft, /product/1520), a pair
  of 70 x 8 mm Pololu wheels, the rear ball caster kit with a 1" ball
  (https://www.pololu.com/product/3530).
* 3pi+ 32U4 OLED robot, https://www.pololu.com/product/4975 -- drawing
  /file/0J1827/3pi-plus-32u4-oled-robot-dimensions.pdf: 97.0 mm long,
  96.0 mm wide, 36.1 mm tall (32 mm wheels, 12.7 mm ball caster).
* AA cells: IEC 60086-2 LR6, 14.5 mm max x 50.5 mm max.

Estimated (Romi): plate thickness (3 mm) and height (underside 27 mm up,
the motors through openings in it), wheel cut-outs 64.4 mm off centre
(scaled from the drawing), the battery compartment (one layer of six cells
along X, 1.5 mm walls, centred 3 mm forward), the rear caster 65 mm
behind the axle (scaled from the drawing) with a plain cylindrical housing.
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
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import assembly, part

from ._solids import add_box, add_cylinder_x, add_cylinder_z
from .drive import PololuWheel
from .drive_metal import MiniPlasticGearmotor

ROMI_D = 163.0
ROMI_WIDTH = 149.0  # across the wheels
ROMI_WHEEL = "70x8"
AA_D, AA_L = 14.5, 50.5


@part(
    category="Robots/Pololu",
    name="AA cell (LR6)",
    standard="IEC 60086-2 LR6, 14.5 x 50.5 mm",
)
class AACell(Part):
    """An AA cell along +X (positive nub at +X), centred on the origin."""

    def __init__(self):
        super().__init__()
        add_cylinder_x(self, AA_D / 2.0, AA_L - 1.0, x0=-AA_L / 2.0)
        add_cylinder_x(self, 2.75, 1.0, x0=AA_L / 2.0 - 1.0)
        self.paint("#2e5d9f")
        self.add_anchor(make_anchor("centre", (0.0, 0.0, 0.0)))


@part(
    category="Robots/Pololu",
    name="Romi chassis base plate",
    standard="Pololu Romi base plate, 163 mm, 6 x AA battery holder",
)
class RomiBasePlate(Part):
    """The Romi base plate with its integrated six-AA compartment and the
    rear caster housing (see the module docstring for sources /
    estimates). Anchors: ``motor_left`` / ``motor_right`` (+Z towards the
    wheel), ``cell_1`` .. ``cell_6``, ``caster_ball``; ``top`` / ``bottom``
    ``PlaneFace``s of the plate."""

    THICKNESS: ClassVar[float] = 3.0
    UNDERSIDE: ClassVar[float] = 27.0
    WELL_X: ClassVar[float] = 64.4
    WELL_HALF: ClassVar[float] = 37.0
    AXLE_Z: ClassVar[float] = 35.0  # 70 mm wheel on the ground
    CASTER_Y: ClassVar[float] = -65.0
    BALL_D: ClassVar[float] = 25.4

    def __init__(self):
        super().__init__()
        t, z0 = self.THICKNESS, self.UNDERSIDE
        add_cylinder_z(self, ROMI_D / 2.0, t, z0=z0)
        # wheel wells and the openings the motors pass through
        for sx in (-1, 1):
            add_box(self, 20.0, 2 * self.WELL_HALF, t + 0.2, cx=sx * (self.WELL_X + 10.0),
                    z0=z0 - 0.1, cut=True)
            add_box(self, 27.6, 21.0, t + 0.2, cx=sx * 51.15, z0=z0 - 0.1, cut=True)
        # battery compartment under the plate: one layer of six cells along X
        wall, depth = 1.5, AA_D + 0.5
        inner_x, inner_y = AA_L + 5.5, 6 * (AA_D + 0.1)
        self.battery_y = 3.0
        zb = z0 - depth - wall
        self.battery_floor = zb + wall
        add_box(self, inner_x + 2 * wall, inner_y + 2 * wall, depth + wall,
                cy=self.battery_y, z0=zb)
        add_box(self, inner_x, inner_y, depth + 0.01, cy=self.battery_y, z0=zb + wall)
        # rear caster housing (a ring around the ball, down to its equator)
        ball_r = self.BALL_D / 2.0
        add_cylinder_z(self, ball_r + 2.5, z0 - ball_r, cy=self.CASTER_Y, z0=ball_r)
        add_cylinder_z(self, ball_r + 0.3, z0 - ball_r + 0.1, cy=self.CASTER_Y, z0=ball_r - 0.05,
                       cut=True)
        self.paint("#202020")

        top = self.add_anchor(make_anchor("top", (0.0, 0.0, z0 + t)))
        self.add_interface(PlaneFace(name="top"), top)
        bottom = self.add_anchor(make_anchor("bottom", (0.0, 0.0, z0), z_down=True))
        self.add_interface(PlaneFace(name="bottom"), bottom)
        face_x = ROMI_WIDTH / 2.0 - 9.7  # gearbox face: shaft tip at the outer wheel face
        self.add_anchor(make_anchor("motor_right", (face_x, 0.0, self.AXLE_Z),
                                    z_axis=(1, 0, 0), x_axis=(0, -1, 0)))
        self.add_anchor(make_anchor("motor_left", (-face_x, 0.0, self.AXLE_Z),
                                    z_axis=(-1, 0, 0), x_axis=(0, 1, 0)))
        for i in range(6):
            y = self.battery_y + (i - 2.5) * (AA_D + 0.1)
            sign = 1 if i % 2 == 0 else -1  # alternate, series wiring
            self.add_anchor(make_anchor(f"cell_{i + 1}", (0.0, y, self.battery_floor + AA_D / 2.0),
                                        z_axis=(0, 0, 1), x_axis=(sign, 0, 0)))
        self.add_anchor(make_anchor("caster_ball", (0.0, self.CASTER_Y, ball_r)))


@part(category="Robots/Pololu", name="Caster ball 1 in", standard='1" (25.4 mm) plastic ball')
class CasterBall(Part):
    """A 1" caster ball centred on the origin."""

    def __init__(self, d: float = 25.4):
        super().__init__()
        at = self.add_anchor(make_anchor("centre", (0.0, 0.0, 0.0)))
        self.add_operation(Sphere(center=Sketch(anchor_plane(at)).origin, radius=d / 2.0))
        self.paint("#f2f2f2")


@assembly(
    category="Robots/Pololu",
    name="Romi chassis",
    standard="Pololu Romi chassis kit #3500: base plate, 2 mini plastic gearmotors, 70 x 8 wheels, caster",
    configurations={"With 6 x AA": dict(batteries=True), "Empty battery holder": dict()},
)
class RomiChassis(Assembly):
    """The Romi chassis built by joints: the base plate is grounded; each
    mini plastic gearmotor's ``front`` sits on ``motor_left`` /
    ``motor_right``; each 70 x 8 wheel's ``bore`` on its motor's
    ``shaft_end``; the caster ball and the AA cells on their anchors.
    Expose ``top`` (``PlaneFace``) to stack a control board.

    Args:
        batteries: fit six AA cells.
    """

    def __init__(self, batteries: bool = False):
        super().__init__()
        self.base = RomiBasePlate()
        self.ground(self.base)
        self.motors, self.wheels, self.cells = {}, {}, []
        for side in ("left", "right"):
            m, w = MiniPlasticGearmotor(), PololuWheel(ROMI_WHEEL)
            self.add_connection(Connection(
                name=f"motor-{side}",
                joint=RigidJoint(parent_anchor=self.base.anchor(f"motor_{side}"),
                                 child_anchor=m.anchor("front")),
            ))
            self.connect(w.interface("bore"), m.interface("shaft_end"), name=f"wheel-{side}")
            self.motors[side], self.wheels[side] = m, w
        self.ball = CasterBall()
        self.add_connection(Connection(
            name="caster-ball",
            joint=RigidJoint(parent_anchor=self.base.anchor("caster_ball"),
                             child_anchor=self.ball.anchor("centre")),
        ))
        if batteries:
            for i in range(6):
                c = AACell()
                self.add_connection(Connection(
                    name=f"cell-{i + 1}",
                    joint=RigidJoint(parent_anchor=self.base.anchor(f"cell_{i + 1}"),
                                     child_anchor=c.anchor("centre")),
                ))
                self.cells.append(c)
        self.expose(self.base.interface("top"), "top")


@part(
    category="Robots/Pololu",
    name="3pi+ robot envelope",
    standard="Pololu 3pi+ 32U4 robot, 97 x 96 x 36.1 mm (keep-out)",
)
class ThreePiPlusEnvelope(Part):
    """Keep-out envelope of the Pololu 3pi+ 32U4 robot (bumper-skirt
    version, drawing in the module docstring): a 97 mm disc trimmed to
    96 mm across the wheels, 36.1 mm tall from the ground. ``ground``
    (``PlaneFace``, down) and ``top`` (``PlaneFace``) anchors."""

    LENGTH: ClassVar[float] = 97.0
    WIDTH: ClassVar[float] = 96.0
    HEIGHT: ClassVar[float] = 36.1

    def __init__(self):
        super().__init__()
        add_cylinder_z(self, self.LENGTH / 2.0, self.HEIGHT, z0=0.0)
        for sx in (-1, 1):
            add_box(self, 5.0, self.LENGTH + 2.0, self.HEIGHT + 0.2,
                    cx=sx * (self.WIDTH / 2.0 + 2.5), z0=-0.1, cut=True)
        self.paint("#e8e8e8")
        g = self.add_anchor(make_anchor("ground", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(PlaneFace(name="ground"), g)
        top = self.add_anchor(make_anchor("top", (0.0, 0.0, self.HEIGHT)))
        self.add_interface(PlaneFace(name="top"), top)


__all__ = ["RomiChassis", "RomiBasePlate", "CasterBall", "AACell", "ThreePiPlusEnvelope"]
