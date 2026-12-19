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
        add_box(self, width, 8.0, 9.5, z0=0.0)
        # Screw heads (cosmetic); body colour painted last so it dominates.
        for pad in self._pads:
            add_cylinder_z(self, 1.4, 1.0, cx=pad.x, cy=2.5, z0=8.5)
        self.paint(COLORS.plastic_blue)
        self.add_port("screw-terminal", width, 5.0, (0.0, -4.0, 4.0), (0.0, -1.0, 0.0))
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
    tabs; mouth at local +Y (board edge)."""

    def __init__(self):
        super().__init__()
        add_box(self, 6.5, 1.5, 1.6, cy=-2.0, z0=0.4)
        add_box(self, 7.5, 5.0, 2.5, z0=0.0)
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
        add_box(self, w, d, h, z0=0.0)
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
    """microSD card socket (SMD); the card slides in from local -Y (``port``)."""

    def __init__(self):
        super().__init__()
        add_box(self, 11.5, 14.5, 1.8, z0=0.0)
        self.paint(COLORS.metal_shell)
        self._pads = [
            Pad(-3.85 + i * 1.1, 5.9, drill=0.0, pad_diameter=0.7, name=str(i + 1))
            for i in range(8)
        ]
        self._pads += [
            Pad(sx * 6.0, sy * 4.0, drill=0.0, pad_diameter=1.4, name=f"SH{k}")
            for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1)), 1)
        ]
        self.add_port("microsd", 11.5, 1.8, (0.0, -7.25, 0.9), (0.0, -1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="MICROSD_PUSH", pads=self._pads, courtyard=(12.5, 15.5))


@part(category="Connectors/Network", name="RJ45 Ethernet jack", standard="8P8C")
class RJ45(ElectronicComponent):
    """RJ45 (8P8C) Ethernet jack — large shielded box with 8 pins; mouth at local -Y."""

    def __init__(self):
        super().__init__()
        add_box(self, 16.0, 21.0, 13.5, z0=0.0)
        self.paint(COLORS.metal_shell)
        # Cable mouth.
        add_box(self, 12.0, 3.0, 9.0, cy=-9.5, z0=2.0)
        self.paint(COLORS.plastic_black)

        # 8 signal pins (two staggered rows) + 2 shield mounting posts.
        self._pads = []
        for i in range(8):
            row = i % 2
            self._pads.append(
                Pad(
                    -4.45 + i * 1.27,
                    6.0 + row * 2.54,
                    drill=0.9,
                    pad_diameter=1.6,
                    name=str(i + 1),
                )
            )
        self._pads += [
            Pad(-7.0, 8.0, drill=3.2, pad_diameter=4.0, name="SH1"),
            Pad(7.0, 8.0, drill=3.2, pad_diameter=4.0, name="SH2"),
        ]
        for pad in self._pads:
            add_cylinder_z(self, 0.35, 3.0, cx=pad.x, cy=pad.y, z0=-3.0)
        self.paint(COLORS.tin)
        self.add_port("rj45", 16.0, 13.5, (0.0, -10.5, 6.75), (0.0, -1.0, 0.0))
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
