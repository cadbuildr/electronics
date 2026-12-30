"""Enclosures generated around a PCB: an open-top 3D-printable tray with
screw bosses under the mounting holes and wall cutouts at every connector
port the board exports.

The tray is derived, never hand-placed:

* bosses come from the board's ``mount_<n>_under`` ``ScrewHole``\\s (each
  boss top is a ``NutSeat`` — a heat-set insert / self-tapping face), with a
  relief wherever a through-hole leg (``PCB.through_holes``) would hit one;
* cutouts come from the board's ``port_<ref>`` ``ConnectorPort``\\s: a port
  pointing sideways within ``reach`` of a wall gets a rectangular opening
  there, with a ``PanelCutout`` interface on its outer face;
* ``pcb_seat`` (+Z up, ``PlaneFace``) is where the board's ``bottom`` lands.

:class:`BoardInEnclosure` assembles a ready board, the tray and stdlib
screws purely by ``connect`` — and loop-checks every boss and cutout
against the board, so a moved connector or hole fails loudly.
"""

from __future__ import annotations

import math
from typing import Any, ClassVar

from cadbuildr.foundation import (
    Assembly,
    Circle,
    Extrusion,
    Part,
    Point,
    Rectangle,
    Sketch,
    anchor_plane,
    make_anchor,
)
from cadbuildr.foundation.compute_functions import tf_in_component
from cadbuildr.foundation.interfaces import NutSeat, PlaneFace
from cadbuildr.foundation.library import Num, OneOf, assembly, part
from cadbuildr.foundation.math_utils import quaternion_rotate_vector

from .errors import EnclosureError
from .interfaces import PanelCutout
from .pcb import PCB

ENCLOSURE_GREY = "#d9dde3"

# Pilot hole (for a self-tapping screw / heat-set insert) per screw size, mm.
_PILOT = {"M2": 1.6, "M2.5": 2.1, "M3": 2.5, "M4": 3.3}
# Gap kept around a through-hole leg where it passes a boss, mm.
_LEG_GAP = 0.5


def _wall_of(direction: list[float]) -> tuple[int, float] | None:
    """(axis index, sign) of the wall a horizontal direction points at."""
    dx, dy, dz = direction
    if abs(dz) > 0.3:
        return None
    if abs(dx) >= abs(dy):
        return 0, 1.0 if dx > 0 else -1.0
    return 1, 1.0 if dy > 0 else -1.0


@part(category="Enclosures", name="PCB enclosure tray", standard="3D printed, open top")
class PCBEnclosure(Part):
    """Open-top tray around ``pcb``: walls, floor, screw bosses, port cutouts.

    Frame: XY centred on the board, z = 0 the outside of the floor; the
    board's underside sits at ``floor + standoff``.

    Args:
        pcb: the board to enclose (any ``PCB``: its outline box, mounts and ports are used).
        wall: wall thickness.
        floor: floor thickness.
        clearance: gap between the board edge and the inner wall.
        standoff: height of the board underside above the floor.
        headroom: inner height above the board's top face.
        port_margin: extra opening around each connector port, per side.
        reach: how far a sideways port may sit from a wall and still get a cutout.
    """

    def __init__(
        self,
        pcb: PCB,
        wall: Num(min=0.8, max=6, step=0.2) = 2.0,
        floor: Num(min=0.8, max=6, step=0.2) = 2.0,
        clearance: Num(min=0, max=10, step=0.5) = 1.0,
        standoff: Num(min=2, max=30, step=0.5) = 5.0,
        headroom: Num(min=2, max=80, step=1) = 15.0,
        port_margin: Num(min=0, max=3, step=0.1) = 0.6,
        reach: Num(min=0, max=40, step=1) = 10.0,
    ):
        if not isinstance(pcb, PCB):
            raise EnclosureError(f"PCBEnclosure needs a PCB, got {type(pcb).__name__}")
        self.wall, self.floor, self.standoff = (
            float(wall),
            float(floor),
            float(standoff),
        )
        inner_w = float(pcb.width) + 2.0 * clearance
        inner_h = float(pcb.height) + 2.0 * clearance
        self.inner = (inner_w, inner_h)
        self.outer = (inner_w + 2.0 * wall, inner_h + 2.0 * wall)
        z_pcb = self.floor + self.standoff
        self.z_pcb = z_pcb
        height = z_pcb + float(pcb.thickness) + float(headroom)
        self.height = height

        # Shell: outer block minus the inner pocket (open top).
        outer = Rectangle.from_center_and_sides(Sketch(self.xy()).origin, *self.outer)
        self.add_operation(Extrusion(outer, height))
        inner = Rectangle.from_center_and_sides(
            Sketch(self.xy()).origin, inner_w, inner_h
        )
        self.add_operation(Extrusion(inner, self.floor, height + 1.0, cut=True))

        # Board seat (the board's bottom PlaneFace lands here).
        seat = self.add_anchor(make_anchor("pcb_seat", (0.0, 0.0, z_pcb)))
        self.add_interface(PlaneFace(name="pcb_seat"), seat)
        base = self.add_anchor(make_anchor("base", (0.0, 0.0, 0.0), z_down=True))
        self.add_interface(PlaneFace(name="base"), base)

        self.bosses = self._bosses(pcb, z_pcb)
        self.cutouts = self._cutouts(pcb, z_pcb, port_margin, reach)
        self.paint(ENCLOSURE_GREY)

    # -- bosses --------------------------------------------------------------

    def _bosses(self, pcb: PCB, z_pcb: float) -> list[str]:
        names = []
        legs = pcb.through_holes()
        for node in pcb.interfaces:
            if node.group is None or node.group.value != "mount_under":
                continue
            t, _ = tf_in_component(node.anchor.frame, pcb)
            size = str(node.spec.size)
            d = float(size.lstrip("M"))
            radius = d + 1.2
            boss = Circle(Point(Sketch(self.xy()), t[0], t[1]), radius)
            self.add_operation(Extrusion(boss, self.floor - 0.01, z_pcb))
            for x, y, drill in legs:  # relieve the boss around legs it would hit
                r = drill / 2.0 + _LEG_GAP
                if math.hypot(x - t[0], y - t[1]) < radius + r:
                    relief = Circle(Point(Sketch(self.xy()), x, y), r)
                    self.add_operation(
                        Extrusion(relief, self.floor, z_pcb + 0.01, cut=True)
                    )
            pilot = Circle(
                Point(Sketch(self.xy()), t[0], t[1]), _PILOT.get(size, d * 0.8) / 2.0
            )
            self.add_operation(Extrusion(pilot, self.floor, z_pcb + 0.01, cut=True))
            name = f"boss_{len(names) + 1}"
            anchor = self.add_anchor(make_anchor(name, (t[0], t[1], z_pcb)))
            self.add_interface(NutSeat(size=size), anchor, group="bosses")
            names.append(name)
        return names

    # -- cutouts ---------------------------------------------------------------

    def _cutouts(
        self, pcb: PCB, z_pcb: float, margin: float, reach: float
    ) -> dict[str, str]:
        out: dict[str, str] = {}
        half_in = (self.inner[0] / 2.0, self.inner[1] / 2.0)
        for pname, node in pcb.ports.items():
            t, q = tf_in_component(node.anchor.frame, pcb)
            direction = quaternion_rotate_vector(q, [0.0, 0.0, 1.0])
            wall = _wall_of(direction)
            if wall is None:
                continue  # ports facing up / down go through a lid, not a wall
            axis, sign = wall
            inner_face = sign * half_in[axis]
            if sign * (inner_face - t[axis]) > reach:
                continue  # too far inside the board to reach the wall
            outer_face = sign * (half_in[axis] + self.wall)
            pos = [t[0], t[1], t[2] + z_pcb]
            pos[axis] = outer_face
            normal = [0.0, 0.0, 0.0]
            normal[axis] = sign
            x_axis = quaternion_rotate_vector(q, [1.0, 0.0, 0.0])
            spec = node.spec
            w = float(spec.width or 5.0) + 2.0 * margin
            h = float(spec.height or 5.0) + 2.0 * margin
            name = f"cutout_{pname[len('port_'):]}"
            anchor = self.add_anchor(
                make_anchor(name, pos, z_axis=normal, x_axis=x_axis)
            )
            rect = Rectangle.from_center_and_sides(
                Sketch(anchor_plane(anchor)).origin, w, h
            )
            depth = self.wall + abs(outer_face - t[axis]) + 1.0
            self.add_operation(Extrusion(rect, -depth, 1.0, cut=True))
            self.add_interface(
                PanelCutout(kind=spec.kind, width=w, height=h), anchor, group="cutouts"
            )
            out[pname] = name
        return out


def _group(component: Any, name: str) -> list[Any]:
    """Members of an interface group, or [] when the board has none."""
    return [
        n for n in component.interfaces if n.group is not None and n.group.value == name
    ]


def _boards() -> dict[str, Any]:
    """The ready boards whose vendor package is installed, plus the
    keypad showcase."""
    from .boards._moved import installed
    from .showcase import MacroKeypad

    found = installed([
        "ArduinoUno", "ArduinoNano", "ArduinoMega", "RaspberryPi", "RaspberryPiZero",
        "RaspberryPiPico", "ESP32DevKit", "Feather", "RaspberryPi5", "RaspberryPiZero2W",
        "CM4IOBoard", "ESP32S3DevKitC1", "ArduinoNanoESP32", "Nucleo64", "Teensy41",
        "StemmaQTBreakout", "QwiicBreakout",
    ])
    found["MacroKeypad"] = MacroKeypad
    return found


BOARDS: dict[str, Any] = _boards()


@assembly(
    category="Enclosures",
    name="Board in enclosure",
    configurations={
        "Arduino Uno": dict(board="ArduinoUno"),
        "Raspberry Pi Zero": dict(board="RaspberryPiZero", headroom=8),
        "Feather": dict(board="Feather", headroom=10),
    },
)
class BoardInEnclosure(Assembly):
    """A ready board screwed into its generated tray (tray, board, screws),
    assembled only with ``connect``.

    Example::

        from cadbuildr.electronics import BoardInEnclosure

        BoardInEnclosure(board="ArduinoUno")

    Interfaces: ``base`` PlaneFace under the tray, facing -Z.

    Args:
        board: the ready board.
        wall: tray wall thickness.
        standoff: board underside height above the floor.
        headroom: inner height above the board.
        screws: add the stdlib DIN 912 screws in the mounting holes.
    """

    BOARDS: ClassVar[dict] = BOARDS

    def __init__(
        self,
        board: OneOf[BOARDS] = "ArduinoUno",
        wall: Num(min=0.8, max=6, step=0.2) = 2.0,
        standoff: Num(min=2, max=30, step=0.5) = 5.0,
        headroom: Num(min=2, max=80, step=1) = 15.0,
        screws: bool = True,
    ):
        if board not in self.BOARDS:
            raise EnclosureError(
                f"Unknown board {board!r}; pick one of {list(self.BOARDS)}"
            )
        super().__init__()
        pcb = self.BOARDS[board]()
        tray = PCBEnclosure(pcb, wall=wall, standoff=standoff, headroom=headroom)
        self.pcb, self.tray = pcb, tray
        self.ground(tray)
        self.connect(pcb.interface("bottom"), tray.interface("pcb_seat"), name="seat")
        # Loop checks: every boss under its hole, every cutout on its port.
        for boss, hole in zip(tray.bosses, _group(pcb, "mount_under")):
            self.connect(hole, tray.interface(boss), name=f"{boss}-check")
        for port, cutout in tray.cutouts.items():
            self.connect(
                tray.interface(cutout), pcb.interface(port), name=f"{cutout}-check"
            )
        if screws:
            self._add_screws(pcb)
        self.expose(tray.interface("base"), "base")

    def _add_screws(self, pcb: PCB) -> None:
        from cadbuildr.stdlib.fasteners.screws_and_bolts.din912_part import DIN912Screw

        for hole in _group(pcb, "mount"):
            size = str(hole.spec.size)
            self.connect(DIN912Screw(size=size, length=6, with_thread=False), hole)


__all__ = ["PCBEnclosure", "BoardInEnclosure", "BOARDS"]
