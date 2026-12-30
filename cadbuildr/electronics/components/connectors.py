"""Connectors: pin headers and sockets, JST, USB (A / Micro-B / C), RJ45,
barrel jack, screw terminals.

Every connector with a mouth carries a ``port`` anchor + ``ConnectorPort``
interface (+Z out of the opening, the way the cable comes in); headers carry
``mate`` (``HeaderPins`` / ``HeaderSocket``). A ``PCB`` re-exports ports as
``port_<ref>`` so enclosure cutouts and cables line up with them.
"""

from __future__ import annotations

from typing import ClassVar

from cadbuildr.foundation import make_anchor
from cadbuildr.foundation.library import Num, OneOf, part

from ..constants import COLORS, HEADER_PITCHES, PITCH_100, TERMINAL_PITCHES
from .._solids import (
    add_box,
    add_box_y,
    add_cylinder_y,
    add_cylinder_z,
    add_obround_y,
    add_pin_z,
    add_polygon_x,
    add_polygon_y,
)
from ..errors import FootprintError
from ..footprint import (
    ElectronicComponent,
    Footprint,
    Pad,
    grid_pads,
)
from ..interfaces import HeaderPins, HeaderSocket
from .jst import JSTConnector  # noqa: F401  (re-exported)


def _post_size(pitch: float) -> float:
    """Square post section for a header pitch: 0.64 mm on 2.54 mm
    (WR-PHD); Estimated: 0.5 mm on 2.0 mm, 0.4 mm on 1.27 mm."""
    if pitch >= 2.5:
        return 0.64
    return 0.5 if pitch >= 2.0 else 0.4


def _check_grid(kind: str, positions: int, rows: int) -> None:
    if positions < 1 or rows < 1:
        raise FootprintError(
            f"{kind}: positions and rows must be >= 1 (got {positions} x {rows})"
        )


@part(
    category="Connectors/Headers",
    name="Pin header (male)",
    standard='0.1" / 2.0 / 1.27 mm pitch; Wurth WR-PHD 2.54 mm',
    configurations={
        "1x8": dict(positions=8, rows=1),
        "2x20 (Pi GPIO)": dict(positions=20, rows=2),
        "1x15 (Nano)": dict(positions=15, rows=1),
    },
)
class PinHeader(ElectronicComponent):
    """Male pin header, ``rows`` x ``positions`` on a square grid.

    Real 2.54 mm geometry (Wurth WR-PHD straight male header, e.g.
    61301011121, https://www.we-online.com/components/products/datasheet/61301011121.pdf):
    a 2.5 mm tall insulator, one ``pitch`` square cell per pin with a
    break-away groove between cells, 0.64 mm square posts standing 6.0 mm
    above the insulator and 3.0 mm tails below the board. Other pitches
    scale the cell; the post section scales with the pitch
    (Estimated: 2.0 mm / 1.27 mm post 0.5 / 0.4 mm square).

    Anchor ``mate`` (+Z up, on top of the plastic) carries ``HeaderPins``: a
    ``FemaleHeader`` with the same grid plugs onto it.

    Example::

        from cadbuildr.electronics import PinHeader

        PinHeader(positions=8, rows=1)

    Args:
        positions: pins per row.
        rows: number of rows (1 or 2).
        pitch: pin pitch.
    """

    INSULATOR: ClassVar[float] = 2.5  # mm, WR-PHD
    POST_ABOVE: ClassVar[float] = 6.0  # mm above the insulator (mating length)
    TAIL: ClassVar[float] = 3.0  # mm below the board

    def __init__(
        self,
        positions: Num(min=1, max=50, step=1, unit=None, integer=True) = 8,
        rows: OneOf[[1, 2]] = 1,
        pitch: OneOf[HEADER_PITCHES] = PITCH_100,
    ):
        super().__init__()
        positions, rows = int(positions), int(rows)
        _check_grid("PinHeader", positions, rows)
        self.positions = positions
        self.rows = rows
        self.pitch = pitch
        self._pads = grid_pads(
            rows, positions, pitch, pitch, drill=1.0, pad_diameter=1.8
        )

        base_w = positions * pitch
        base_d = rows * pitch
        h = self.INSULATOR
        add_box(self, base_w, base_d, h, z0=0.0)
        # Break-away V-grooves (as 0.3 mm slots, 0.5 mm deep) between cells.
        for i in range(1, positions):
            gx = -base_w / 2.0 + i * pitch
            add_box(self, 0.3, base_d + 0.2, 0.5, cx=gx, z0=h - 0.5, cut=True)
        self.paint(COLORS.plastic_black)
        post = _post_size(pitch)
        for pad in self._pads:
            add_pin_z(self, pad.x, pad.y, post, top=h + self.POST_ABOVE, bottom=-self.TAIL)
        self.paint(COLORS.gold)
        mate = self.add_anchor(make_anchor("mate", (0.0, 0.0, h)))
        self.add_interface(
            HeaderPins(rows=rows, positions=positions, pitch=pitch), mate
        )
        self.add_seat()

    @property
    def pin_top(self) -> float:
        """Height of the post tips above the board (1 mm)."""
        return self.INSULATOR + self.POST_ABOVE

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"PINHDR_{self.rows}x{self.positions}",
            pads=self._pads,
            courtyard=(self.positions * self.pitch, self.rows * self.pitch),
        )


@part(
    category="Connectors/Headers",
    name="Female header (socket)",
    standard='0.1" socket; Wurth WR-PHD 2.54 mm female',
    configurations={
        "1x8": dict(positions=8, rows=1),
        "1x6": dict(positions=6, rows=1),
        "2x20 (Pi HAT)": dict(positions=20, rows=2),
    },
)
class FemaleHeader(ElectronicComponent):
    """Female header socket (Arduino shield / Dupont style), ``rows`` x
    ``positions``, 8.5 mm tall by default.

    Real geometry (Wurth WR-PHD 2.54 mm female, e.g. 61300811821,
    https://www.we-online.com/components/products/datasheet/61300811821.pdf):
    one ``pitch`` square cell per contact, an open square entry per contact
    going down into the insulator (the socket is hollow, a mating post fits
    in) and 0.64 x 0.3 mm tails below the board (modelled 0.5 mm square).

    Estimated: entry 1.0 mm square, 6.0 mm deep (fits the 0.64 mm post of a
    ``PinHeader``, whose 6.0 mm mating length it accepts).

    Anchor ``mate`` on the socket entry face (+Z out of it) carries
    ``HeaderSocket``; ``connect`` it to a ``PinHeader``'s ``mate``.

    Example::

        from cadbuildr.electronics import FemaleHeader

        FemaleHeader(positions=8, rows=1)

    Args:
        positions: contacts per row.
        rows: number of rows (1 or 2).
        pitch: contact pitch.
        height: socket height above the board.
    """

    ENTRY: ClassVar[float] = 1.0  # mm square opening
    ENTRY_DEPTH: ClassVar[float] = 6.0

    def __init__(
        self,
        positions: Num(min=1, max=50, step=1, unit=None, integer=True) = 8,
        rows: OneOf[[1, 2]] = 1,
        pitch: OneOf[HEADER_PITCHES] = PITCH_100,
        height: Num(min=7.0, max=12.0, step=0.5) = 8.5,
    ):
        super().__init__()
        positions, rows = int(positions), int(rows)
        _check_grid("FemaleHeader", positions, rows)
        if height < self.ENTRY_DEPTH + 1.0:
            raise FootprintError(
                f"FemaleHeader height {height} mm leaves no floor under the "
                f"{self.ENTRY_DEPTH} mm deep entries; use >= {self.ENTRY_DEPTH + 1.0} mm"
            )
        self.positions, self.rows, self.pitch, self.height = (
            positions,
            rows,
            pitch,
            height,
        )
        self._pads = grid_pads(
            rows, positions, pitch, pitch, drill=1.0, pad_diameter=1.8
        )
        for pad in self._pads:
            add_pin_z(self, pad.x, pad.y, 0.5, top=0.0, bottom=-3.0)
        add_box(self, positions * pitch, rows * pitch, height, z0=0.0)
        entry = min(self.ENTRY, pitch * 0.5)
        for pad in self._pads:
            add_box(
                self,
                entry,
                entry,
                self.ENTRY_DEPTH + 0.01,
                cx=pad.x,
                cy=pad.y,
                z0=height - self.ENTRY_DEPTH,
                cut=True,
            )
        self.paint(COLORS.plastic_black)
        mate = self.add_anchor(make_anchor("mate", (0.0, 0.0, float(height))))
        self.add_interface(
            HeaderSocket(rows=rows, positions=positions, pitch=pitch), mate
        )
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"PINSOCKET_{self.rows}x{self.positions}",
            pads=self._pads,
            courtyard=(self.positions * self.pitch + 0.5, self.rows * self.pitch + 0.5),
        )


@part(
    category="Connectors/Terminals",
    name="Screw terminal block",
    configurations={"2-pole 5.08": dict(positions=2), "3-pole 5.08": dict(positions=3)},
)
class ScrewTerminal(ElectronicComponent):
    """Rising-cage screw terminal block; wires enter from local -Y (``port``).

    Example::

        from cadbuildr.electronics import ScrewTerminal

        ScrewTerminal(positions=2)

    Args:
        positions: number of poles.
        pitch: pole pitch.
    """

    def __init__(
        self,
        positions: Num(min=1, max=24, step=1, unit=None, integer=True) = 2,
        pitch: OneOf[TERMINAL_PITCHES] = 5.08,
    ):
        super().__init__()
        positions = int(positions)
        _check_grid("ScrewTerminal", positions, 1)
        self.positions = positions
        self.pitch = pitch
        self._pads = grid_pads(1, positions, pitch, pitch, drill=1.2, pad_diameter=2.4)

        width = positions * pitch
        depth = 9.0
        height = 12.5
        y_front = -depth / 2.0
        y_back = depth / 2.0
        # Phoenix MKDS-style beveled housing profile in (y, z) extruded along X.
        profile_yz = [
            (y_front, 0.0),
            (y_back, 0.0),
            (y_back, height),
            (y_front + 2.2, height),
            (y_front, height - 3.2),
        ]
        add_polygon_x(self, profile_yz, -width / 2.0, width / 2.0)

        pole_w = min(pitch * 0.62, 3.2)
        well_r = min(pitch * 0.36, 1.8)
        for pad in self._pads:
            # Hollow wire-entry mouth on the -Y front face.
            add_box_y(
                self,
                pole_w,
                4.2,
                y_front - 0.01,
                y_front + 5.5,
                cx=pad.x,
                cz=3.6,
                cut=True,
            )
            # Inner clamp cage bar inside the mouth.
            add_box_y(
                self,
                pole_w * 0.85,
                0.7,
                y_front + 1.5,
                y_front + 5.2,
                cx=pad.x,
                cz=5.2,
            )
            # Recessed circular screw well on top.
            add_cylinder_z(
                self,
                well_r,
                3.2,
                cx=pad.x,
                cy=0.6,
                z0=height - 3.19,
                cut=True,
            )
            # Screw head inside the well with a screwdriver slot.
            add_cylinder_z(
                self,
                well_r * 0.78,
                1.4,
                cx=pad.x,
                cy=0.6,
                z0=height - 3.2,
            )
            add_box(
                self,
                well_r * 1.4,
                0.45,
                0.6,
                cx=pad.x,
                cy=0.6,
                z0=height - 2.39,
                cut=True,
            )
            # Through-hole solder pin below the board.
            add_pin_z(self, pad.x, pad.y, 0.9, top=0.0, bottom=-3.5)
        self.paint(COLORS.plastic_blue)
        self.add_port("screw-terminal", width, 5.0, (0.0, y_front, 3.6), (0.0, -1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"SCREWTERM_{self.positions}",
            pads=self._pads,
            courtyard=(self.positions * self.pitch + 1.0, 9.0),
        )


@part(
    category="Connectors/USB",
    name="USB Type-A receptacle",
    standard="USB 2.0 / 3.0 Type-A, single or dual stacked",
    configurations={"Single": dict(levels=1), "Dual stacked": dict(levels=2)},
)
class USBTypeA(ElectronicComponent):
    """Through-hole USB Type-A host receptacle (the metal box); mouth at
    local -Y. ``levels=2`` is the dual-stacked jack of the Raspberry Pi /
    CM4 IO board.

    The mouth is open: a 12.0 x 4.5 mm opening (USB 2.0 spec Type-A
    receptacle, https://www.usb.org/document-library/usb-20-specification)
    goes 10 mm into each level, with the contact tongue in its upper half.

    Estimated: shell 14.5 x 13.0 mm, 6.5 mm per single level, 15.6 mm for a
    dual stack (e.g. Amphenol 87520 / Pi 4 stacks), tongue 9.0 x 1.8 mm.

    Example::

        from cadbuildr.electronics import USBTypeA

        USBTypeA(levels=1)

    Interfaces (default inputs, mm): ``port`` ConnectorPort at (0, -6.5, 3.25),
    facing -Y.

    Args:
        levels: 1 (single) or 2 (dual stacked).
    """

    LEVEL_H: ClassVar[dict] = {1: 6.5, 2: 15.6}

    def __init__(self, levels: OneOf[[1, 2]] = 1):
        super().__init__()
        levels = int(levels)
        if levels not in self.LEVEL_H:
            raise FootprintError(f"USBTypeA levels must be 1 or 2, got {levels}")
        self.levels = levels
        height = self.LEVEL_H[levels]
        add_box(self, 14.5, 13.0, height, z0=0.0)
        y_front = -6.5
        pitch = height / levels
        for i in range(levels):
            cz = pitch * i + pitch / 2.0
            add_box_y(self, 12.0, 4.5, y_front - 0.01, y_front + 10.0, cz=cz, cut=True)
            add_box_y(self, 9.0, 1.8, y_front + 1.5, y_front + 10.01, cz=cz + 0.9)
        self.paint(COLORS.metal_shell)

        # 4 signal pins per level in a row + 2 board-lock through-holes.
        self._pads = [
            Pad(-3.5 + i * 2.0, 4.0 + 2.0 * lv, drill=0.9, pad_diameter=1.6,
                name=str(lv * 4 + i + 1))
            for lv in range(levels)
            for i in range(4)
        ]
        self._pads += [
            Pad(-6.5, 4.5, drill=2.3, pad_diameter=3.0, name="SH1"),
            Pad(6.5, 4.5, drill=2.3, pad_diameter=3.0, name="SH2"),
        ]
        for pad in self._pads:
            add_cylinder_z(self, 0.35, 3.0, cx=pad.x, cy=pad.y, z0=-3.0)
        self.paint(COLORS.metal_shell)
        kind = "usb-a" if levels == 1 else "usb-a-x2"
        self.add_port(kind, 14.5, height, (0.0, y_front, height / 2.0), (0.0, -1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name="USB_A_TH" if self.levels == 1 else "USB_A_TH_STACKED",
            pads=self._pads,
            courtyard=(15.0, 14.0),
        )


@part(
    category="Connectors/USB", name="USB Micro-B receptacle", standard="USB 2.0 Micro-B"
)
class USBMicroB(ElectronicComponent):
    """USB Micro-B receptacle — 5 SMD signal pads + 2 through-hole shield
    tabs; mouth at local +Y (board edge).

    Example::

        from cadbuildr.electronics import USBMicroB

        USBMicroB()

    Interfaces (default inputs, mm): ``port`` ConnectorPort at (0, 2.5, 1.25),
    facing +Y.
    """

    def __init__(self):
        super().__init__()
        # USB Micro-B D-profile (trapezoidal bottom chamfers) hollow metal shell.
        w, d, h = 7.5, 5.0, 2.5
        y_back, y_front = -d / 2.0, d / 2.0
        w2 = w / 2.0
        chamf = 0.85
        shell_pts = [
            (-w2 + chamf, 0.0),
            (w2 - chamf, 0.0),
            (w2, chamf),
            (w2, h),
            (-w2, h),
            (-w2, chamf),
        ]
        add_polygon_y(self, shell_pts, y_back, y_front)
        # Flared mouth lip at the front (+Y).
        lip = 0.25
        lip_pts = [
            (-w2 + chamf - lip, 0.0),
            (w2 - chamf + lip, 0.0),
            (w2 + lip, chamf),
            (w2 + lip, h + lip),
            (-w2 - lip, h + lip),
            (-w2 - lip, chamf),
        ]
        add_polygon_y(self, lip_pts, y_front - 0.55, y_front)
        # Hollow D-profile plug cavity cut from the +Y mouth.
        wall = 0.35
        cw2 = w2 - wall
        cav_pts = [
            (-cw2 + chamf * 0.8, wall),
            (cw2 - chamf * 0.8, wall),
            (cw2, wall + chamf * 0.8),
            (cw2, h - wall),
            (-cw2, h - wall),
            (-cw2, wall + chamf * 0.8),
        ]
        add_polygon_y(self, cav_pts, y_back + 0.7, y_front + 0.02, cut=True)
        # Inner contact tongue inside the cavity.
        add_box_y(self, 4.8, 0.55, y_back + 0.65, y_front - 0.7, cz=h * 0.54)
        # Rear SMD leads + side anchor tabs.
        for i in range(5):
            add_box(self, 0.3, 0.9, 0.25, cx=-1.3 + i * 0.65, cy=y_back - 0.4, z0=0.0)
        for sx in (-1, 1):
            add_box(self, 0.6, 1.2, 0.35, cx=sx * (w2 + 0.25), cy=0.6, z0=0.0)
        self.paint(COLORS.metal_shell)

        self._pads = [
            Pad(-1.3 + i * 0.65, 3.0, drill=0.0, pad_diameter=0.45, name=str(i + 1))
            for i in range(5)
        ]
        self._pads += [
            Pad(-3.4, 1.0, drill=1.0, pad_diameter=1.8, name="SH1"),
            Pad(3.4, 1.0, drill=1.0, pad_diameter=1.8, name="SH2"),
        ]
        self.add_port("usb-micro-b", 7.5, 2.5, (0.0, 2.5, 1.25), (0.0, 1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="USB_MICRO_B", pads=self._pads, courtyard=(8.0, 6.0))


@part(
    category="Connectors/USB",
    name="USB-C receptacle",
    standard="USB Type-C Rel. 2.1 receptacle, 16-pin SMD (top / mid mount)",
    configurations={
        "Top mount": dict(mount="top"),
        "Mid mount (1.6 mm board)": dict(mount="mid"),
    },
)
class USBTypeC(ElectronicComponent):
    """USB Type-C receptacle (16-pin SMD + 4 shell tabs); mouth at local +Y.

    Shell and mouth follow the USB Type-C Cable and Connector Specification
    Release 2.1, receptacle interface (https://www.usb.org/document-library/usb-type-cr-cable-and-connector-specification-release-21):
    an obround shell 8.94 x 3.26 mm, an obround opening 8.34 x 2.56 mm and
    the 6.69 x 0.70 mm contact tongue in its middle — the shell is hollow.

    * ``top`` — the shell sits on the board (e.g. GCT USB4105-GF-A,
      https://gct.co/connector/usb4105);
    * ``mid`` — mid-mount (sinking) type: the shell centreline sits at the
      board's top face and the lower half drops into a board slot cut by the
      footprint; it fits a 1.6 mm board only (``PCB`` checks it).

    Estimated: shell length 7.3 mm, opening depth 6.2 mm, tongue length
    4.45 mm, mid-mount centreline at the board top face, land positions.

    Example::

        from cadbuildr.electronics import USBTypeC

        USBTypeC(mount="top")

    Interfaces (default inputs, mm): ``port`` ConnectorPort at (0, 3.65, 1.63),
    facing +Y.

    Args:
        mount: ``top`` (on the board) or ``mid`` (sunk into a 1.6 mm board).
    """

    MOUNTS: ClassVar[list] = ["top", "mid"]
    SHELL_W: ClassVar[float] = 8.94
    SHELL_H: ClassVar[float] = 3.26
    OPEN_W: ClassVar[float] = 8.34
    OPEN_H: ClassVar[float] = 2.56
    TONGUE_W: ClassVar[float] = 6.69
    TONGUE_T: ClassVar[float] = 0.70
    TONGUE_L: ClassVar[float] = 4.45
    LENGTH: ClassVar[float] = 7.3
    OPEN_DEPTH: ClassVar[float] = 6.2

    def __init__(self, mount: OneOf[MOUNTS] = "top"):
        super().__init__()
        if mount not in self.MOUNTS:
            raise FootprintError(f"Unknown USB-C mount {mount!r}; pick {self.MOUNTS}")
        self.mount = mount
        zc = self.SHELL_H / 2.0 if mount == "top" else 0.0
        self.center_z = zc
        # Mid mount: designed for a 1.6 mm board (the PCB checks it).
        self.board_thickness = 1.6 if mount == "mid" else None
        y_back, y_front = -self.LENGTH / 2.0, self.LENGTH / 2.0
        add_obround_y(self, self.SHELL_W, self.SHELL_H, y_back, y_front, cz=zc)
        add_obround_y(
            self,
            self.OPEN_W,
            self.OPEN_H,
            y_front - self.OPEN_DEPTH,
            y_front + 0.01,
            cz=zc,
            cut=True,
        )
        back = y_front - self.OPEN_DEPTH
        add_box_y(
            self, self.TONGUE_W, self.TONGUE_T, back - 0.01, back + self.TONGUE_L, cz=zc
        )
        self.paint(COLORS.metal_shell)
        # Two staggered rows of fine-pitch SMD signal lands at the back.
        self._pads = [
            Pad(-2.75 + i * 0.5, -3.9, drill=0.0, pad_diameter=0.3, name=f"A{i + 1}")
            for i in range(12)
        ]
        self._pads += [
            Pad(sx * 4.32, y, drill=0.6, pad_diameter=1.1, name=f"SH{n}")
            for n, (sx, y) in enumerate(((-1, -3.0), (1, -3.0), (-1, 1.2), (1, 1.2)), 1)
        ]
        self.add_port(
            "usb-c", self.SHELL_W, self.SHELL_H, (0.0, y_front, zc), (0.0, 1.0, 0.0)
        )
        self.add_seat()

    def footprint(self) -> Footprint:
        cutouts = []
        if self.mount == "mid":
            # the slot the lower half of the shell drops into
            cutouts = [(0.0, 0.0, self.SHELL_W + 0.2, self.LENGTH + 0.2)]
        return Footprint(
            name="USB_C_16P" if self.mount == "top" else "USB_C_16P_MIDMOUNT",
            pads=self._pads,
            courtyard=(9.5, 8.5),
            cutouts=cutouts,
        )


@part(
    category="Connectors/Video",
    name="HDMI receptacle",
    standard="HDMI type A / C (mini) / D (micro)",
)
class HDMIConnector(ElectronicComponent):
    """HDMI receptacle (SMD, shell tabs through-hole); mouth at local +Y.

    Example::

        from cadbuildr.electronics import HDMIConnector

        HDMIConnector(size="mini")

    Interfaces (default inputs, mm): ``port`` ConnectorPort at (0, 3.75, 1.6),
    facing +Y.

    Args:
        size: standard (type A), mini (type C) or micro (type D).
    """

    SIZES: ClassVar[dict] = {
        # width, depth, height of the shell (mm)
        "standard": (15.0, 11.5, 6.0),
        "mini": (11.2, 7.5, 3.2),
        "micro": (6.4, 7.5, 2.3),
    }

    def __init__(self, size: OneOf[SIZES] = "mini"):
        super().__init__()
        if size not in self.SIZES:
            raise FootprintError(f"Unknown HDMI size {size!r}; pick {list(self.SIZES)}")
        w, d, h = self.SIZES[size]
        self.size, self._w, self._d = size, w, d
        y_back, y_front = -d / 2.0, d / 2.0
        w2 = w / 2.0
        chamf = min(h * 0.34, w * 0.14)
        # Trapezoidal HDMI Type A / C / D metal shell (bottom corners chamfered).
        shell_pts = [
            (-w2 + chamf, 0.0),
            (w2 - chamf, 0.0),
            (w2, chamf),
            (w2, h),
            (-w2, h),
            (-w2, chamf),
        ]
        add_polygon_y(self, shell_pts, y_back, y_front)
        # Hollow trapezoidal mouth cut from the +Y front face.
        wall = max(0.32, h * 0.11)
        cw2 = w2 - min(wall, 0.5)  # a type A opening is 14 mm wide
        cav_pts = [
            (-cw2 + chamf * 0.85, wall),
            (cw2 - chamf * 0.85, wall),
            (cw2, wall + chamf * 0.85),
            (cw2, h - wall),
            (-cw2, h - wall),
            (-cw2, wall + chamf * 0.85),
        ]
        add_polygon_y(self, cav_pts, y_back + 1.2, y_front + 0.02, cut=True)
        # Inner contact tongue centred in the cavity.
        add_box_y(
            self,
            w * 0.68,
            max(0.45, h * 0.18),
            y_back + 1.15,
            y_front - 1.0,
            cz=h * 0.54,
        )
        # Through-hole shield legs at the sides.
        for sx in (-1, 1):
            add_pin_z(self, sx * (w2 - 0.3), 0.0, 0.5, top=0.0, bottom=-2.0)
        self.paint(COLORS.metal_shell)
        n = 19
        pitch = 0.5 if size == "standard" else 0.4
        self._pads = [
            Pad(
                -(n - 1) * pitch / 4.0 + (i // 2) * pitch,
                -d / 2.0 + (0.6 if i % 2 else 0.0) - 0.4,
                drill=0.0,
                pad_diameter=0.25,
                name=str(i + 1),
            )
            for i in range(n)
        ]
        self._pads += [
            Pad(sx * (w / 2.0 - 0.3), 0.0, drill=0.9, pad_diameter=1.5, name=f"SH{k}")
            for k, sx in enumerate((-1, 1), 1)
        ]
        self.add_port(f"hdmi-{size}", w, h, (0.0, d / 2.0, h / 2.0), (0.0, 1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"HDMI_{self.size.upper()}",
            pads=self._pads,
            courtyard=(self._w + 0.5, self._d + 0.5),
        )


@part(
    category="Connectors/Memory",
    name="microSD socket",
    standard="push-push, 11 x 15 mm",
)
class MicroSDSocket(ElectronicComponent):
    """microSD card socket (SMD); the card slides in from local -Y (``port``).

    Example::

        from cadbuildr.electronics import MicroSDSocket

        MicroSDSocket()
    """

    def __init__(self):
        super().__init__()
        w, d, h = 11.5, 14.5, 1.8
        y_front, y_back = -d / 2.0, d / 2.0
        # Stamped metal outer shell.
        add_box(self, w, d, h, z0=0.0)
        # Hollow microSD card entry slot from the -Y front face.
        add_box_y(self, 11.05, 1.15, y_front - 0.02, y_back - 1.2, cz=0.85, cut=True)
        # Top-cover inspection & spring-tab cutouts (characteristic Hirose/Molex silhouette).
        add_box(self, 4.6, 3.6, 0.6, cx=0.0, cy=-1.5, z0=h - 0.5, cut=True)
        add_box(self, 6.2, 2.0, 0.6, cx=0.0, cy=3.6, z0=h - 0.5, cut=True)
        # Rear SMD signal fingers + 4 corner shield tabs.
        for i in range(8):
            add_box(self, 0.5, 1.0, 0.2, cx=-3.85 + i * 1.1, cy=y_back + 0.35, z0=0.0)
        for sx in (-1, 1):
            for sy in (-1, 1):
                add_box(self, 0.7, 1.6, 0.3, cx=sx * (w / 2.0 + 0.25), cy=sy * 4.0, z0=0.0)
        self.paint(COLORS.metal_shell)
        self._pads = [
            Pad(-3.85 + i * 1.1, 5.9, drill=0.0, pad_diameter=0.7, name=str(i + 1))
            for i in range(8)
        ]
        self._pads += [
            Pad(sx * 6.0, sy * 4.0, drill=0.0, pad_diameter=1.4, name=f"SH{k}")
            for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1)), 1)
        ]
        self.add_port("microsd", w, h, (0.0, y_front, h / 2.0), (0.0, -1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="MICROSD_PUSH", pads=self._pads, courtyard=(12.5, 15.5))


@part(category="Connectors/Network", name="RJ45 Ethernet jack", standard="8P8C")
class RJ45(ElectronicComponent):
    """RJ45 (8P8C) Ethernet jack — large shielded box with 8 pins; mouth at local -Y.

    Example::

        from cadbuildr.electronics import RJ45

        RJ45()

    Interfaces (default inputs, mm): ``port`` ConnectorPort at (0, -10.5,
    6.75), facing -Y.
    """

    def __init__(self):
        super().__init__()
        w, d, h = 16.0, 21.0, 13.5
        y_front = -d / 2.0
        # Shielded outer metal housing.
        add_box(self, w, d, h, z0=0.0)
        # Authentic stepped 8P8C (RJ45) hollow plug cavity from the -Y face:
        # wide main body (11.8 x 6.8 mm) + upper latch step (6.2 x 2.0 mm) + tab notch (4.2 x 1.5 mm).
        z_bot = 1.6
        cavity_pts = [
            (-5.9, z_bot),
            (5.9, z_bot),
            (5.9, z_bot + 6.8),
            (3.1, z_bot + 6.8),
            (3.1, z_bot + 8.8),
            (2.1, z_bot + 8.8),
            (2.1, z_bot + 10.3),
            (-2.1, z_bot + 10.3),
            (-2.1, z_bot + 8.8),
            (-3.1, z_bot + 8.8),
            (-3.1, z_bot + 6.8),
            (-5.9, z_bot + 6.8),
        ]
        add_polygon_y(self, cavity_pts, y_front - 0.02, y_front + 13.0, cut=True)
        # Two recessed LED indicator windows on the upper front corners.
        for sx in (-1, 1):
            add_box_y(
                self,
                2.6,
                2.0,
                y_front - 0.02,
                y_front + 1.2,
                cx=sx * 5.2,
                cz=h - 2.1,
                cut=True,
            )
        # 8 contact fingers inside the cavity roof.
        for i in range(8):
            add_box_y(
                self,
                0.45,
                0.4,
                y_front + 4.5,
                y_front + 12.8,
                cx=-3.57 + i * 1.02,
                cz=z_bot + 6.3,
            )

        # 8 signal pins (two staggered rows) + 2 shield mounting posts.
        self._pads = []
        for i in range(8):
            row = i % 2
            self._pads.append(
                Pad(
                    -4.45 + i * 1.27,
                    5.0 + row * 2.54,
                    drill=0.9,
                    pad_diameter=1.6,
                    name=str(i + 1),
                )
            )
        self._pads += [
            Pad(-7.0, 6.0, drill=3.2, pad_diameter=4.0, name="SH1"),
            Pad(7.0, 6.0, drill=3.2, pad_diameter=4.0, name="SH2"),
        ]
        for pad in self._pads:
            add_cylinder_z(self, 0.35, 3.0, cx=pad.x, cy=pad.y, z0=-3.0)
        self.paint(COLORS.metal_shell)
        self.add_port("rj45", w, h, (0.0, y_front, h / 2.0), (0.0, -1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="RJ45", pads=self._pads, courtyard=(17.0, 22.0))


@part(
    category="Connectors/Power",
    name="DC barrel jack",
    standard="5.5 x 2.1 / 5.5 x 2.5 mm, CUI PJ-002A / PJ-002B",
    configurations={
        "5.5 x 2.1 mm (PJ-002A)": dict(pin="2.1"),
        "5.5 x 2.5 mm (PJ-002B)": dict(pin="2.5"),
    },
)
class BarrelJack(ElectronicComponent):
    """Through-hole DC barrel power jack; the plug enters from local -Y.

    Body after the Same Sky (CUI) PJ-002A / PJ-002B datasheet
    (https://www.sameskydevices.com/product/resource/pj-002a.pdf): a
    9.0 x 14.0 x 11.0 mm housing with a 6.3 mm bore for the 5.5 mm plug and
    the centre pin (2.0 mm for 5.5 x 2.1 plugs, 2.5 mm for 5.5 x 2.5) inside
    — the bore is open, the pin stands in it.

    Estimated: bore axis 6.5 mm above the board, bore depth 10 mm, pad
    positions (the land pattern of the original library model).

    Example::

        from cadbuildr.electronics import BarrelJack

        BarrelJack(pin="2.1")

    Interfaces (default inputs, mm): ``port`` ConnectorPort at (0, -7, 5.5),
    facing -Y.

    Args:
        pin: plug inner diameter the jack takes (``2.1`` or ``2.5``).
    """

    PINS: ClassVar[dict] = {"2.1": 2.0, "2.5": 2.5}
    BORE_D: ClassVar[float] = 6.3
    BORE_DEPTH: ClassVar[float] = 10.0
    AXIS_Z: ClassVar[float] = 6.5
    W: ClassVar[float] = 9.0
    L: ClassVar[float] = 14.0
    H: ClassVar[float] = 11.0

    def __init__(self, pin: OneOf[PINS] = "2.1"):
        super().__init__()
        if pin not in self.PINS:
            raise FootprintError(f"Unknown barrel pin {pin!r}; pick {list(self.PINS)}")
        self.pin = pin
        self._pads = [
            Pad(-3.5, 4.0, drill=1.5, pad_diameter=2.6, name="TIP"),
            Pad(3.5, 4.0, drill=1.5, pad_diameter=2.6, name="SLEEVE"),
            Pad(0.0, -2.0, drill=1.5, pad_diameter=2.6, name="SW"),
        ]
        for pad in self._pads:
            add_cylinder_z(self, 0.5, 5.0, cx=pad.x, cy=pad.y, z0=-3.0)
        add_box(self, self.W, self.L, self.H, z0=0.0)
        y_front = -self.L / 2.0
        add_cylinder_y(
            self,
            self.BORE_D / 2.0,
            y_front - 0.01,
            y_front + self.BORE_DEPTH,
            cz=self.AXIS_Z,
            cut=True,
        )
        add_cylinder_y(
            self,
            self.PINS[pin] / 2.0,
            y_front + 1.5,
            y_front + self.BORE_DEPTH + 0.01,
            cz=self.AXIS_Z,
        )
        self.paint(COLORS.plastic_black)
        self.add_port(
            f"barrel-5.5x{pin}", self.W, self.H, (0.0, y_front, self.H / 2.0), (0.0, -1.0, 0.0)
        )
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="BARREL_JACK", pads=self._pads, courtyard=(10.0, 15.0))


@part(
    category="Connectors/Audio",
    name="3.5 mm audio jack",
    standard="3.5 mm TRRS, PJ-320 class SMD body",
)
class AudioJack(ElectronicComponent):
    """3.5 mm TRRS headphone / microphone jack (SMD); the plug enters from
    local -Y through a round nose standing proud of the body.

    Estimated: a PJ-320 class body (6.0 x 12.0 x 5.0 mm, 5.0 mm nose 2 mm
    long, plug axis 2.5 mm above the board) and its pad positions.

    Example::

        from cadbuildr.electronics.components import AudioJack

        AudioJack()

    Interfaces (default inputs, mm): ``port`` ConnectorPort at (0, -8, 2.5),
    facing -Y.
    """

    W: ClassVar[float] = 6.0
    L: ClassVar[float] = 12.0
    H: ClassVar[float] = 5.0
    NOSE_D: ClassVar[float] = 5.0
    NOSE_L: ClassVar[float] = 2.0

    def __init__(self):
        super().__init__()
        self._pads = [
            Pad(sx * 3.4, y, drill=0.0, pad_diameter=1.2, name=f"{n}")
            for n, (sx, y) in enumerate(((-1, -3.0), (1, -1.0), (-1, 2.0), (1, 4.5)), 1)
        ]
        add_box(self, self.W, self.L, self.H, z0=0.0)
        y_front = -self.L / 2.0
        add_cylinder_y(
            self, self.NOSE_D / 2.0, y_front - self.NOSE_L, y_front + 0.01, cz=self.H / 2.0
        )
        add_cylinder_y(
            self, 1.8, y_front - self.NOSE_L - 0.01, y_front + 6.0, cz=self.H / 2.0, cut=True
        )
        self.paint(COLORS.plastic_black)
        self.add_port(
            "audio-3.5",
            self.W,
            self.H,
            (0.0, y_front - self.NOSE_L, self.H / 2.0),
            (0.0, -1.0, 0.0),
        )
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="AUDIO_JACK_3.5", pads=self._pads, courtyard=(7.0, 15.0))


__all__ = [
    "PinHeader",
    "FemaleHeader",
    "ScrewTerminal",
    "USBTypeA",
    "USBMicroB",
    "USBTypeC",
    "HDMIConnector",
    "MicroSDSocket",
    "JSTConnector",
    "RJ45",
    "BarrelJack",
    "AudioJack",
]
