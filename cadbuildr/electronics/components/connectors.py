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
from .._solids import add_box, add_cylinder_z, add_pin_z
from ..errors import FootprintError
from ..footprint import (
    ElectronicComponent,
    Footprint,
    Pad,
    grid_pads,
)
from ..interfaces import HeaderPins, HeaderSocket


def _check_grid(kind: str, positions: int, rows: int) -> None:
    if positions < 1 or rows < 1:
        raise FootprintError(
            f"{kind}: positions and rows must be >= 1 (got {positions} x {rows})"
        )


@part(
    category="Connectors/Headers",
    name="Pin header (male)",
    standard='0.1" / 2.0 / 1.27 mm pitch',
    configurations={
        "1x8": dict(positions=8, rows=1),
        "2x20 (Pi GPIO)": dict(positions=20, rows=2),
        "1x15 (Nano)": dict(positions=15, rows=1),
    },
)
class PinHeader(ElectronicComponent):
    """Male pin header, ``rows`` x ``positions`` on a square grid.

    Anchor ``mate`` (+Z up, on top of the plastic) carries ``HeaderPins``: a
    ``FemaleHeader`` with the same grid plugs onto it.

    Args:
        positions: pins per row.
        rows: number of rows (1 or 2).
        pitch: pin pitch.
    """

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
        add_box(self, base_w, base_d, 2.5, z0=0.0)
        self.paint(COLORS.plastic_black)
        # Square posts coincident with the pads.
        for pad in self._pads:
            add_pin_z(self, pad.x, pad.y, 0.64, top=6.0, bottom=-3.0)
        self.paint(COLORS.gold)
        mate = self.add_anchor(make_anchor("mate", (0.0, 0.0, 2.5)))
        self.add_interface(
            HeaderPins(rows=rows, positions=positions, pitch=pitch), mate
        )
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"PINHDR_{self.rows}x{self.positions}",
            pads=self._pads,
            courtyard=(self.positions * self.pitch, self.rows * self.pitch),
        )


@part(
    category="Connectors/Headers",
    name="Female header (socket)",
    standard='0.1" Dupont-style socket',
    configurations={
        "1x8": dict(positions=8, rows=1),
        "1x6": dict(positions=6, rows=1),
        "2x20 (Pi HAT)": dict(positions=20, rows=2),
    },
)
class FemaleHeader(ElectronicComponent):
    """Female header socket (Arduino shield / Dupont style), ``rows`` x
    ``positions``, 8.5 mm tall.

    Anchor ``mate`` on the socket entry face (+Z out of it) carries
    ``HeaderSocket``; ``connect`` it to a ``PinHeader``'s ``mate``.

    Args:
        positions: contacts per row.
        rows: number of rows (1 or 2).
        pitch: contact pitch.
        height: socket height above the board.
    """

    def __init__(
        self,
        positions: Num(min=1, max=50, step=1, unit=None, integer=True) = 8,
        rows: OneOf[[1, 2]] = 1,
        pitch: OneOf[HEADER_PITCHES] = PITCH_100,
        height: Num(min=4.0, max=12.0, step=0.5) = 8.5,
    ):
        super().__init__()
        positions, rows = int(positions), int(rows)
        _check_grid("FemaleHeader", positions, rows)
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
    category="Connectors/USB", name="USB Type-A receptacle", standard="USB 2.0 Type-A"
)
class USBTypeA(ElectronicComponent):
    """Through-hole USB Type-A host receptacle (the metal box); mouth at local -Y."""

    def __init__(self):
        super().__init__()
        # Metal shell.
        add_box(self, 14.5, 13.0, 6.5, z0=0.0)
        self.paint(COLORS.metal_shell)
        # Dark plastic insert visible at the mouth.
        add_box(self, 11.5, 2.0, 4.0, cy=-5.0, z0=1.2)
        self.paint(COLORS.plastic_black)

        # 4 signal pins in a row + 2 board-lock through-holes.
        self._pads = [
            Pad(-3.5 + i * 2.0, 4.0, drill=0.9, pad_diameter=1.6, name=str(i + 1))
            for i in range(4)
        ]
        self._pads += [
            Pad(-6.5, 4.5, drill=2.3, pad_diameter=3.0, name="SH1"),
            Pad(6.5, 4.5, drill=2.3, pad_diameter=3.0, name="SH2"),
        ]
        for pad in self._pads:
            add_cylinder_z(self, 0.35, 6.0, cx=pad.x, cy=pad.y, z0=-3.0)
        self.paint(COLORS.tin)
        self.add_port("usb-a", 14.5, 6.5, (0.0, -6.5, 3.25), (0.0, -1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="USB_A_TH", pads=self._pads, courtyard=(15.0, 14.0))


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
    standard="USB Type-C (16-pin, mid-mount SMD)",
)
class USBTypeC(ElectronicComponent):
    """USB Type-C receptacle (16-pin SMD + 4 shell tabs); mouth at local +Y."""

    def __init__(self):
        super().__init__()
        add_box(self, 8.94, 7.3, 3.16, z0=0.0)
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
        self.add_port("usb-c", 8.94, 3.16, (0.0, 3.65, 1.58), (0.0, 1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="USB_C_16P", pads=self._pads, courtyard=(9.5, 8.5))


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


@part(
    category="Connectors/Board-to-wire",
    name="JST connector (vertical)",
    standard="JST PH / XH / SH",
)
class JSTConnector(ElectronicComponent):
    """JST wire-to-board header (vertical, through-hole PH / XH, SMD SH).

    The plug comes in from the top: ``port`` points +Z.

    Args:
        series: JST family (pitch / body: PH 2.0 mm, XH 2.5 mm, SH 1.0 mm).
        positions: number of contacts.
    """

    SERIES: ClassVar[dict] = {
        "PH": {"pitch": 2.0, "depth": 4.5, "height": 6.0, "extra": 3.9, "drill": 0.7},
        "XH": {"pitch": 2.5, "depth": 5.75, "height": 7.0, "extra": 4.9, "drill": 0.9},
        "SH": {"pitch": 1.0, "depth": 4.25, "height": 2.9, "extra": 3.0, "drill": 0.0},
    }

    def __init__(
        self,
        series: OneOf[SERIES] = "PH",
        positions: Num(min=2, max=16, step=1, unit=None, integer=True) = 2,
    ):
        super().__init__()
        if series not in self.SERIES:
            raise FootprintError(
                f"Unknown JST series {series!r}; pick {list(self.SERIES)}"
            )
        positions = int(positions)
        _check_grid("JSTConnector", positions, 1)
        s = self.SERIES[series]
        self.series, self.positions, self.pitch = series, positions, s["pitch"]
        width = (positions - 1) * s["pitch"] + s["extra"]
        self._width, self._depth = width, s["depth"]
        smd = s["drill"] == 0.0
        self._pads = grid_pads(
            1,
            positions,
            s["pitch"],
            s["pitch"],
            drill=s["drill"],
            pad_diameter=0.6 if smd else s["drill"] + 0.6,
        )
        add_box(self, width, s["depth"], s["height"], z0=0.0)
        self.paint("#f2efe6" if series != "SH" else "#f6f4ee")
        self.add_port(
            f"jst-{series.lower()}-{positions}",
            width - 1.0,
            s["depth"] - 1.0,
            (0.0, 0.0, float(s["height"])),
            (0.0, 0.0, 1.0),
        )
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(
            name=f"JST_{self.series}_{self.positions}",
            pads=self._pads,
            courtyard=(self._width + 0.5, self._depth + 0.5),
        )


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


@part(category="Connectors/Power", name="DC barrel jack", standard="5.5 x 2.1 mm")
class BarrelJack(ElectronicComponent):
    """DC barrel power jack (5.5 x 2.1 mm) — black body; plug enters from local -Y."""

    def __init__(self):
        super().__init__()
        # The protruding barrel (cosmetic) + pins, then the body colour last
        # so the black housing dominates the single-colour Part.
        add_cylinder_z(self, 3.5, 2.0, cy=-7.5, z0=4.0)
        self._pads = [
            Pad(-3.5, 4.0, drill=1.5, pad_diameter=2.6, name="TIP"),
            Pad(3.5, 4.0, drill=1.5, pad_diameter=2.6, name="SLEEVE"),
            Pad(0.0, -2.0, drill=1.5, pad_diameter=2.6, name="SW"),
        ]
        for pad in self._pads:
            add_cylinder_z(self, 0.5, 5.0, cx=pad.x, cy=pad.y, z0=-3.0)
        add_box(self, 9.0, 14.0, 11.0, z0=0.0)
        self.paint(COLORS.plastic_black)
        self.add_port("barrel-5.5x2.1", 9.0, 11.0, (0.0, -7.0, 5.5), (0.0, -1.0, 0.0))
        self.add_seat()

    def footprint(self) -> Footprint:
        return Footprint(name="BARREL_JACK", pads=self._pads, courtyard=(10.0, 15.0))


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
]
