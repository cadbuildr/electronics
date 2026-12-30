"""The :class:`PCB` assembly — a reusable template that owns a board and the
components placed on it, and keeps the two in lock-step.

A :class:`PCB` is a foundation ``Assembly`` (so it renders the populated
board) that *also* manages the underlying :class:`PCBBoard` ``Part``. Every
:meth:`place` call drives both sides at once, so the holes in the board and
the bodies in the assembly can never drift apart.

Two equivalent styles are supported:

* **Imperative / builder** — create the board, then add parts one line at a
  time::

      pcb = PCB(80, 60, color="blue")
      pcb.place(PinHeader(positions=8), ref="J1", x=-30, y=25)
      pcb.place(Resistor(resistance="220"), ref="R1", x=0, y=0)

* **Declarative** — hand a list of :class:`Placement`\\s (the "standard
  format" of components + placements) to :meth:`from_placements`::

      PCB.from_placements(80, 60, [
          Placement(PinHeader(positions=8), "J1", -30, 25),
          Placement(Resistor("220"), "R1", 0, 0, rotation=90),
      ])

Interfaces the PCB exposes (so other assemblies ``connect`` to it):

* ``mount_<n>`` (group ``mount``) / ``mount_<n>_under`` (group
  ``mount_under``) — ``ScrewHole``\\s of every mounting hole: a stdlib screw
  head lands on the top one, a standoff on the underside one;
* ``top`` / ``bottom`` — ``PlaneFace``\\s of the board faces;
* ``port_<ref>`` (group ``ports``) — the ``ConnectorPort`` of every placed
  connector (USB, RJ45, barrel jack, buttons...), for enclosure cutouts and
  cables.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Optional

from cadbuildr.foundation import (
    Assembly,
    Connection,
    PartModifier,
    RigidJoint,
    StringParameter,
    make_anchor,
)
from cadbuildr.foundation.library import Color, Num, OneOf, assembly
from cadbuildr.foundation.math_utils import compose_tf, tf_relative_to_frame

from .board import PCBBoard
from .constants import (
    BOARD_THICKNESSES,
    DEFAULT_BOARD_THICKNESS,
    DEFAULT_COPPER_THICKNESS,
)
from .errors import PlacementError
from .footprint import ElectronicComponent, Footprint, seat_anchor

_SOURCE_COMPONENT_ATTR = "_source_component"  # foundation's converted-root link


class Components(Assembly):
    """Sub-assembly that groups all placed electronic components on a PCB.

    Having a dedicated sub-assembly means the entire component population can
    be hidden or shown as a single tree node in the viewer — and the viewer
    can default boards to showing only the bare substrate.
    """


@dataclass
class Placement:
    """One component placed on the board: the part, a reference designator and
    a pose in the board plane (millimetres / degrees)."""

    component: ElectronicComponent
    ref: str
    x: float
    y: float
    rotation: float = 0.0  # degrees, about +Z
    side: str = "top"  # "top" or "bottom"


@dataclass
class BomLine:
    """One BOM row. ``value`` (resistance, capacitance, frequency, part
    number...) and ``package`` are filled from the component when it has them."""

    ref: str
    component: str
    footprint: str
    x: float
    y: float
    rotation: float
    side: str
    value: str = ""
    package: str = ""


_VALUE_ATTRS = (
    "resistance",
    "value",
    "frequency",
    "part_number",
    "mpn",
    "color_name",
    "label",
)


def _value_of(component: Any) -> str:
    for attr in _VALUE_ATTRS:
        v = getattr(component, attr, None)
        if v not in (None, ""):
            return str(v)
    return ""


@assembly(
    category="PCB",
    name="Blank PCB",
    configurations={
        "50 x 30 green": dict(width=50, height=30, color="green"),
        "Perfboard 70 x 50": dict(width=70, height=50, color="green"),
        "100 x 100 blue": dict(width=100, height=100, color="blue"),
    },
)
class PCB(Assembly):
    """A printed-circuit board (FR-4 slab) to populate with ``place(...)``.

    Example::

        from cadbuildr.electronics import PCB

        PCB(width=50, height=30, color="green")

    Interfaces (default inputs, mm): ``top`` PlaneFace at (0, 0, 1.6), facing
    +Z; ``bottom`` PlaneFace at (0, 0, 0), facing -Z.

    Args:
        width: board size along X.
        height: board size along Y.
        thickness: board thickness.
        color: solder-mask colour (green, blue, black, red or a hex colour).
        name: any board name, for example ``"PCB"``.
        show_pads: paint copper lands under the parts.
        outline: optional polygon (board-centred mm vertices, ``(x, y)`` or
            ``(x, y, bulge)`` for arc edges) replacing the rectangle.
        corner_radius: rounds the rectangle's corners with true arcs.
    """

    def __init__(
        self,
        width: Num(min=5, max=500, step=0.5) = 50.0,
        height: Num(min=5, max=500, step=0.5) = 30.0,
        thickness: OneOf[BOARD_THICKNESSES] = DEFAULT_BOARD_THICKNESS,
        color: Color = "green",
        name: str = "PCB",
        show_pads: bool = True,
        outline: Optional[list] = None,
        corner_radius: Num(min=0, max=20, step=0.5) = 0.0,
    ):
        super().__init__()
        self.name = StringParameter(value=str(name))
        self.width = width
        self.height = height
        self.thickness = thickness
        self.board = PCBBoard(
            width,
            height,
            thickness=thickness,
            color=color,
            show_pads=show_pads,
            outline=outline,
            corner_radius=corner_radius,
        )
        self.placements: list[Placement] = []
        self._ports: dict[str, Any] = {}
        # The board first, then a dedicated sub-assembly for components, so
        # the viewer can hide the whole population via the "components" node.
        self._components_asm = Components()
        # Both are fixed in the PCB frame (grounded, not free-floating
        # coordinates): every component is then placed by a joint.
        self.ground(self.board)
        self.ground(self._components_asm)
        for face in ("top", "bottom"):
            self.expose(self.board.interface(face), face)

    # -- the dual-action one-liner -----------------------------------------

    def place(
        self,
        component: ElectronicComponent,
        ref: str,
        x: float,
        y: float,
        rotation: float = 0.0,
        side: str = "top",
    ) -> "PCB":
        """Place ``component`` at ``(x, y)`` rotated ``rotation`` degrees
        (counter-clockwise seen from the top) on ``side`` ("top"/"bottom").

        One placement pose drives both halves of the job, as a single
        foundation ``Connection``:

        1. **board** — registers anchor ``place_<ref>`` on :attr:`board`, and
           a ``PartModifier`` paints/drills the footprint at pad anchors
           offset from it; and
        2. **assembly** — a ``RigidJoint`` from that same board anchor seats
           the component's ``seat`` anchor, in the ``Components`` sub-assembly.

        Connector ports of the component are re-exported as ``port_<ref>``.
        Bottom-side parts are flipped over their X axis, so their land pattern
        is mirrored and the rotation still applies. Returns ``self`` so calls
        can be chained. Raises :class:`PlacementError` for a duplicate ``ref``,
        a bad ``side`` or a component that is already placed.
        """
        if not hasattr(component, "footprint"):
            raise PlacementError(
                f"{type(component).__name__} has no footprint(); subclass "
                "ElectronicComponent or decorate it with @footprint(...)"
            )
        if any(p.component is component for p in self.placements):
            raise PlacementError(
                f"{type(component).__name__} instance is already placed as "
                f"{next(p.ref for p in self.placements if p.component is component)!r}; "
                "build a new instance per reference designator"
            )
        fp: Footprint = component.footprint()

        # The one placement anchor: the land pattern hangs off it, and the
        # body is jointed to it. The joint lives in the Components
        # sub-assembly but parents on the sibling board's anchor (foundation
        # resolves it through the PCB, their common ancestor).
        on_board = self.board.add_placement_anchor(ref, x, y, rotation, side)
        # A part rests on its copper lands, not in them.
        on_lands = on_board
        if self.board.show_pads and fp.pads:
            on_lands = on_board.offset(
                [0.0, 0.0, DEFAULT_COPPER_THICKNESS], name=f"lands_{ref}"
            )
        self._components_asm.add_connection(
            Connection(
                name=ref,
                joint=RigidJoint(
                    parent_anchor=on_lands, child_anchor=seat_anchor(component)
                ),
                modifiers=[
                    PartModifier(
                        anchor=on_board,
                        operations=self.board.footprint_operations(fp, on_board),
                    )
                ],
            )
        )

        self.placements.append(Placement(component, ref, x, y, rotation, side))
        self._export_ports(component, ref)
        return self

    def _placed_tf(self, component: Any) -> tuple[list[float], list[float]]:
        """(t, q) of a placed component's frame in PCB coordinates."""
        for root in self._components_asm.components:
            if (
                root is component
                or getattr(root, _SOURCE_COMPONENT_ATTR, None) is component
            ):
                return list(root.frame.position), list(root.frame.quaternion)
        raise PlacementError(f"{type(component).__name__} is not placed on this board")

    def _export_ports(self, component: Any, ref: str) -> None:
        ports = [
            n
            for n in getattr(component, "interfaces", None) or []
            if n.type.value == "ConnectorPort"
        ]
        if not ports:
            return
        part_t, part_q = self._placed_tf(component)
        for node in ports:
            local = tf_relative_to_frame(node.anchor.frame, [component.frame])
            t, q = compose_tf(part_t, part_q, *local)
            name = (
                f"port_{ref}"
                if len(ports) == 1
                else f"port_{ref}_{node.anchor.name.value}"
            )
            anchor = self.add_anchor(make_anchor(name, t, q))
            self._ports[name] = self.add_interface(node.spec, anchor, group="ports")

    # -- declarative construction ------------------------------------------

    @classmethod
    def from_placements(
        cls,
        width: float,
        height: float,
        placements: list[Placement],
        thickness: float = DEFAULT_BOARD_THICKNESS,
        color: str = "green",
        name: str = "PCB",
    ) -> "PCB":
        """Build a fully-populated board from a list of placements."""
        board = cls(width, height, thickness=thickness, color=color, name=name)
        for p in placements:
            board.place(p.component, p.ref, p.x, p.y, p.rotation, p.side)
        return board

    # -- mounting holes -----------------------------------------------------

    def mounting_hole(
        self, x: float, y: float, diameter: float = 3.2, screw: str | None = None
    ) -> "PCB":
        """Drill a mounting hole (default M3 clearance) and expose its
        ``ScrewHole`` interfaces ``mount_<n>`` (top, group ``mount``) and
        ``mount_<n>_under`` (underside, group ``mount_under``)."""
        top, under = self.board.add_mount(x, y, diameter, screw)
        self.expose(top, top.anchor.name.value, group="mount")
        self.expose(under, under.anchor.name.value, group="mount_under")
        return self

    def mounting_holes_rect(
        self, inset_x: float, inset_y: float, diameter: float = 3.2
    ) -> "PCB":
        """Drill four mounting holes inset from each corner of the board (an
        ``Anchor.linear_pattern`` grid off the board's ``top`` anchor)."""
        span_x = self.width - 2.0 * inset_x
        span_y = self.height - 2.0 * inset_y
        if span_x <= 0 or span_y <= 0:
            raise PlacementError(
                f"insets ({inset_x}, {inset_y}) leave no room on a {self.width} x {self.height} board"
            )
        corner = self.board.anchor("top").offset(
            [-span_x / 2.0, -span_y / 2.0, 0.0], name="mount_corner"
        )
        for edge in corner.linear_pattern(2, span_x, (1.0, 0.0, 0.0), name="mount"):
            for hole in edge.linear_pattern(2, span_y, (0.0, 1.0, 0.0)):
                t, _ = tf_relative_to_frame(hole.frame, [self.board.frame])
                self.mounting_hole(t[0], t[1], diameter)
        return self

    def castellated_row(
        self,
        edge: str,
        count: int,
        pitch: float,
        start: float,
        drill: float = 1.0,
        land: tuple[float, float] = (1.6, 2.0),
    ) -> "PCB":
        """A row of ``count`` castellated half holes on ``edge`` (``left``,
        ``right``, ``top`` or ``bottom`` of the board rectangle), ``pitch``
        apart, the first at coordinate ``start`` along the edge (Y for
        left/right, X for top/bottom). Raises :class:`PlacementError` for an
        unknown edge."""
        hw, hh = self.width / 2.0, self.height / 2.0
        edges = {
            "left": (lambda t: (-hw, t), (1.0, 0.0)),
            "right": (lambda t: (hw, t), (-1.0, 0.0)),
            "bottom": (lambda t: (t, -hh), (0.0, 1.0)),
            "top": (lambda t: (t, hh), (0.0, -1.0)),
        }
        if edge not in edges:
            raise PlacementError(f"edge must be one of {list(edges)}, got {edge!r}")
        at, inward = edges[edge]
        sign = -1.0 if edge in ("left", "right") else 1.0
        for i in range(int(count)):
            x, y = at(start + sign * i * pitch)
            self.board.add_castellation(x, y, drill, land, inward)
        return self

    # -- interfaces ----------------------------------------------------------

    def port(self, ref: str) -> Any:
        """The ``ConnectorPort`` interface exported for component ``ref``."""
        name = f"port_{ref}"
        if name in self._ports:
            return self._ports[name]
        matches = [v for k, v in self._ports.items() if k.startswith(name + "_")]
        if len(matches) == 1:
            return matches[0]
        raise KeyError(
            f"no port for {ref!r} (ports: {sorted(self._ports) or '<none>'})"
        )

    @property
    def ports(self) -> dict[str, Any]:
        """``{"port_<ref>": interface}`` of every placed connector."""
        return dict(self._ports)

    def through_holes(self) -> list[tuple[float, float, float]]:
        """``(x, y, drill)`` in board coordinates of every through-hole pad of
        a top-side part: where its legs stick out under the board."""
        out = []
        for p in self.placements:
            if p.side != "top":
                continue
            a = math.radians(p.rotation)
            c, s = math.cos(a), math.sin(a)
            for pad in p.component.footprint().pads:
                if pad.is_through_hole:
                    x, y = p.x + c * pad.x - s * pad.y, p.y + s * pad.x + c * pad.y
                    out.append((x, y, pad.drill))
        return out

    # -- design checks ------------------------------------------------------

    def courtyard_box(self, placement: Placement) -> tuple[float, float, float, float]:
        """Axis-aligned ``(x0, x1, y0, y1)`` of a placement's courtyard on
        the board (the rotated courtyard's bounding box)."""
        cw, ch = placement.component.footprint().courtyard
        t = math.radians(placement.rotation)
        c, s = abs(math.cos(t)), abs(math.sin(t))
        w, h = cw * c + ch * s, cw * s + ch * c
        return (
            placement.x - w / 2.0,
            placement.x + w / 2.0,
            placement.y - h / 2.0,
            placement.y + h / 2.0,
        )

    def layout_issues(self) -> list[dict[str, Any]]:
        """Layout problems of the placements, as check issues:

        * ``layout.off_board`` (error) — a part whose centre lies outside the
          board outline's bounding box;
        * ``layout.collision`` (warning) — two parts on the same side whose
          courtyards overlap by more than half of the smaller one (a real
          collision, not two courtyards touching; a part raised on stacking
          connectors, ``seat_offset_z > 0``, clears what is under it);
        * ``layout.board_thickness`` (error) — a mid-mount part designed for
          another board thickness (its body would not fit the board slot).
        """
        from cadbuildr.foundation.checks import issue

        found: list[dict[str, Any]] = []
        hw, hh = self.width / 2.0, self.height / 2.0
        for p in self.placements:
            if abs(p.x) > hw + 1e-6 or abs(p.y) > hh + 1e-6:
                found.append(
                    issue(
                        "error",
                        "layout.off_board",
                        f"{p.ref} at ({p.x:g}, {p.y:g}) is off the "
                        f"{self.width:g} x {self.height:g} board",
                        components=[p.ref],
                        fix="move it inside the board outline",
                    )
                )
            need = getattr(p.component, "board_thickness", None)
            if need is not None and abs(float(need) - float(self.thickness)) > 1e-6:
                found.append(
                    issue(
                        "error",
                        "layout.board_thickness",
                        f"{p.ref} ({type(p.component).__name__}) is a mid-mount part "
                        f"for a {need:g} mm board, this board is {self.thickness:g} mm",
                        components=[p.ref],
                        fix=f"use a {need:g} mm board or a top-mount part",
                    )
                )
        boxes = [(p, self.courtyard_box(p)) for p in self.placements]
        for i, (pa, a) in enumerate(boxes):
            for pb, b in boxes[i + 1 :]:
                if pa.side != pb.side:
                    continue
                # a module riding on stacking connectors clears what is under it
                if any(
                    float(getattr(q.component, "seat_offset_z", 0.0) or 0.0) > 0.0
                    for q in (pa, pb)
                ):
                    continue
                ox = min(a[1], b[1]) - max(a[0], b[0])
                oy = min(a[3], b[3]) - max(a[2], b[2])
                if ox <= 0 or oy <= 0:
                    continue
                smaller = min(
                    (a[1] - a[0]) * (a[3] - a[2]), (b[1] - b[0]) * (b[3] - b[2])
                )
                if smaller > 0 and ox * oy > 0.5 * smaller:
                    found.append(
                        issue(
                            "warning",
                            "layout.collision",
                            f"{pa.ref} and {pb.ref} overlap ({ox:.1f} x {oy:.1f} mm)",
                            components=[pa.ref, pb.ref],
                            fix="move one of them",
                        )
                    )
        return found

    def __checks__(self) -> list[dict[str, Any]]:
        """Library checks (foundation ``__checks__`` hook): see
        :meth:`layout_issues`."""
        return self.layout_issues()

    # -- bill of materials --------------------------------------------------

    def bom(self) -> list[BomLine]:
        """The placement list as a flat, serialisable bill of materials."""
        return [
            BomLine(
                ref=p.ref,
                component=type(p.component).__name__,
                footprint=p.component.footprint().name,
                x=p.x,
                y=p.y,
                rotation=p.rotation,
                side=p.side,
                value=_value_of(p.component),
                package=str(getattr(p.component, "package", "") or ""),
            )
            for p in self.placements
        ]

    def bom_table(self) -> list[dict[str, Any]]:
        """BOM grouped by (component, value, footprint) with quantities and
        refs — the shape a purchasing list / ``cadbuildr-bom`` wants."""
        groups: dict[tuple, dict[str, Any]] = {}
        for line in self.bom():
            key = (line.component, line.value, line.footprint)
            g = groups.setdefault(
                key,
                {
                    "component": line.component,
                    "value": line.value,
                    "footprint": line.footprint,
                    "qty": 0,
                    "refs": [],
                },
            )
            g["qty"] += 1
            g["refs"].append(line.ref)
        return list(groups.values())


__all__ = ["PCB", "Placement", "BomLine", "Components"]
