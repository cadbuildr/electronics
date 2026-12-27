"""Demo: routed cables and harnesses (cadbuildr.electronics.cables).

Two Feetech STS3215 bus servos daisy-chained across a revolute joint (a
``cadbuildr.motion`` Robot: the cable pieces ride on their links, a service
loop spans the joint and :meth:`Harness.reach` checks the run over the
joint's range), plus the power runs of a small rig: 2 x 18650 pack ->
slide-switch board -> bus-servo adapter (stand-in board with a 5.5 x 2.1
barrel jack, the plug is read from its ``ConnectorPort``).

Needs ``cadbuildr-motion`` and ``cadbuildr-robotics``, which this library does
not install.

Run it to see the wiring tables; ``show()`` renders the rig at the pose
given by ``POSE_DEG``.
"""

from __future__ import annotations

import math

from cadbuildr.foundation import (
    Assembly,
    Extrusion,
    Part,
    Point,
    Rectangle,
    Sketch,
    StringParameter,
    show,
)
from cadbuildr.motion.robot import Joint, Link, Robot, place
from cadbuildr.robotics import BusServo

from cadbuildr.electronics import PCB, BarrelJack, SlideSwitch
from cadbuildr.electronics.cables import End, Harness, ServiceLoop, Via

POSE_DEG = 0.0  # arm joint angle shown


class Plate(Part):
    """Flat plate: ``w`` x ``d`` centred on (cx, cy), from z0 up ``t``."""

    def __init__(
        self,
        name: str,
        w: float,
        d: float,
        t: float,
        cx: float,
        cy: float,
        z0: float,
        color: str = "#8a9199",
    ):
        s = Sketch(self.xy())
        self.add_operation(
            Extrusion(
                Rectangle.from_center_and_sides(Point(s, cx, cy), w, d),
                start=z0,
                end=z0 + t,
            )
        )
        self.paint(color)
        self.name = StringParameter(value=name)


# ----------------------------------------------------------------- geometry
S = BusServo("STS3215")
H, L = S.spec["body_h"], S.spec["body_l"]
PIVOT = (S.shaft_dx, 0.0, S.shaft_top)
ARM_T = 3.0
ARM_Z = S.shaft_top + ARM_T  # top of the arm plate = servo 2's bottom
S2_X = 85.0


def bus_socket(x_centre: float, z_bottom: float, side: int):
    """(point, direction, x_axis) of a BusServo connector socket: the two
    sockets sit on the -X end at y = +/-5, 7 mm under the case top, opening
    toward -X. (Use the servo's ConnectorPort once robotics exposes one.)"""
    return (
        (x_centre - L / 2.0 - 1.6, 5.0 * side, z_bottom + H - 7.0),
        (-1.0, 0.0, 0.0),
        (0.0, -1.0, 0.0),
    )


# ------------------------------------------------------------ servo bus run
bus = Harness("WH-110 HARNESS, SERVO BUS")
bus.run(
    "BUS-1",
    "servo-3c-awg24",
    start=End(
        bus_socket(0.0, 0.0, +1), connector="feetech-3p", label="SERVO-1", link="base"
    ),
    end=End(
        bus_socket(S2_X, ARM_Z, -1), connector="feetech-3p", label="SERVO-2", link="arm"
    ),
    via=[
        Via((-41.0, 5.0, 50.0), link="base"),  # straight up off servo 1
        ServiceLoop(75.0, toward=(0.0, 0.0, 1.0)),  # hairpin over the joint
        Via((-1.0, -5.0, 50.0), link="arm"),
    ],  # then along the arm into servo 2
)


def robot(cables: bool = True) -> Robot:
    """The rig as a motion Robot; with ``cables`` the bus pieces ride on their
    links (what simulation / ROM see)."""

    def base_parts():
        # the plate goes first: Robot.build hangs a link's other parts on its first part
        return [
            Plate("DM-001 PLATE, BASE", 240.0, 150.0, 3.0, -60.0, 0.0, -3.0),
            place(BusServo("STS3215"), translation=(0, 0, 0)),
        ] + (bus.link_parts("base") if cables else [])

    def arm_parts():
        return [
            Plate(
                "DM-002 PLATE, ARM",
                120.0,
                34.0,
                ARM_T,
                55.0,
                0.0,
                S.shaft_top,
                "#b5651d",
            ),
            place(BusServo("STS3215"), translation=(S2_X, 0.0, ARM_Z)),
        ] + (bus.link_parts("arm") if cables else [])

    r = Robot("DM-000 RIG, SERVO BUS DEMO", Link("base", base_parts))
    r.add(
        Link("arm", arm_parts),
        Joint(
            "shoulder",
            "base",
            "arm",
            origin=PIVOT,
            axis=(0.0, 0.0, 1.0),
            limits=(-math.radians(90), math.radians(90)),
            actuator="STS3215",
        ),
    )
    return r


# --------------------------------------------------------------- power runs
def power_rig():
    """Battery holder, switch board and adapter board on the base plate, and
    the harness between them (resolved through their placements)."""
    rig = Assembly()
    rig.name = StringParameter(value="DM-100 POWER, BUS SERVO SUPPLY")
    # stand-in 2S 18650 pack (71 x 40 x 20): the enclosures BatteryHolder
    # sketches on parent-less anchors, so the viewer ignores its placement
    batt = Plate(
        "DM-103 BATTERY PACK, 2S 18650 (stand-in)",
        71.0,
        40.0,
        20.0,
        0.0,
        0.0,
        0.0,
        "#2b2b2b",
    )
    batt.size = (71.0, 40.0, 20.0)
    rig.add_component(batt, at=(-120.0, -35.0, 0.0))
    sw = PCB(20.0, 14.0, color="black", name="DM-101 PCB, POWER SWITCH")
    sw.place(SlideSwitch(), ref="SW1", x=0.0, y=0.0)
    rig.add_component(sw, at=(-120.0, 35.0, 0.0))
    adapter = PCB(
        50.0, 30.0, color="blue", name="DM-102 PCB, BUS SERVO ADAPTER (stand-in)"
    )
    adapter.place(BarrelJack("2.1"), ref="J1", x=-15.0, y=5.0, rotation=180.0)
    rig.add_component(adapter, at=(-50.0, -50.0, 0.0))

    wx = batt.size[0] / 2.0
    power = Harness("WH-120 HARNESS, POWER")
    power.run(
        "PWR-1",
        "silicone-2c-awg20",
        start=End(
            ((-120.0 - wx, -35.0, 12.0), (-1.0, 0.0, 0.0)),
            connector=None,
            finish="solder",
            label="BAT-1",
        ),
        end=End(
            ((-130.0, 35.0, 1.6), (-1.0, 0.0, 0.0)),
            connector=None,
            finish="solder",
            label="SW-1",
        ),
        via=[(-178.0, -35.0, 12.0), (-178.0, 35.0, 12.0)],
    )
    power.run(
        "PWR-2",
        "silicone-2c-awg20",
        start=End(
            ((-120.0 + 10.0, 35.0, 1.6), (1.0, 0.0, 0.0)),
            connector=None,
            finish="solder",
            label="SW-1",
        ),
        end=End(adapter.port("J1"), label="ADAPTER"),
        via=[(-65.0, 35.0, 12.0)],
    )
    power.build(rig)
    return rig, power


def scene(pose_deg: float = POSE_DEG):
    top = Assembly()
    top.name = StringParameter(value="DM-000 RIG, SERVO BUS DEMO")
    pose = {"shoulder": math.radians(pose_deg)}
    top.add_component(robot(cables=False).build(pose, ground=False))
    top.add_component(bus.posed(robot(), pose))  # the bus run re-formed at this pose
    rig, power = power_rig()
    top.add_component(rig)
    return top, power


def report() -> str:
    r = robot()
    _, power = power_rig()
    lines = [f"{f}" for f in bus.findings() + bus.reach(r) + power.findings()] or [
        "no CBL findings"
    ]
    lines.append(
        f"BUS-1 reach margin over +/-90 deg: {bus['BUS-1'].reach_margin:.1f} mm"
    )
    for h in (bus, power):
        lines += ["", h.cables_csv(), h.connectors_csv(), h.cut_list_csv()]
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
    show(scene()[0])
