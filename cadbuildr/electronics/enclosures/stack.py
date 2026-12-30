"""Stacked contents: a board with HATs / shields / daughter boards on spacers.

``Stack(base, layer, ..., gap=11)`` grounds ``base`` and puts each layer on
F-F spacers between the matching mounting holes of the board below and the
layer (the hole patterns must be congruent — a HAT on a Pi, a shield's
holes on an Uno). The stack is then **one content item** for an enclosure:

* ``bottom`` and the base's ``mount_<n>_under`` holes are re-exported (the
  enclosure puts its bosses / spacers under the base);
* every layer's connector ports are re-exported as ``L<i>_<port>`` (group
  ``ports``) — cutouts land on the walls they face, at their real height;
* the top layer's panel features (LEDs, buttons, displays) are re-exported
  (``L<i>_<feature>``, group ``features``); lower ones are covered;
* screws go into the top layer's holes; the base's top holes carry spacers.
"""

from __future__ import annotations

from typing import Any, List, Optional, Sequence

import numpy as np

from cadbuildr.stdlib.choices import pick
from cadbuildr.foundation import Assembly
from cadbuildr.foundation.compute_functions import tf_in_component
from cadbuildr.foundation.library import Num, OneOf
from cadbuildr.electronics._library import (
    assembly,
)  # ids electronics.enclosures:<Class>

from .contents import _in_group, ensure_board_interfaces
from .errors import ContentsError
from .hardware import SPACERS, Spacer
from .styles.base import din912, screw_length


def _xy(node: Any, frame_of: Any) -> np.ndarray:
    t, _ = tf_in_component(node.anchor.frame, frame_of)
    return np.array([float(t[0]), float(t[1])])


def _pairs(
    lower: List[Any], upper: List[Any], lo_owner: Any, up_owner: Any, tol: float = 0.3
):
    """Match the hole patterns of two boards (each in its own frame) up to a
    translation: returns [(lower_node, upper_node)]."""
    if len(lower) < 2 or len(upper) < 2:
        raise ContentsError("stacking needs at least two mounting holes on both boards")
    lp = [_xy(n, lo_owner) for n in lower]
    up = [_xy(n, up_owner) for n in upper]
    for i0, a0 in enumerate(lp):
        for j0, b0 in enumerate(up):
            shift = a0 - b0
            pairs = []
            for j, b in enumerate(up):
                match = [
                    i for i, a in enumerate(lp) if np.linalg.norm(b + shift - a) < tol
                ]
                if match:
                    pairs.append((lower[match[0]], upper[j]))
            if len(pairs) == len(upper) and len(pairs) >= 2:
                return pairs
    raise ContentsError(
        "the layer's mounting holes do not match the board below "
        f"({len(up)} holes vs {len(lp)}; patterns are not congruent)"
    )


class Stack(Assembly):
    """A board with layers on spacers, usable as one enclosure content.

    Args:
        base: the bottom board (it rests in the enclosure).
        layers: boards stacked above, in order.
        gap: spacer length between the top face of a board and the bottom of the next.
        screws: DIN 912 screws in the top layer's holes.
        name: assembly name.
    """

    def __init__(
        self,
        base: Any,
        *layers: Any,
        gap: float = 11.0,
        screws: bool = True,
        name: Optional[str] = None,
    ):
        super().__init__()
        self.name.value = name or "stack"
        if not layers:
            raise ContentsError("Stack needs at least one layer above the base")
        boards = [base, *layers]
        for b in boards:
            ensure_board_interfaces(b)
        self.boards = boards
        self.spacers: List[Any] = []
        self.ground(base)
        for k, (lower, upper) in enumerate(zip(boards, boards[1:]), start=1):
            tops = _in_group(lower, "mount")
            unders = _in_group(upper, "mount_under")
            pairs = _pairs(tops, unders, lower, upper)
            for i, (hole, under) in enumerate(pairs):
                size = str(under.spec.size)
                if size not in SPACERS:
                    raise ContentsError(
                        f"no spacer for {size} holes (have {list(SPACERS)})"
                    )
                spacer = Spacer(size=size, length=float(gap), material="nylon")
                self.connect(
                    spacer.interface("bottom"), hole, name=f"spacer_{k}_{i + 1}"
                )
                # first spacer places the layer, the others close loops
                self.connect(under, spacer.interface("top"), name=f"layer_{k}_{i + 1}")
                self.spacers.append(spacer)
        self.screws: List[Any] = []
        if screws:
            for hole in _in_group(boards[-1], "mount"):
                screw = din912(
                    str(hole.spec.size),
                    screw_length(float(hole.spec.depth or 1.6), 4.0),
                )
                self.connect(screw.interface("head_seat"), hole)
                self.screws.append(screw)
        self._export(base, boards)

    def _export(self, base: Any, boards: Sequence[Any]) -> None:
        self.expose(base.interface("bottom"), "bottom")
        for node in _in_group(base, "mount_under"):
            self.expose(node, node.anchor.name.value, group="mount_under")
        last = len(boards) - 1
        for i, b in enumerate(boards):
            for node in b.interfaces:
                if node.type.value == "ConnectorPort" or (
                    i == last and node.type.value == "PanelFeature"
                ):
                    group = (
                        "ports" if node.type.value == "ConnectorPort" else "features"
                    )
                    self.expose(node, f"L{i}_{node.anchor.name.value}", group=group)


# --------------------------------------------------------------------------- #
# A HAT to stack on a Raspberry Pi
# --------------------------------------------------------------------------- #


def _pi_hat():
    from cadbuildr.electronics import PCB, LED, PinHeader, ScrewTerminal

    class PiHat(PCB):
        """Raspberry Pi HAT outline (65 x 56.5 mm), 2 x 20 header, 58 x 49
        M2.5 holes; ``terminals`` screw-terminal blocks on the -Y edge."""

        def __init__(self, terminals: int = 2):
            super().__init__(65.0, 56.5, color="purple", name="PiHat")
            self.place(PinHeader(positions=20, rows=2), ref="J-GPIO", x=0.0, y=24.3)
            for i in range(int(terminals)):
                self.place(
                    ScrewTerminal(positions=2),
                    ref=f"J-T{i + 1}",
                    x=-15.0 + i * 15.0,
                    y=-22.0,
                )
            self.place(LED("green"), ref="D-STAT", x=24.0, y=0.0)
            for x in (-29.0, 29.0):
                for y in (-24.5, 24.5):
                    self.mounting_hole(x, y, 2.75)

    return PiHat


PiHat = _pi_hat()
PiHat.__module__ = __name__


def _bases():
    from cadbuildr.electronics.boards._moved import installed

    return installed(("RaspberryPi",))


STACK_BASES = _bases()


@assembly(
    category="Enclosures",
    name="Raspberry Pi + HAT stack",
    standard="HAT on 11 mm M2.5 spacers",
    configurations={"Pi + HAT": dict(), "Pi + HAT, 4 terminals": dict(terminals=4)},
)
class PiHatStack(Stack):
    """A Raspberry Pi with a HAT on spacers — one content for an enclosure.

    Example::

        from cadbuildr.electronics.enclosures import PiHatStack

        PiHatStack()

    Other interfaces (default inputs, mm): ``mount_<n>_under`` ScrewHole (n = 1
    to 4), facing -Z; ``L0_port_J-PWR`` ConnectorPort at (-31.3, -29.2, 3.23),
    facing -Y; ``L0_port_J-HDMI0`` ConnectorPort at (-16.5, -29.4, 2.75),
    facing -Y; ``L0_port_J-HDMI1`` ConnectorPort at (-3, -29.4, 2.75), facing
    -Y; ``L0_port_J-AUDIO`` ConnectorPort at (11.5, -30, 4.1), facing -Y;
    ``L0_port_J-USB1`` ConnectorPort at (45.5, -19, 9.4), facing +X;
    ``L0_port_J-USB2`` ConnectorPort at (45.5, -1, 9.4), facing +X;
    ``L0_port_J-ETH`` ConnectorPort at (45.5, 17.75, 8.35), facing +X;
    ``L0_port_J-CAM`` ConnectorPort at (6.1, -16.5, 2.4), facing +X;
    ``L0_port_J-DISP`` ConnectorPort at (-36.4, 0, 2.4), facing +X;
    ``L0_port_J-SD`` ConnectorPort at (-28, 0, -0.9), facing +X;
    ``L1_port_J-T1`` ConnectorPort at (-25, -26.5, 17.8), facing -Y;
    ``L1_port_J-T2`` ConnectorPort at (-10, -26.5, 17.8), facing -Y;
    ``L1_feature_D-STAT`` PanelFeature at (14, 0, 22.8), facing +Z.

    Args:
        base: the bottom board.
        gap: spacer length.
        terminals: screw-terminal blocks on the HAT edge.
    """

    def __init__(
        self,
        base: OneOf[STACK_BASES] = "RaspberryPi",
        gap: Num(min=5, max=30, step=0.5) = 11,
        terminals: Num(min=0, max=4, step=1, unit=None, integer=True) = 2,
    ):
        base = pick("base", base, STACK_BASES)
        super().__init__(
            STACK_BASES[base](),
            PiHat(terminals=int(terminals)),
            gap=float(gap),
            name="pi_hat_stack",
        )


__all__ = ["PiHat", "PiHatStack", "STACK_BASES", "Stack"]
