"""The bare PCB substrate as a foundation ``Part``.

The board is a flat FR-4 slab extruded from ``z = 0`` (bottom) to
``z = thickness`` (top copper). Everything that lands on it is located by an
**anchor** (+Z = outward face normal, the foundation convention):

* ``top`` / ``bottom`` — the two faces, at the board centre;
* ``place_<ref>`` — one per placed component, on the component's side, rotated
  to the placement angle (see :meth:`PCBBoard.add_placement_anchor`).

Copper lands and drills are anchor-driven: each pad is an offset of its
placement anchor, painted with a thin extrusion and drilled with a foundation
``Hole`` that enters at the pad and goes clean through. The same placement
pose seats the 3D body (``PCB.place``), so holes and body cannot drift apart —
on either side of the board, at any rotation.
"""

from __future__ import annotations

import math
from typing import Any

from cadbuildr.foundation import (
    Circle,
    Extrusion,
    Hole,
    Line,
    Part,
    Point,
    Polygon,
    Rectangle,
    Sketch,
    anchor_plane,
    make_anchor,
)

from cadbuildr.foundation.interfaces import PlaneFace, ScrewHole

from .constants import (
    BOARD_COLOR_CHOICES,
    COLORS,
    DEFAULT_BOARD_THICKNESS,
    DEFAULT_COPPER_THICKNESS,
    screw_for_hole,
)
from .errors import PlacementError
from .footprint import Footprint

SIDES = ("top", "bottom")

# Through-cuts start and end this far proud of the faces, so they are
# unambiguously through holes regardless of floating-point board thickness.
_DRILL_MARGIN = 0.1


def placement_pose(
    x: float, y: float, rotation_deg: float, side: str, thickness: float
) -> dict[str, Any]:
    """``make_anchor`` arguments for a component placed at ``(x, y)``.

    The anchor sits on the component's face of the board with +Z pointing out
    of that face, and its +X turned ``rotation_deg`` counter-clockwise *as seen
    from the top*. On the bottom side +Z points down, which flips the part over
    its own X axis: its land pattern is mirrored (local +Y lands at board -Y
    for ``rotation=0``), exactly what a part mounted underneath needs.
    """
    if side not in SIDES:
        raise PlacementError(f"side must be 'top' or 'bottom', got {side!r}")
    theta = math.radians(rotation_deg)
    x_axis = (math.cos(theta), math.sin(theta), 0.0)
    if side == "top":
        return dict(position=(x, y, thickness), z_axis=(0.0, 0.0, 1.0), x_axis=x_axis)
    return dict(position=(x, y, 0.0), z_axis=(0.0, 0.0, -1.0), x_axis=x_axis)


class PCBBoard(Part):
    """A rectangular printed-circuit board.

    The origin sits at the board centre, on the bottom face. Components are
    placed through ``PCB.place`` (which calls :meth:`add_placement_anchor` and
    :meth:`footprint_operations`); :meth:`drill` cuts a single mounting hole.
    """

    def __init__(
        self,
        width: float,
        height: float,
        thickness: float = DEFAULT_BOARD_THICKNESS,
        color: str = "green",
        corner_radius: float = 0.0,
        show_pads: bool = True,
        outline: list[tuple[float, float]] | None = None,
    ):
        super().__init__()
        self.width = width
        self.height = height
        self.thickness = thickness
        self.corner_radius = corner_radius
        self.show_pads = show_pads
        self._hex = BOARD_COLOR_CHOICES.get(color, color)
        self._outline_vertices: list[tuple[float, float]] | None = outline
        self._mount_names: list[str] = []

        self._build_substrate()
        self._add_face_anchors()
        self.paint(self._hex)

    # -- geometry -----------------------------------------------------------

    def _build_substrate(self) -> None:
        sketch = Sketch(self.xy())
        if self._outline_vertices:
            pts = [Point(sketch, x, y) for x, y in self._outline_vertices]
            lines = [
                Line(p1=pts[i], p2=pts[(i + 1) % len(pts)]) for i in range(len(pts))
            ]
            outline = Polygon(lines=lines)
        else:
            outline = Rectangle.from_center_and_sides(
                sketch.origin, self.width, self.height
            )
        self.add_operation(Extrusion(outline, self.thickness))

    @property
    def top_z(self) -> float:
        return self.thickness

    # -- anchors ------------------------------------------------------------

    def _add_face_anchors(self) -> None:
        top = self.add_anchor(make_anchor("top", (0.0, 0.0, self.thickness)))
        bottom = self.add_anchor(make_anchor("bottom", z_down=True))
        # Both faces sit flat on a plate / shelf / standoff tops (PlaneFace).
        self.add_interface(PlaneFace(name="top"), top)
        self.add_interface(PlaneFace(name="bottom"), bottom)

    def add_placement_anchor(
        self, ref: str, x: float, y: float, rotation_deg: float = 0.0, side: str = "top"
    ) -> Any:
        """Register ``place_<ref>``: the pose a component is placed at (see
        :func:`placement_pose`). Raises :class:`PlacementError` if ``ref`` is
        already placed."""
        name = f"place_{ref}"
        if any(a.name.value == name for a in self.anchors):
            raise PlacementError(
                f"ref {ref!r} is already placed on this board; reference designators must be unique"
            )
        pose = placement_pose(x, y, rotation_deg, side, self.thickness)
        return self.add_anchor(make_anchor(name, **pose))

    # -- mounting holes ----------------------------------------------------

    @property
    def mounts(self) -> list[str]:
        """Names of the mounting holes drilled so far (``mount_1``...)."""
        return list(self._mount_names)

    def add_mount(
        self, x: float, y: float, diameter: float = 3.2, screw: str | None = None
    ) -> tuple[Any, Any]:
        """Drill a mounting hole at ``(x, y)`` and give it two ``ScrewHole``
        interfaces: ``mount_<n>`` on the top face (group ``mount``: a screw
        head lands on it) and ``mount_<n>_under`` on the underside (group
        ``mount_under``: a standoff or boss face lands on it). ``screw``
        defaults to the largest metric size the hole passes."""
        mounts = self._mount_names
        name = f"mount_{len(mounts) + 1}"
        size = screw or screw_for_hole(diameter)
        top = self.add_anchor(make_anchor(name, (x, y, self.thickness)))
        under = self.add_anchor(make_anchor(f"{name}_under", (x, y, 0.0), z_down=True))
        self.add_operations(self.drill_operations(top, diameter))
        spec = dict(size=size, depth=self.thickness, drilled=True)
        top_node = self.add_interface(ScrewHole(**spec), top, group="mount")
        under_node = self.add_interface(ScrewHole(**spec), under, group="mount_under")
        mounts.append(name)
        return top_node, under_node

    # -- drilling / footprints ---------------------------------------------

    def drill_operations(self, anchor: Any, diameter: float) -> list[Any]:
        """A round through hole entering the board at ``anchor`` (on a face,
        +Z out of it) — as operations, for a ``PartModifier`` or
        ``add_operations``."""
        return [
            Hole(
                anchor,
                diameter / 2.0,
                self.thickness + _DRILL_MARGIN,
                other_depth=-_DRILL_MARGIN,
            )
        ]

    def drill(self, x: float, y: float, diameter: float) -> "PCBBoard":
        """Cut a single round hole clean through the board at ``(x, y)``."""
        at = self.anchor("top").offset([x, y, 0.0], name="drill")
        self.add_operations(self.drill_operations(at, diameter))
        return self

    def footprint_operations(self, footprint: Footprint, anchor: Any) -> list[Any]:
        """Copper lands + drills for ``footprint`` placed at ``anchor``.

        Each pad is ``anchor`` offset by the pad position in the footprint's
        own frame, so the pattern rotates (and, on the bottom side, mirrors)
        with the anchor. Surface-mount pads only paint; they never touch the
        board outline.

        Order matters: lands are painted **before** the holes are drilled, so
        the through-cut punches through both the board *and* the copper land,
        leaving a real annular pad with an open hole.
        """
        pad_anchors = [
            (pad, anchor.offset([pad.x, pad.y, 0.0], name=f"pad_{pad.name or i}"))
            for i, pad in enumerate(footprint.pads)
        ]
        ops: list[Any] = []
        if self.show_pads:
            for pad, at in pad_anchors:
                sketch = Sketch(anchor_plane(at))
                land = Circle(sketch.origin, pad.effective_pad_diameter() / 2.0)
                ops.append(Extrusion(land, DEFAULT_COPPER_THICKNESS))
        for pad, at in pad_anchors:
            if pad.is_through_hole:
                ops.extend(self.drill_operations(at, pad.drill))
        return ops


class RoundedPCBBoard(PCBBoard):
    """Convenience board with a default 3 mm corner radius for nicer outlines.

    (Corner rounding is approximated by the base rectangle for now; the radius
    is recorded for downstream silkscreen / outline tooling.)
    """

    def __init__(self, width: float, height: float, **kwargs):
        kwargs.setdefault("corner_radius", 3.0)
        super().__init__(width, height, **kwargs)


__all__ = [
    "PCBBoard",
    "RoundedPCBBoard",
    "placement_pose",
    "COLORS",
    "BOARD_COLOR_CHOICES",
]
