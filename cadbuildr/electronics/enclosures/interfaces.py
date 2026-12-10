"""Enclosure interface types and their mate rules.

Producers (boards, battery holders, displays) describe what an enclosure
must respect; the enclosure binds the matching interface on its walls and
**loop-checks** every pair with ``assembly.connect`` — a moved connector or
mounting hole fails loudly instead of leaving a misaligned cutout.

* ``ConnectorPort(kind, width, height)`` — mouth of a connector (+Z out of
  the mouth, +X along its width). ``PanelCutout`` <-> ``ConnectorPort`` is a
  slider along +Z: the connector may sit anywhere along the opening axis but
  must be centred on it, and the cutout must be at least as big.
  Both come from ``cadbuildr.electronics.interfaces`` when the installed
  electronics release ships them (same names, same rule); otherwise the local
  definitions below are used.
* ``PanelFeature(kind, width, height)`` — something seen or pressed through a
  panel (button actuator, LED, display area), +Z toward the panel;
  ``PanelWindow`` is the opening a lid gets for it (same slider rule).
* ``GlandHole(thread, wall)`` (wall hole, +Z out of the wall) <->
  ``GlandSeat(thread, max_wall)`` (underside of a cable-gland flange, +Z along
  the thread into the wall): rigid, face to face, same thread, wall not
  thicker than the gland thread reaches.
* ``VentHole(size, wall)`` <-> ``VentSeat(size)``: a screw-in membrane
  vent in its wall hole (rigid, face to face, same size).
* ``DinRailTop(profile)`` (front face of a DIN rail, +X along the rail) <->
  ``DinClip(profile)`` (back of a DIN-rail device): planar, the device
  slides along the rail (``dx``).
"""

from __future__ import annotations

from cadbuildr.foundation.interfaces import Interface, mate_rule

try:  # electronics >= the interface release owns the port vocabulary
    from cadbuildr.electronics.interfaces import (  # type: ignore[import-not-found]
        ConnectorPort,
        PanelCutout,
    )

    PORTS_FROM_ELECTRONICS = True
except ImportError:  # pragma: no cover - depends on the installed electronics
    PORTS_FROM_ELECTRONICS = False

    class ConnectorPort(Interface):  # type: ignore[no-redef]
        """Mouth of a connector (+Z out of the opening, +X along its width)."""

        PARAMS = ("kind", "width", "height")
        ROLE = "female"

    class PanelCutout(Interface):  # type: ignore[no-redef]
        """An opening in a wall or panel a connector shows through (+Z out of the panel)."""

        PARAMS = ("kind", "width", "height")
        ROLE = "male"

    @mate_rule(PanelCutout, ConnectorPort, joint="slider", flip=False)
    def port_in_cutout(cutout, port, ctx):
        """A connector mouth seen through a panel opening (centred, free along the axis)."""
        _opening_fits(cutout, port, ctx)
        return None


def _opening_fits(opening, thing, ctx) -> None:
    if opening.kind and thing.kind:
        ctx.require(
            str(opening.kind) == str(thing.kind),
            f"opening for {opening.kind!r} cannot take a {thing.kind!r}",
        )
    for dim in ("width", "height"):
        a, b = getattr(opening, dim), getattr(thing, dim)
        if a is not None and b is not None:
            ctx.require(
                float(a) + 1e-6 >= float(b),
                f"opening {dim} {a} mm is smaller than the {thing.kind} ({b} mm)",
            )


class PanelFeature(Interface):
    """A button actuator, LED or display area seen through a panel (+Z toward
    the panel, +X along ``width``)."""

    PARAMS = ("kind", "width", "height")
    ROLE = "female"


class PanelWindow(Interface):
    """Opening in a lid / panel for a ``PanelFeature`` (+Z out of the panel)."""

    PARAMS = ("kind", "width", "height")
    ROLE = "male"


@mate_rule(PanelWindow, PanelFeature, joint="slider", flip=False)
def feature_in_window(window, feature, ctx):
    """A button / LED / display seen through a panel opening (centred, free along the axis)."""
    _opening_fits(window, feature, ctx)
    return None


class GlandHole(Interface):
    """A wall hole for a cable gland (+Z out of the wall's outer face)."""

    PARAMS = ("thread", "wall")
    ROLE = "female"
    AXISYMMETRIC = True


class GlandSeat(Interface):
    """Underside of a cable-gland flange (+Z along the thread, into the wall)."""

    PARAMS = ("thread", "max_wall")
    ROLE = "male"
    AXISYMMETRIC = True


@mate_rule(GlandSeat, GlandHole, equal=["thread"])
def gland_in_wall(seat, hole, ctx):
    """A cable gland through a wall hole of its thread size."""
    if seat.max_wall is not None and hole.wall is not None:
        ctx.require(
            float(hole.wall) <= float(seat.max_wall) + 1e-6,
            f"wall {hole.wall} mm is thicker than the {seat.thread} gland thread "
            f"reaches ({seat.max_wall} mm)",
        )
    return None


class VentHole(Interface):
    """A wall hole for a screw-in membrane vent (+Z out of the wall's outer face)."""

    PARAMS = ("size", "wall")
    ROLE = "female"
    AXISYMMETRIC = True


class VentSeat(Interface):
    """Underside of a membrane vent (+Z along its thread, into the wall)."""

    PARAMS = ("size",)
    ROLE = "male"
    AXISYMMETRIC = True


@mate_rule(VentSeat, VentHole, equal=["size"])
def vent_in_wall(seat, hole, ctx):
    """A membrane vent screwed into a wall hole of its size."""
    return None


class DinRailTop(Interface):
    """Front face of a DIN rail (+Z out of the rail, +X along it)."""

    PARAMS = ("profile",)
    ROLE = "female"


class DinClip(Interface):
    """Back of a DIN-rail mounted device (+Z out of the back, toward the rail)."""

    PARAMS = ("profile",)
    ROLE = "male"


@mate_rule(DinClip, DinRailTop, joint="planar", equal=["profile"])
def clip_on_rail(clip, rail, ctx):
    """A DIN-rail device clipped on a rail: slides along it (dx)."""
    return None


__all__ = [
    "ConnectorPort",
    "PanelCutout",
    "PanelFeature",
    "PanelWindow",
    "GlandHole",
    "GlandSeat",
    "VentHole",
    "VentSeat",
    "DinRailTop",
    "DinClip",
    "PORTS_FROM_ELECTRONICS",
]
