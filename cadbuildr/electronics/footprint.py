"""The footprint system — the single source of truth that ties a 3D component
body to the land pattern it needs on the PCB.

The whole point of this module is to make placement **non error-prone**. A
classic source of bugs in PCB design is the board and the populated assembly
drifting apart: you move a connector in the 3D model but forget to move (or
resize) the holes that were drilled for it, or vice-versa. Here a component and
its holes are described **once**, in the same place, and a single call wires up
*both* sides:

    pcb.place(PinHeader(rows=1, positions=8), ref="J1", x=20, y=5)

That one line:

1. registers a board anchor ``place_J1`` at that pose,
2. cuts the header's drill pattern into the board ``Part`` at pad anchors
   offset from it (the *footprint*), and
3. joins the header's :func:`seat_anchor` to it with a ``RigidJoint``.

Holes and body both hang off the one placement anchor, so they can never
disagree.

Two ways to attach a footprint to a component:

* subclass :class:`ElectronicComponent` and implement ``footprint()``; or
* decorate any ``Part`` with :func:`footprint` to attach a static land pattern.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from cadbuildr.foundation import Part, make_anchor

from .constants import COLORS


@dataclass
class Pad:
    """A single connection point of a footprint, in the footprint's local frame
    (millimetres, origin at the part's reference point, +Z out of the board).

    A *through-hole* pad has ``drill > 0`` and punches a hole clean through the
    board. A *surface-mount* pad has ``drill == 0`` and only paints copper — it
    never modifies the board outline, which is exactly what we want for SMD.
    """

    x: float
    y: float
    drill: float = 0.0  # >0 → through-hole; 0 → SMD land
    pad_diameter: float = 0.0  # copper ring / land size (0 → auto from drill)
    name: str = ""  # optional pin name (e.g. "VCC", "1")

    @property
    def is_through_hole(self) -> bool:
        return self.drill > 0.0

    def effective_pad_diameter(self) -> float:
        if self.pad_diameter > 0.0:
            return self.pad_diameter
        if self.drill > 0.0:
            return self.drill + 0.9  # sensible annular ring
        return 1.5


@dataclass
class Footprint:
    """The land pattern for one component: where its pads sit and how big the
    holes are. Defined once and reused by the component, the board and the BOM.
    """

    name: str
    pads: list[Pad] = field(default_factory=list)
    # Courtyard = keep-out bounding box (width, height) for sanity / overlap
    # checks and silkscreen. Purely informational; never drilled.
    courtyard: tuple[float, float] = (0.0, 0.0)
    # Rectangular board cut-outs ``(cx, cy, w, h)`` in the footprint frame:
    # the slot a mid-mount connector's body drops into. Cut through.
    cutouts: list[tuple[float, float, float, float]] = field(default_factory=list)

    @property
    def is_surface_mount(self) -> bool:
        return all(not p.is_through_hole for p in self.pads)


# Convenience builders for the land patterns we use over and over. -----------


def grid_pads(
    rows: int,
    cols: int,
    pitch_x: float,
    pitch_y: float,
    drill: float,
    pad_diameter: float = 0.0,
) -> list[Pad]:
    """A ``rows × cols`` grid of identical pads, centred on the origin."""
    pads: list[Pad] = []
    x0 = -(cols - 1) * pitch_x / 2.0
    y0 = -(rows - 1) * pitch_y / 2.0
    n = 1
    for r in range(rows):
        for c in range(cols):
            pads.append(
                Pad(
                    x=x0 + c * pitch_x,
                    y=y0 + r * pitch_y,
                    drill=drill,
                    pad_diameter=pad_diameter,
                    name=str(n),
                )
            )
            n += 1
    return pads


def two_pad(spacing: float, drill: float, pad_diameter: float = 0.0) -> list[Pad]:
    """Two pads on the X axis ``spacing`` apart — axial parts, LEDs, caps."""
    return [
        Pad(-spacing / 2.0, 0.0, drill=drill, pad_diameter=pad_diameter, name="1"),
        Pad(spacing / 2.0, 0.0, drill=drill, pad_diameter=pad_diameter, name="2"),
    ]


class ElectronicComponent(Part):
    """Base class for every PCB part in the library.

    A component is a normal foundation ``Part`` (so it carries real 3D
    geometry) that additionally knows its own :class:`Footprint`. Subclasses
    build their body in ``__init__`` and implement :meth:`footprint`.

    ``seat_offset_z`` is the height of the part's local origin above the top
    copper of the board (usually 0 — the body sits *on* the board and its leads
    extend down through the holes).
    """

    seat_offset_z: float = 0.0

    def footprint(self) -> Footprint:  # pragma: no cover - abstract
        raise NotImplementedError(f"{type(self).__name__} must implement footprint().")

    # -- anchors + interfaces shared by the catalogue ----------------------

    def add_port(
        self,
        kind: str,
        width: float,
        height: float,
        position: tuple[float, float, float],
        outward: tuple[float, float, float],
        name: str = "port",
    ) -> Any:
        """Anchor + ``ConnectorPort`` interface at a connector mouth.

        ``position`` is the centre of the opening in the part frame,
        ``outward`` the direction a cable comes in from (the anchor's +Z).
        +X runs along the opening width (horizontal), +Y is up from the board.
        A ``PCB`` re-exports every port as ``port_<ref>`` so enclosures and
        cables can align to it.
        """
        from .interfaces import ConnectorPort

        up = (0.0, 0.0, 1.0)
        ox, oy, oz = outward
        if abs(oz) > 0.9:  # vertical port (e.g. a header): X along part +X
            x_axis = (1.0, 0.0, 0.0)
        else:  # horizontal: X = up × outward
            x_axis = (up[1] * oz - up[2] * oy, up[2] * ox - up[0] * oz, 0.0)
        anchor = self.add_anchor(
            make_anchor(name, position, z_axis=outward, x_axis=x_axis)
        )
        self.add_interface(
            ConnectorPort(kind=kind, width=width, height=height), anchor, group="ports"
        )
        return anchor

    def add_seat(self) -> "ElectronicComponent":
        """Create the ``seat`` anchor now (so manifests list it); call at the
        end of a component's ``__init__``."""
        seat_anchor(self)
        return self


def footprint(
    fp: Footprint | Callable[[Part], Footprint], *, seat_offset_z: float = 0.0
):
    """Decorator that attaches a footprint to any ``Part`` subclass.

    Use it when a part does not derive from :class:`ElectronicComponent` but you
    still want it placeable with the dual-action ``PCB.place`` one-liner::

        @footprint(Footprint("CONN", pads=two_pad(5.0, drill=1.0)))
        class MyConnector(Part):
            ...

    ``fp`` may be a ready-made :class:`Footprint` or a callable taking the
    instance (for footprints that depend on instance parameters).
    """

    def decorate(cls: type) -> type:
        def _footprint(self) -> Footprint:
            return fp(self) if callable(fp) else fp

        cls.footprint = _footprint  # type: ignore[attr-defined]
        if not hasattr(cls, "seat_offset_z"):
            cls.seat_offset_z = seat_offset_z  # type: ignore[attr-defined]
        return cls

    return decorate


SEAT_ANCHOR = "seat"


def seat_anchor(part: Part) -> Any:
    """The component's ``seat`` anchor: where it sits on the board.

    It lies on the board face (``seat_offset_z`` below the part origin), with
    +Z pointing *out of the part* into the board — so a ``RigidJoint`` to a
    board placement anchor (+Z out of the board face, ``flip=True``) mates the
    two faces. Created on first use, so any placeable ``Part`` has one.
    """
    for anchor in part.anchors:
        if anchor.name.value == SEAT_ANCHOR:
            return anchor
    z = -float(getattr(part, "seat_offset_z", 0.0))
    return part.add_anchor(make_anchor(SEAT_ANCHOR, (0.0, 0.0, z), z_down=True))


# Re-export a copper colour helper for boards that want to tint their pads.
COPPER_COLOR = COLORS.copper
