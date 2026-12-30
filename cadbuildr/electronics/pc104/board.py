"""PC/104 boards and stacks.

PC/104 is a general embedded board standard; CubeSat avionics (EPS, radios,
OBC, ADCS) follow the PC/104 board outline
and the CubeSat Kit bus: two 2 x 26 stack-through headers, H1 and H2, at
2.54 mm pitch, boards on a standard 15.24 mm (0.600 in) pitch.

Sources (key -> URL in :data:`SOURCES`):

* ``pc104``: PC/104 Consortium, *PC/104 Specification* v2.4, appendix A:
  board outline, mounting holes, component height limits, 0.6 in stack pitch.
* ``csk``: Pumpkin, *CubeSat Kit* bus page: 104 pins on two PC/104-family
  headers "in an alternate physical location", 15 or 25 mm module pitch.

Board frame: the board centre is on the Z axis, the bottom face is z = 0,
+Z is the component side, X along the 3.550 in (90.17 mm) side, Y along the
3.775 in (95.89 mm) side; H1 and H2 along the +Y edge.

Anchors and interfaces on every :class:`PC104Board`:

* ``bottom`` (z = 0, facing -Z) and ``top`` (top of the board, +Z);
* ``h1_socket`` / ``h2_socket``: :class:`HeaderSocket` on top of each header
  body (+Z), the face the next board plugs into;
* ``h1_pins`` / ``h2_pins``: :class:`HeaderPins` at the board bottom (+Z
  along the pins, i.e. pointing down), plugging into the board below.

:class:`PC104Stack` holds boards bottom-up on four M3 tie rods (DIN 976
threaded rod) through the PC/104 holes, screwed into the tapped -Z end
frame, with aluminium spacers between the levels and a washer and nut on
the top board, so the stack is clamped to the structure.
:attr:`PC104Stack.height` is what a structure has to fit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from cadbuildr.foundation import Assembly, Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import Num

from ._geom import box, cyl, hole, paint, set_name
from .._library import assembly, part
from . import _hardware as hardware

__all__ = [
    "APPROXIMATED",
    "BOARD",
    "BoardSpec",
    "COMPONENTS",
    "ComponentBlock",
    "DAUGHTER_HOLE_INSET",
    "DAUGHTER_STANDOFF",
    "HEADER",
    "HeaderSpec",
    "M2_CLEARANCE",
    "PCB_GREEN",
    "PC104Board",
    "PC104Pcb",
    "PC104Stack",
    "SOURCES",
    "StackHeader",
    "StackLevel",
    "compose_board",
    "daughter_holes",
]

SOURCES: Dict[str, str] = {
    "pc104": "https://biblus.us.es/bibing/proyectos/use/abreproy/10654/fichero/DOCUMENTOS%252FPC104SPECV246.pdf",
    "csk": "https://cubesatkit.com/content/electronics/bus.html",
}


#: PC/104 mounting holes, inches from the board's bottom-left corner
#: (PC/104 v2.4 appendix A, p. A-2): NOT symmetric about the centre.
_HOLES_IN = ((0.200, 0.200), (3.350, 0.200), (0.350, 3.575), (3.250, 3.575))
_IN = 25.4


@dataclass(frozen=True)
class BoardSpec:
    """The PC/104 board envelope (PC/104 v2.4 appendix A; inches -> mm)."""

    #: outline: 3.550 in along X, 3.775 in along Y (the bus edge is -Y)
    width_x: float = 3.550 * _IN
    length_y: float = 3.775 * _IN
    #: FR-4 thickness (0.062 in)
    thickness: float = 1.6
    #: mounting holes: 0.125 in, centres in the board frame (centre origin)
    hole_d: float = 0.125 * _IN
    holes: Tuple[Tuple[float, float], ...] = tuple(
        ((x - 3.550 / 2) * _IN, (y - 3.775 / 2) * _IN) for x, y in _HOLES_IN
    )
    #: board-to-board pitch: 0.600 in spacers
    pitch: float = 0.600 * _IN
    #: component height limits: 0.435 in on the component side, 0.100 in below
    max_top: float = 0.435 * _IN
    max_bottom: float = 0.100 * _IN
    source: str = "pc104"


@dataclass(frozen=True)
class HeaderSpec:
    """CubeSat Kit H1 / H2 stack-through header (2 x 26, 2.54 mm).

    Pin count and pitch: the CubeSat Kit bus is 104 pins on Samtec
    ESQ-126 (2 x 26, 2.54 mm) headers. Their position on the board and the
    body height are not in an opened public drawing: see
    :data:`APPROXIMATED`.
    """

    rows: int = 2
    positions: int = 26
    pitch: float = 2.54
    #: plastic body above the board (a stack-through body fills the pitch)
    body_height: float = 0.600 * _IN - 1.6
    #: pin tails below the board (they enter the next header down)
    tail: float = 5.0
    #: header centres (board frame): two parallel rows along the +Y edge
    centres: Tuple[Tuple[float, float], ...] = ((0.0, 41.0), (0.0, 34.5))
    source: str = "csk"

    @property
    def length(self) -> float:
        return self.positions * self.pitch

    @property
    def width(self) -> float:
        return self.rows * self.pitch


BOARD = BoardSpec()
HEADER = HeaderSpec()

#: What the board template draws without a published source.
APPROXIMATED: Dict[str, str] = {
    "header_position": "H1/H2 drawn as two parallel rows centred on X along the +Y "
    "edge, at y = 41.0 and 34.5 (CubeSat Kit drawing not opened; check your "
    "board's ICD)",
    "header_body": "header body drawn filling the board's pitch above it (15.24 mm, "
    "taller where the board carries more: stack-through headers are ordered in the "
    "height of the gap), with a socket pocket for the pin tails of the board above",
    "components": "components drawn as one block (the board's published height "
    "above the PCB) clear of the holes and headers; real parts are not modelled",
    "header_tail": "header pin tails drawn 5 mm below the board",
    "tie_rods": "stack held on four M3 threaded rods screwed into the -Z end frame, "
    "aluminium spacers between levels, washer and nut on the top board (common "
    "CubeSat practice; check your structure's ICD)",
    "daughter_mount": "daughter modules on a carrier stand on four M2 x 9 hex "
    "standoffs 3 mm in from their corners, screwed from both sides (M2 x 6)",
}

PCB_GREEN = "#1f5e3a"
HEADER_BLACK = "#1b1b1b"
COMPONENTS = "#3a3f47"
#: Daughter-module standoff height on a carrier board (M2 x 9 F-F).
DAUGHTER_STANDOFF = 9.0
DAUGHTER_HOLE_INSET = 3.0
M2_CLEARANCE = 2.2


@part(
    category="Electronics/PC104",
    name="PC/104 PCB",
    standard="PC/104 v2.4 outline",
    description="The bare PC/104 printed circuit board: outline and the four mounting holes, with the stack interfaces.",
)
class PC104Pcb(Part):
    """The bare board: outline, holes, ``bottom``/``top`` and the H1/H2
    header interfaces (when ``headers``). ``extra_holes`` are ``(x, y, d)``
    holes (a carrier's daughter-module mounting holes).

    Example::

        from cadbuildr.electronics.pc104 import PC104Pcb

        PC104Pcb(headers=True)

    Other interfaces (default inputs, mm): ``h1_socket`` HeaderSocket at (0,
    41, 15.24), facing +Z; ``h1_pins`` HeaderPins at (0, 41, 0), facing -Z;
    ``h2_socket`` HeaderSocket at (0, 34.5, 15.24), facing +Z; ``h2_pins``
    HeaderPins at (0, 34.5, 0), facing -Z.

    Args:
        headers: drill the stacking header holes.
        extra_holes: more holes as (x, y, diameter) (mm).
    """

    def __init__(self, headers: bool = True, extra_holes: Sequence = ()):
        from cadbuildr.electronics.interfaces import HeaderPins, HeaderSocket

        b, h = BOARD, HEADER
        t = b.thickness
        box(self, 0.0, 0.0, b.width_x, b.length_y, 0.0, t)
        for x, y in b.holes:
            hole(self, x, y, b.hole_d, 0.0, t)
        for x, y, d in extra_holes:
            hole(self, x, y, d, 0.0, t)
        if headers:
            # the header pin field passes through (plated holes, drawn as one slot)
            for x, y in h.centres:
                box(
                    self, x, y, h.length - 1.6, h.width - 0.6, -0.01, t + 0.01, cut=True
                )
        paint(self, PCB_GREEN, material="FR-4")
        self.add_interface(
            PlaneFace(name="bottom"),
            self.add_anchor(make_anchor("bottom", (0.0, 0.0, 0.0), z_down=True)),
        )
        self.add_interface(
            PlaneFace(name="top"), self.add_anchor(make_anchor("top", (0.0, 0.0, t)))
        )
        if not headers:
            return
        for i, (x, y) in enumerate(h.centres, start=1):
            self.add_interface(
                HeaderSocket(
                    rows=h.rows,
                    positions=h.positions,
                    pitch=h.pitch,
                ),
                self.add_anchor(make_anchor(f"h{i}_socket", (x, y, t + h.body_height))),
            )
            self.add_interface(
                HeaderPins(rows=h.rows, positions=h.positions, pitch=h.pitch),
                self.add_anchor(make_anchor(f"h{i}_pins", (x, y, 0.0), z_down=True)),
            )


@part(
    category="Electronics/PC104",
    name="CubeSat Kit stack header",
    standard="CubeSat Kit H1/H2 (2 x 26, 2.54 mm, stack-through)",
    description="A 2 x 26 stack-through header body with its pin tails, in the board frame (z = 0 is the board bottom).",
)
class StackHeader(Part):
    """One H1/H2 header: body above the board with the socket the next
    board's tails plug into, pin tails below.

    Example::

        from cadbuildr.electronics.pc104 import StackHeader

        StackHeader(body_height=13.639999999999999)

    Args:
        body_height: height of the header body above the board (mm).
    """

    def __init__(self, body_height: float = HEADER.body_height):
        h, t = HEADER, BOARD.thickness
        top = t + float(body_height)
        box(self, 0.0, 0.0, h.length, h.width, t, top)
        # socket: the tails of the board above go in here
        box(
            self,
            0.0,
            0.0,
            h.length - 1.6,
            h.width - 0.6,
            top - h.tail - 0.4,
            top,
            cut=True,
        )
        # pin field through the board and the tails below it
        box(self, 0.0, 0.0, h.length - 1.6, h.width - 0.6, -h.tail, t)
        paint(self, HEADER_BLACK, material="PBT, 30% glass filled")


@part(
    category="Electronics/PC104",
    name="Component envelope",
    description="A block standing for a board's components: the published height above or below the PCB.",
)
class ComponentBlock(Part):
    """``w`` x ``d`` block from ``z0`` to ``z1`` in the board frame.

    Example::

        from cadbuildr.electronics.pc104 import ComponentBlock

        ComponentBlock(w=79.0, d=60.0, cy=4.0)

    Args:
        w: size along X (mm).
        d: size along Y (mm).
        cy: Y position of its centre (mm).
        z0: height of its underside (mm).
        z1: height of its top (mm).
        color: any hex colour, for example ``"#3a3f47"``.
    """

    def __init__(
        self,
        w: float = 79.0,
        d: float = 60.0,
        cy: float = 4.0,
        z0: float = 1.6,
        z1: float = 9.6,
        color: str = COMPONENTS,
    ):
        from ._geom import material_for

        box(self, 0.0, cy, w, d, z0, z1)
        paint(self, color, material=material_for("Component envelope", color))


def daughter_holes(size: Tuple[float, float, float], at: Tuple[float, float]):
    """The four mounting holes of a daughter module of ``size`` placed at
    ``at`` (board frame)."""
    L, W = size[0], size[1]
    dx, dy = L / 2 - DAUGHTER_HOLE_INSET, W / 2 - DAUGHTER_HOLE_INSET
    x, y = at
    return [(x + sx * dx, y + sy * dy) for sx in (-1, 1) for sy in (-1, 1)]


def compose_board(
    asm: Any,
    top_height: float = 8.0,
    bottom_height: float = 0.0,
    headers: bool = True,
    color: str = COMPONENTS,
    label: str = "PC/104 board",
    pitch: Optional[float] = None,
    pn: str = "SPC-1100",
    carry: Sequence = (),
) -> None:
    """Build a PC/104 board into ``asm`` (board frame: bottom face z = 0).

    ``carry`` is ``[(module, (x, y)), ...]``: daughter modules (a
    box module, e.g. a vendor part) on
    M2 standoffs over the board, instead of the component block.
    """
    b, t = BOARD, BOARD.thickness
    carry = list(carry)
    extra = [
        (x, y, M2_CLEARANCE)
        for item, at in carry
        for x, y in daughter_holes(item.size, at)
    ]
    pcb = PC104Pcb(headers=headers, extra_holes=extra)
    set_name(pcb, f"{pn}-01", "PCB", "PC104")
    asm.ground(pcb, at=(0.0, 0.0, 0.0))
    y0 = -b.length_y / 2 + 9.0
    y1 = b.length_y / 2 - (18.0 if headers else 9.0)
    w = b.width_x - 2 * 9.0
    if top_height > 0 and not carry:
        blk = ComponentBlock(w, y1 - y0, (y0 + y1) / 2, t, t + top_height, color)
        set_name(blk, f"{pn}-02", "COMPONENTS", "TOP SIDE")
        asm.ground(blk, at=(0.0, 0.0, 0.0))
    if bottom_height > 0:
        blk = ComponentBlock(w, y1 - y0, (y0 + y1) / 2, -bottom_height, 0.0, color)
        set_name(blk, f"{pn}-04", "COMPONENTS", "BOTTOM SIDE")
        asm.ground(blk, at=(0.0, 0.0, 0.0))
    need = t + float(top_height) + 0.5
    under = float(bottom_height)
    for item, (x, y) in carry:
        z_item = t + DAUGHTER_STANDOFF
        for k, (hx, hy) in enumerate(daughter_holes(item.size, (x, y))):
            # one standoff and the two screws that clamp it, as a kit
            kit = Assembly()
            set_name(kit, f"{pn}-2{k}", "STANDOFF ASSEMBLY", f"M2, {k + 1}")
            hardware.standoff(kit, "M2", DAUGHTER_STANDOFF, hx, hy, t)
            hardware.screw(kit, "M2", hardware.M2_SCREW_LENGTH, (hx, hy, z_item + t))
            hardware.screw(
                kit, "M2", hardware.M2_SCREW_LENGTH, (hx, hy, 0.0), down=False
            )
            asm.ground(kit, at=(0.0, 0.0, 0.0))
        asm.ground(item, at=(x, y, z_item))
        need = max(need, z_item + item.size[2] + 0.5)
        under = max(under, 1.7)  # the M2 screw heads under the carrier
    for name in ("bottom", "top") + (
        ("h1_socket", "h2_socket", "h1_pins", "h2_pins") if headers else ()
    ):
        asm.expose(pcb.interface(name), name)
    asm.pcb = pcb
    asm.top_height = max(float(top_height), need - t - 0.5)
    asm.bottom_height = under
    asm.has_headers = bool(headers)
    asm.label = label
    asm.carried = [item for item, _ in carry]
    asm.carried_at = [tuple(at) for _, at in carry]
    asm.pitch = max(BOARD.pitch, need, float(pitch or 0.0))
    asm.column_top = t
    if headers:
        # stack-through headers come in the height of the gap they span
        body = asm.pitch - t
        for x, y in HEADER.centres:
            hd = StackHeader(round(body, 2))
            set_name(hd, f"{pn}-03", "CONNECTOR", "STACK THROUGH")
            asm.ground(hd, at=(x, y, 0.0))
    hdr = t + (asm.pitch - t) if headers else 0.0
    asm.clear_top = t + asm.top_height
    asm.overall_top = max(t + asm.top_height, hdr)


@assembly(
    category="Electronics/PC104",
    name="PC/104 board",
    standard="PC/104 v2.4 outline + CubeSat Kit H1/H2 bus",
    description="A CubeSat PC/104 board: PCB with mounting holes, H1/H2 stack-through headers and a component envelope (or daughter modules on standoffs), with stack interfaces.",
    configurations={
        "Board with 8 mm components": dict(top_height=8.0),
        "Board with 20 mm components (battery)": dict(top_height=20.0),
    },
)
class PC104Board(Assembly):
    """A PC/104 CubeSat board (board frame: bottom face z = 0).

    Example::

        from cadbuildr.electronics.pc104 import PC104Board

        PC104Board(top_height=8.0)

    Other interfaces (default inputs, mm): ``top`` PlaneFace at (0, 0, 1.6),
    facing +Z; ``h1_socket`` HeaderSocket at (0, 41, 15.24), facing +Z;
    ``h2_socket`` HeaderSocket at (0, 34.5, 15.24), facing +Z; ``h1_pins``
    HeaderPins at (0, 41, 0), facing -Z; ``h2_pins`` HeaderPins at (0, 34.5,
    0), facing -Z.

    Args:
        top_height: component height above the PCB.
        bottom_height: component height below the PCB.
        headers: fit the H1/H2 stack-through headers.
        color: any hex colour of the component block, for example ``"#3a3f47"``.
        label: short name (stack level name; BOM designation of a generic board).
        pitch: spacing to the next board up (at least the standard 15.24 mm).
        carry: daughter modules ``[(module, (x, y))]`` on M2 standoffs (a
            carrier / motherboard), instead of the component block.
        pn: any part number for the BOM, for example ``"SPC-1100"``.
    """

    def __init__(
        self,
        top_height: Num(min=0, max=60, step=0.5) = 8.0,
        bottom_height: Num(min=0, max=10, step=0.5) = 0.0,
        headers: bool = True,
        color: str = COMPONENTS,
        label: str = "PC/104 board",
        pitch: Optional[float] = None,
        carry: Sequence = (),
        pn: str = "SPC-1100",
    ):
        compose_board(
            self, top_height, bottom_height, headers, color, label, pitch, pn, carry
        )
        set_name(self, pn, "CARRIER BOARD" if carry else "BOARD", label)


@dataclass(frozen=True)
class StackLevel:
    """Where one board of a :class:`PC104Stack` sits (stack frame, mm)."""

    name: str
    z_bottom: float
    z_top: float
    pitch: float
    board: Any


def _nut_rot() -> tuple:
    # flats towards X: the hex corners stay clear of the H1/H2 header ends
    return (0.0, 0.0, 30.0)


@assembly(
    category="Electronics/PC104",
    name="PC/104 stack",
    standard="PC/104 v2.4 + CubeSat Kit bus",
    description="PC/104 boards stacked bottom-up on four M3 tie rods with aluminium spacers, a nut and washer at each end, H1/H2 headers mated.",
)
class PC104Stack(Assembly):
    """Boards stacked bottom-up on four M3 tie rods.

    The stack frame's ``z = 0`` is the surface the first spacers stand on
    (the top of the -Z end frame in a :class:`CubeSat`); the first board
    sits ``base_gap`` above it. Each board's pitch to the next is the
    larger of the standard 15.24 mm and what its components need. The rods
    screw into the tapped ``base_plate`` (the -Z end frame) and end in a
    washer and nut on the top board.

    Example::

        from cadbuildr.electronics.pc104 import PC104Stack

        PC104Stack(base_gap=8.0, screw="M3", base_plate=0.0)

    Args:
        boards: boards bottom-up (:class:`PC104Board` or vendor boards).
        base_gap: height of the first spacers (base to first board) (mm).
        screw: threaded rod size, for example ``"M3"``: any size
            ``cadbuildr.stdlib.fasteners.MetricThreadedRod`` lists.
        base_plate: thickness of the tapped plate under ``z = 0`` the rods
            screw into (the end frame), mm.
    """

    def __init__(
        self,
        boards: Sequence[Any] = (),
        base_gap: float = 8.0,
        screw: str = "M3",
        base_plate: float = 0.0,
    ):
        if not boards:
            boards = [PC104Board(label="board 1"), PC104Board(label="board 2")]
        levels: List[StackLevel] = []
        z = float(base_gap)
        below = float(base_gap)  # spacer span under the level being placed
        for i, entry in enumerate(boards):
            pitch = max(BOARD.pitch, float(getattr(entry, "pitch", BOARD.pitch)))
            name = getattr(entry, "label", None) or f"board {i + 1}"
            # one sub-assembly per level: the board / module and the four
            # spacers it stands on
            if below > 0.05:
                lvl = Assembly()
                set_name(lvl, f"SPC-1200-1{i}", "STACK LEVEL", str(i + 1))
                lvl.ground(entry, at=(0.0, 0.0, 0.0))
                for x, y in BOARD.holes:
                    hardware.spacer(lvl, below, x, y, -below)
                self.ground(lvl, at=(0.0, 0.0, z))
            else:
                self.ground(entry, at=(0.0, 0.0, z))
            top = z + float(getattr(entry, "overall_top", pitch))
            # the next level also clears this one's top (components, header)
            # with its own underside (bottom components, screw heads)
            if i + 1 < len(boards):
                under = float(getattr(boards[i + 1], "bottom_height", 0.0) or 0.0)
                # headers sit on the edge strip, clear of the next board's
                # underside components: only this level's components count
                top_rel = float(
                    getattr(entry, "clear_top", getattr(entry, "overall_top", pitch))
                )
                pitch = max(pitch, top_rel + under)
            levels.append(StackLevel(str(name), z, top, pitch, entry))
            below = pitch - float(getattr(entry, "column_top", BOARD.thickness))
            z += pitch
        last = levels[-1]
        z_cap = last.z_bottom + float(
            getattr(last.board, "column_top", BOARD.thickness)
        )
        # tie rods: screwed into the tapped base plate (the -Z end frame),
        # 1 mm short of its far face; washer + nut on the top board
        wt, nt = 0.5, 2.4
        z_rod0 = -max(0.0, float(base_plate) - 1.0)
        z_rod1 = z_cap + wt + nt + 1.0
        for k, (x, y) in enumerate(BOARD.holes):
            tr = Assembly()
            set_name(tr, f"SPC-1200-2{k}", "TIE ROD ASSEMBLY", str(k + 1))
            hardware.rod(tr, screw, z_rod1 - z_rod0, x, y, z_rod0)
            self._washer(tr, screw, z_cap, x, y)
            self._nut(tr, screw, z_cap + wt, x, y)
            self.ground(tr, at=(0.0, 0.0, 0.0))
        self.levels = levels
        self.base_gap = float(base_gap)
        self.rod_top = z_rod0 + float(math.ceil(z_rod1 - z_rod0 - 1e-6))
        self.label = "PC/104 stack"
        set_name(self, "SPC-1200", "STACK", "PC104")

    @staticmethod
    def _washer(asm: Any, size: str, z0: float, x: float, y: float) -> None:
        from cadbuildr.stdlib.fasteners.washers.iso_washers_part import DIN433Washer

        w = DIN433Washer(size=size)
        set_name(w, f"DIN433-{size}", "WASHER", "SMALL")
        asm.ground(w, at=(x, y, z0))

    @staticmethod
    def _nut(asm: Any, size: str, z0: float, x: float, y: float) -> None:
        from cadbuildr.stdlib.fasteners.nuts.iso_nuts_part import ISO4032Nut

        n = ISO4032Nut(size=size, with_thread=False)
        set_name(n, f"ISO4032-{size}", "NUT", "HEX")
        asm.ground(n, at=(x, y, z0), rot_deg=_nut_rot())

    @property
    def height(self) -> float:
        """From the spacer base to the highest point (top board or rod end)."""
        return max(max((lv.z_top for lv in self.levels), default=0.0), self.rod_top)
