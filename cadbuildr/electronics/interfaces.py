"""Electronics interface types and their mate rules.

Foundation's core vocabulary covers the mechanical side (a board's mounting
holes are plain ``ScrewHole``\\s, its faces ``PlaneFace``\\s); these types add
what only electronics needs:

* ``ConnectorPort(kind, width, height)`` — the mouth of a connector (USB,
  RJ45, barrel jack, JST...): anchor at the opening centre, **+Z out of the
  mouth** (the way the cable comes in), +X along the opening width, +Y up.
* ``PanelCutout(kind, width, height)`` — an opening in an enclosure wall or
  panel, +Z out of the panel. ``PanelCutout`` <-> ``ConnectorPort`` is a
  **slider** along +Z (same direction, no flip): the connector may sit
  anywhere along the opening axis, but must be centred on it — so a
  loop-closing ``connect`` checks that a cutout really lines up with its port.
* ``HeaderPins(rows, positions, pitch)`` / ``HeaderSocket(rows, positions,
  pitch)`` — the plastic top of a male pin header and the face of a female
  socket: rigid, face to face, same rows / positions / pitch (stack a shield
  on a board, plug a module into a socket).
"""

from __future__ import annotations

from cadbuildr.foundation.interfaces import Interface, mate_rule


class ConnectorPort(Interface):
    """Mouth of a connector (+Z out of the opening, +X along its width)."""

    PARAMS = ("kind", "width", "height")
    ROLE = "female"


class PanelCutout(Interface):
    """An opening in a wall or panel a connector shows through (+Z out of the panel)."""

    PARAMS = ("kind", "width", "height")
    ROLE = "male"


class HeaderPins(Interface):
    """Top of a male pin header's plastic (+Z along the pins)."""

    PARAMS = ("rows", "positions", "pitch")
    ROLE = "male"


class HeaderSocket(Interface):
    """Entry face of a female header socket (+Z out of the socket)."""

    PARAMS = ("rows", "positions", "pitch")
    ROLE = "female"


@mate_rule(PanelCutout, ConnectorPort, joint="slider", flip=False)
def port_in_cutout(cutout, port, ctx):
    """A connector mouth seen through a panel opening (centred, free along the axis)."""
    if cutout.kind and port.kind:
        ctx.require(
            str(cutout.kind) == str(port.kind),
            f"cutout for {cutout.kind!r} cannot take a {port.kind!r} port",
        )
    for dim in ("width", "height"):
        a, b = getattr(cutout, dim), getattr(port, dim)
        if a is not None and b is not None:
            ctx.require(
                float(a) + 1e-6 >= float(b),
                f"cutout {dim} {a} mm is smaller than the {port.kind} port ({b} mm)",
            )
    return None


@mate_rule(HeaderPins, HeaderSocket, equal=["rows", "positions", "pitch"])
def pins_in_socket(pins, socket, ctx):
    """A male header plugged into a matching female socket."""
    return None


__all__ = [
    "ConnectorPort",
    "PanelCutout",
    "HeaderPins",
    "HeaderSocket",
]
