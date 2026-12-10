"""A board known only by its vendor STEP model (no KiCad source).

Many boards ship a whole-board STEP for mechanical fit but no ECAD source
(Raspberry Pi Pico, most modules). :func:`pcb_from_step` wraps such a STEP as
a :class:`~cadbuildr.electronics.PCB`: a thin datum slab carries the
interfaces (``top`` / ``bottom``, ``mount_<n>``, ``port_<ref>``) and the
vendor model is seated on it as one component, so the board drops into an
enclosure like any other ``PCB``. What a STEP cannot tell — where the
mounting holes and connector mouths are — is given as arguments (read them
off the vendor's mechanical drawing).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Optional

from cadbuildr.foundation import ImportStep

from ..footprint import ElectronicComponent, Footprint
from ..pcb import PCB
from .importer import model_operation


@dataclass
class StepPort:
    """A connector mouth on a STEP board, in board coordinates (mm).

    ``x, y`` is the mouth centre on the board plane, ``direction`` the
    outward horizontal direction (``"+x"``, ``"-x"``, ``"+y"``, ``"-y"``).
    """

    ref: str
    kind: str
    x: float
    y: float
    direction: str
    width: float
    height: float


_DIRS = {"+x": (1.0, 0.0), "-x": (-1.0, 0.0), "+y": (0.0, 1.0), "-y": (0.0, -1.0)}


class StepPCB(PCB):
    """A :class:`PCB` around a vendor's whole-board STEP (see
    :func:`pcb_from_step`); a plain subclass, so it serialises as geometry,
    not as a reference to the library's ``Blank PCB`` item."""


class StepBody(ElectronicComponent):
    """The vendor STEP, as one component with no land pattern."""

    def __init__(self, step: Any, offset, rotate):
        super().__init__()
        self.add_operation(model_operation(step, offset, rotate, (1.0, 1.0, 1.0)))

    def footprint(self) -> Footprint:
        return Footprint(name="STEP_BOARD")


def pcb_from_step(
    source: Any,
    width: float,
    height: float,
    thickness: float = 1.6,
    mounting_holes: Iterable[tuple[float, float, float]] = (),
    ports: Iterable[StepPort] = (),
    offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotate: tuple[float, float, float] = (0.0, 0.0, 0.0),
    name: Optional[str] = None,
    color: str = "green",
) -> StepPCB:
    """A ``PCB`` around a whole-board STEP model.

    Args:
        source: the STEP file (path or open file, like ``ImportStep``).
        width, height, thickness: the board's outline box and thickness.
        mounting_holes: ``(x, y, diameter)`` in board-centred mm.
        ports: connector mouths to expose as ``port_<ref>``.
        offset, rotate: move the STEP so its board is centred on the origin
            with its top face at z = 0 (``rotate`` in degrees about X, Y, Z,
            applied like a KiCad model transform). A STEP whose board bottom
            is at z = 0 needs ``offset=(.., .., -thickness)``.
        name: assembly name.
        color: colour of the datum slab.
    """
    step = source if isinstance(source, ImportStep) else ImportStep(source)
    pcb = StepPCB(
        width,
        height,
        thickness=thickness,
        color=color,
        show_pads=False,
        name=name or step.filename.value.rsplit(".", 1)[0],
    )
    for x, y, d in mounting_holes:
        pcb.mounting_hole(x, y, d)
    body = StepBody(step, offset, rotate)
    for p in ports:
        nx, ny = _DIRS[p.direction]
        body.add_port(
            p.kind,
            p.width,
            p.height,
            (p.x, p.y, p.height / 2.0),
            (nx, ny, 0.0),
            name=p.ref,
        )
    body.add_seat()
    pcb.place(body, "BOARD", 0.0, 0.0)
    return pcb


__all__ = ["StepPort", "StepPCB", "pcb_from_step"]
