"""Pack internals: cell holders (square / honeycomb), the cylindrical
``CellPack`` and a prismatic
``CompressionFixture`` sized from the cell's preload and swelling force.

Rules from the published sources:

- Commercial spacers grip at cell max - 0.1 to - 0.2 mm (18650 bore 18.4
  [S63] https://zbotic.in/product/fireproof-3-x-6-18650-battery-holder-with-18-4mm-bore-diameter/ ;
  18.6 entrance / 18.3 top [S64]). Printed holders need positive clearance:
  +0.3 mm diametral snug, +1.0 mm free drop (CADbuildr practice, unsourced).
- Web >= 1.6 mm printed (4 x 0.4 mm lines, CADbuildr practice).
- Cell gap >= 2 mm for propagation; 3 mm plus 100 um mica for high energy
  (NASA [S145] https://ntrs.nasa.gov/api/citations/20150020936/downloads/20150020936.pdf).
- Cups >= 10 mm at both ends so both ends are supported [S148].
- Honeycomb row pitch = pitch x sqrt(3)/2 (derived): ~13 % smaller footprint.
- Leave >= 2 mm free above the positive caps for venting [S147]
  https://ul.org/wp-content/uploads/2024/11/Finegan_ULBatterySafetySeminar_Aug2020_0.pdf
- Thermistor at the geometric centre of the cell block [S125]
  https://www.batterydesign.net/how-many-temperature-sensors-are-required/
"""

from __future__ import annotations

import math
from typing import ClassVar, List, Optional, Tuple

from cadbuildr.foundation import Assembly, Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace, ScrewHole
from cadbuildr.foundation.library import Num, OneOf
from cadbuildr.electronics._library import (
    assembly,
    part,
)  # ids electronics.batteries:<Class>
from cadbuildr.stdlib.choices import pick

from ._geom import box, cylinders, datum, slab
from .cells import CELLS, PrismaticCell, cylindrical_envelope, prismatic
from .errors import LayoutError, LoadError, UnknownValueError
from .interconnect import NICKEL, strip_grade, strip_rating

CELL_BLUE = "#2f6db5"
PCB_GREEN = "#1f6f43"
PAD_TAN = "#d8c9a3"  # insulating pad (fish paper)
NYLON_BLACK = "#2b2d31"
FIXTURE_ALU = "#c4c8ce"

HOLDER_WEB = 1.6  # thinnest printable web (4 x 0.4 mm lines), CADbuildr practice
HOLDER_LEDGE = 1.2  # ledge under the cell end (legacy CADbuildr value)
HOLDER_DEPTH = 10.0  # >= 10 mm cups at both ends [S148]
WELD_WINDOW = 0.6  # weld window diameter / cell diameter (CADbuildr practice)
# Diametral fit of a pocket over the cell max diameter.
FITS = {
    "snug": 0.3,  # printed, slides in by hand (CADbuildr practice, unsourced)
    "free": 1.0,  # printed free-drop tray (CADbuildr practice, unsourced)
    "commercial": -0.15,  # elastic grip, midpoint of -0.1..-0.2 [S63][S64] (derived)
}
PROPAGATION_GAP = 2.0  # minimum cell-to-cell gap for propagation [S145]
HIGH_ENERGY_GAP = 3.0  # with G10/FR4 plates + mica sleeves [S145]
MICA = 0.1  # 100 um mica sleeve [S145]
VENT_CLEARANCE = 2.0  # free space above the positive caps [S147]
HONEYCOMB_ROW = math.sqrt(3.0) / 2.0  # row pitch / pitch (derived)

# Balancer board of the legacy CellPack (CADbuildr values): 1.6 mm FR-4 +
# 3.4 mm of parts = the 5 mm board users ask for; 1 mm insulating pad.
BMS_PCB = 1.6
BMS_PARTS = 3.4
BMS_INSULATION = 1.0
# Legacy 5-pin header block (12.5 wide), kept only as a back-compat constant:
# CellPack now sizes the header from ``cadbuildr.electronics.balance_header``
# (JST XH, S + 1 pins, 14.9 mm wide for 4S [S81]).
BALANCE_HEADER = (12.5, 5.75, 7.0)
BALANCE_HEADER_INSET = 5.0


def cell_grid(
    nx: int, ny: int, pitch: float, grid: str = "square"
) -> List[Tuple[float, float]]:
    """Cell centres, centred on the origin; X columns, Y rows. Honeycomb
    rows are ``pitch * sqrt(3)/2`` apart with odd rows offset half a pitch."""
    if grid not in ("square", "honeycomb"):
        raise LayoutError(f"Unknown grid {grid!r}; pick 'square' or 'honeycomb'")
    if nx < 1 or ny < 1:
        raise LayoutError("columns and rows must be >= 1")
    row = pitch * (HONEYCOMB_ROW if grid == "honeycomb" else 1.0)
    shift = pitch / 2.0 if grid == "honeycomb" and ny > 1 else 0.0
    x0 = -((nx - 1) * pitch + shift) / 2.0
    y0 = -(ny - 1) * row / 2.0
    return [
        (x0 + i * pitch + (shift if j % 2 else 0.0), y0 + j * row)
        for i in range(nx)
        for j in range(ny)
    ]


def holder_pitch(
    d: float,
    fit: str = "snug",
    web: float = HOLDER_WEB,
    gap: Optional[float] = None,
    mica: bool = False,
) -> Tuple[float, float]:
    """``(bore, pitch)`` for cells of max diameter ``d``: bore = d (+ mica
    sleeve) + fit; the cell-to-cell gap is the larger of bore clearance +
    web and ``gap``."""
    if fit not in FITS:
        raise LayoutError(f"Unknown fit {fit!r}; pick {list(FITS)}")
    de = d + (2 * MICA if mica else 0.0)
    bore = de + FITS[fit]
    g = max(bore - de + web, gap or 0.0)
    return bore, de + g


@part(
    category="Batteries",
    name="Cell holder",
    standard="Cylindrical cell holder bracket, square or honeycomb grid",
    configurations={
        "18650 3 x 4 square, snug": dict(cell="18650", columns=3, rows=4),
        "18650 4 x 4 honeycomb": dict(
            cell="18650", columns=4, rows=4, grid="honeycomb"
        ),
        "21700 3 x 3, 2 mm gap": dict(cell="21700", columns=3, rows=3, gap=2.0),
    },
)
class CellHolder(Part):
    """One end bracket of a cylindrical cell block: a plate with ``depth``
    deep cups on a square or honeycomb grid, a ledge under each cell and a
    weld window through it.

    Frame: centred, z = 0 the outer face (``bottom`` ``PlaneFace``, the
    strip side); ``cell_seat`` (+Z) is the ledge the cell ends rest on.
    ``self.pitch``, ``self.bore``, ``self.gap`` (cell surface to surface),
    ``self.centres`` and ``self.footprint`` (W x D) describe the layout.

    Example::

        from cadbuildr.electronics.batteries import CellHolder

        CellHolder(cell="18650", columns=3, rows=4)

    Args:
        cell: size or SKU (envelope from the catalogue max).
        columns: cells along X.
        rows: cells along Y.
        grid: ``square`` or ``honeycomb``.
        fit: ``snug`` +0.3 / ``free`` +1.0 printed, ``commercial`` -0.15.
        gap: minimum cell-to-cell gap (2 mm propagation, 3 mm + mica high energy).
        mica: 100 um mica sleeve per cell.
        web: printed web between cups.
        depth: cup depth (>= 10 mm).
    """

    def __init__(
        self,
        cell: OneOf[["18650", "21700", "26650", "20700", "18500"]] = "18650",
        columns: Num(min=1, max=16, step=1, unit=None, integer=True) = 3,
        rows: Num(min=1, max=16, step=1, unit=None, integer=True) = 4,
        grid: OneOf[["square", "honeycomb"]] = "square",
        fit: OneOf[list(FITS)] = "snug",
        gap: Optional[float] = None,
        mica: bool = False,
        web: Num(min=1.2, max=5, step=0.2) = HOLDER_WEB,
        depth: Num(min=10, max=30, step=1) = HOLDER_DEPTH,
    ):
        if float(depth) < HOLDER_DEPTH:
            raise LayoutError(f"cups must be >= {HOLDER_DEPTH} mm deep [S148]")
        d, _ = cylindrical_envelope(cell)
        self.bore, self.pitch = holder_pitch(d, fit, float(web), gap, mica)
        self.gap = self.pitch - d - (2 * MICA if mica else 0.0)
        nx, ny = int(columns), int(rows)
        self.centres = cell_grid(nx, ny, self.pitch, grid)
        xs = [c[0] for c in self.centres]
        ys = [c[1] for c in self.centres]
        W = max(xs) - min(xs) + self.bore + 2 * float(web)
        D = max(ys) - min(ys) + self.bore + 2 * float(web)
        self.footprint, self.grid, self.cell = (W, D), grid, cell
        slab(self, W, D, 0.0, float(depth), r=2.0)
        cylinders(
            self, self.centres, self.bore / 2, HOLDER_LEDGE, depth + 0.01, cut=True
        )
        cylinders(
            self,
            self.centres,
            d * WELD_WINDOW / 2,
            -0.01,
            HOLDER_LEDGE + 0.01,
            cut=True,
        )
        self.paint(NYLON_BLACK)
        datum(self, "bottom", 0.0, True)
        datum(self, "cell_seat", HOLDER_LEDGE, False)
        self.size = (W, D, float(depth))


# --------------------------------------------------------------------------- #
# Cylindrical cell pack
# --------------------------------------------------------------------------- #


@assembly(
    category="Batteries",
    name="Cell pack",
    standard="NsMp cylindrical cells in printed holders",
    configurations={
        "4S4P 26650": dict(cell="26650", series=4, parallel=4),
        "4S2P 18650": dict(cell="18650", series=4, parallel=2),
        "3S1P 21700": dict(cell="21700", series=3, parallel=1),
        "4S2P 18650, 2 mm gap, vent plenum": dict(
            cell="18650", series=4, parallel=2, gap=2.0, plenum=True
        ),
    },
)
class CellPack(Assembly):
    """``series`` x ``parallel`` cylindrical cells standing upright in a pair
    of printed holder brackets, with nickel strips and a balancer board on top.

    Series groups run along X, the cells of a parallel group along Y; groups
    alternate polarity so the strips join neighbours, which means the
    positive caps vent **both** up and down (``self.vent_faces``). With
    ``plenum=True`` a ``VENT_CLEARANCE`` (2 mm [S147]) frame sits under the
    bottom strips and over the top strips so the caps have room to vent,
    and the board sits on the top frame.

    Strips: one table-B stock strip per row (``strip`` thickness x width,
    ``strip_layers`` stacked). With ``group_current`` the series link current
    is shared by the ``parallel`` row strips and checked against table B
    [S76] (``self.strip_grade``; CurrentLimitError above acceptable).

    Parts: ``holder``, ``cells``, ``strips_bottom``, ``strips_top``, ``bms``
    (and ``plenum_bottom`` / ``plenum_top``), each seated face to face.
    The balance header is a JST XH with ``series + 1`` pins
    (``self.balance_pins``).
    Frame: centred in XY, z = 0 the pack underside (``bottom`` ``PlaneFace``,
    exposed). The holder exposes ``thermistor_centre`` at the block centre
    [S125].

    Example::

        from cadbuildr.electronics.batteries import CellPack

        CellPack(cell="26650", series=4, parallel=4)

    Args:
        cell: cylindrical cell (``CELLS``: pocket envelope never below a
            sourced datasheet max).
        series: cells in series (groups along X).
        parallel: cells in parallel per group (along Y).
        bms: put the balancer board on top.
        gap: minimum cell-to-cell gap (None = fit + web, 1.9 mm).
        mica: 100 um mica sleeve per cell [S145].
        plenum: add 2 mm vent clearance frames at both cap faces [S147].
        strip: table-B strip ``"<t> x <w>"``.
        strip_layers: stacked strips.
        group_current: continuous pack current (A) to check the strips.
        cell_voltage: nominal cell voltage (default: legacy ``CELLS`` value)
            (V).
        capacity_ah: cell capacity (Ah, from the datasheet: the catalogue has
            none) for the Wh check.

    ``pack.check()`` reports (``assembly.check()`` shape): Wh vs
    the 100 Wh / 20 Wh-per-cell air limits [S139], strip current (table B
    [S76]), creepage >= 1.25 mm between opposite-polarity strips [S137], cell
    gap >= 2 mm [S145], >= 2 mm free above the caps [S147] and, inside an
    ``Enclosure``, its lead glands against the measured cable OD [S110].
    The balancer board rests on a ``BMS_INSULATION`` (1 mm) insulating pad
    (``bms_pad``) laid on the top strips (or the top plenum frame).
    """

    CELLS: ClassVar[dict] = CELLS

    def __init__(
        self,
        cell: OneOf[CELLS] = "26650",
        series: Num(min=1, max=8, step=1, unit=None, integer=True) = 4,
        parallel: Num(min=1, max=8, step=1, unit=None, integer=True) = 4,
        bms: bool = True,
        gap: Optional[float] = None,
        mica: bool = False,
        plenum: bool = False,
        strip: OneOf[["0.2 x 7", "0.15 x 7", "0.3 x 7", "0.1 x 7"]] = "0.2 x 7",
        strip_layers: Num(min=1, max=4, step=1, unit=None, integer=True) = 1,
        group_current: Optional[float] = None,
        cell_voltage: Optional[float] = None,
        capacity_ah: Optional[float] = None,
    ):
        strip = pick("strip", strip, ["0.2 x 7", "0.15 x 7", "0.3 x 7", "0.1 x 7"])
        super().__init__()
        if cell not in CELLS:
            raise LayoutError(f"Unknown cell {cell!r}; pick {list(CELLS)}")
        c = CELLS[cell]
        s, p = int(series), int(parallel)
        if s < 1 or p < 1:
            raise LayoutError("series and parallel must be >= 1")
        self.name.value = f"pack_{s}s{p}p_{cell}"
        d, ln = c["d"], c["l"]
        bore, pitch = holder_pitch(d, "snug", HOLDER_WEB, gap, mica)
        self.gap = pitch - d - (2 * MICA if mica else 0.0)
        W, D = s * pitch + HOLDER_WEB, p * pitch + HOLDER_WEB
        st_one, sw = (float(v) for v in strip.split(" x "))
        strip_rating(st_one, sw)
        nl = int(strip_layers)
        st = st_one * nl
        self.strip_grade = None
        if group_current is not None:
            self.strip_grade = strip_grade(float(group_current) / p, st_one, sw, nl)
        pl = VENT_CLEARANCE if plenum else 0.0
        z_hold = pl + st  # underside of the holder
        z_cell0 = z_hold + HOLDER_LEDGE
        z_cell1 = z_cell0 + ln
        z_top = z_cell1 + HOLDER_LEDGE
        self.cell, self.series, self.parallel = cell, s, p
        v = cell_voltage if cell_voltage is not None else c.get("v")
        self.voltage = None if v is None else round(v * s, 2)
        self.cell_voltage = v
        self.capacity_ah = None if capacity_ah is None else float(capacity_ah)
        self.group_current = None if group_current is None else float(group_current)
        self.energy_wh = None
        self.vent_clearance = pl
        self.lead_glands: list = (
            []
        )  # (thread, min, max, od, strict), set by an Enclosure
        self.strip_nets: dict = {"top": {}, "bottom": {}}
        self.pitch, self.bore = pitch, bore
        self.vent_faces = ("top", "bottom") if s > 1 else ("top",)
        centres = cell_grid(s, p, pitch)

        holder = Part()
        holder.name.value = "holder"  # type: ignore[attr-defined]
        slab(holder, W, D, z_hold, z_hold + HOLDER_DEPTH, r=2.0)
        slab(holder, W, D, z_top - HOLDER_DEPTH, z_top, r=2.0)
        cylinders(
            holder, centres, bore / 2, z_cell0, z_hold + HOLDER_DEPTH + 0.01, cut=True
        )
        cylinders(
            holder, centres, bore / 2, z_top - HOLDER_DEPTH - 0.01, z_cell1, cut=True
        )
        cylinders(
            holder, centres, d * WELD_WINDOW / 2, z_hold - 0.01, z_top + 0.01, cut=True
        )
        holder.paint(NYLON_BLACK)
        datum(holder, "bottom", 0.0, True)
        datum(holder, "underside", z_hold, True)
        datum(holder, "cell_seat", z_cell0, False)
        datum(holder, "top", z_top, False)
        datum(holder, "thermistor_centre", z_top, False)
        self.ground(holder)
        self.holder = holder

        cells = Part()
        cells.name.value = "cells"  # type: ignore[attr-defined]
        cylinders(cells, centres, d / 2.0, z_cell0, z_cell1)
        cells.paint(CELL_BLUE)
        datum(cells, "bottom", z_cell0, True)
        self.connect(
            cells.interface("bottom"), holder.interface("cell_seat"), name="cells"
        )

        def strips(name: str, pairs, z0: float, z1: float, down: bool) -> Part:
            sp = Part()
            sp.name.value = name  # type: ignore[attr-defined]
            nets = self.strip_nets["bottom" if down else "top"]
            for i0, i1 in pairs:
                x0, x1 = centres[i0 * p][0], centres[i1 * p][0]
                net = nets.setdefault(
                    f"G{i0 + 1}" + (f"-G{i1 + 1}" if i1 != i0 else ""), []
                )
                for j in range(p):  # one strip per row, across the joined groups
                    y = centres[j][1]
                    lo = (min(x0, x1) - sw / 2, y - sw / 2, z0)
                    hi = (max(x0, x1) + sw / 2, y + sw / 2, z1)
                    box(sp, lo, hi)
                    net.append((lo[0], lo[1], hi[0], hi[1]))
                for i in {i0, i1}:  # cross strip tying a parallel group
                    x = centres[i * p][0]
                    lo = (x - sw / 2, centres[0][1] - sw / 2, z0)
                    hi = (x + sw / 2, centres[p - 1][1] + sw / 2, z1)
                    box(sp, lo, hi)
                    net.append((lo[0], lo[1], hi[0], hi[1]))
            sp.paint(NICKEL)
            datum(sp, "holder_face", z1 if down else z0, not down)
            datum(sp, "outer", z0 if down else z1, down)
            return sp

        bottom_pairs = [(i, min(i + 1, s - 1)) for i in range(0, s, 2)]
        top_pairs = [(0, 0)] + [(i, min(i + 1, s - 1)) for i in range(1, s, 2)]
        sb = strips("strips_bottom", bottom_pairs, pl, z_hold, True)
        self.connect(
            sb.interface("holder_face"),
            holder.interface("underside"),
            name="strips_bottom",
        )
        stp = strips("strips_top", top_pairs, z_top, z_top + st, False)
        self.connect(
            stp.interface("holder_face"), holder.interface("top"), name="strips_top"
        )
        z = z_top + st
        if plenum:
            # 2 mm frames around the cell block: open above / below the caps
            def frame(name: str, z0: float, z1: float, face: str, down: bool) -> Part:
                f = Part()
                f.name.value = name  # type: ignore[attr-defined]
                slab(f, W, D, z0, z1, r=2.0)
                slab(
                    f,
                    W - 2 * HOLDER_WEB,
                    D - 2 * HOLDER_WEB,
                    z0 - 0.01,
                    z1 + 0.01,
                    r=1.0,
                    cut=True,
                )
                f.paint(NYLON_BLACK)
                datum(f, "holder_face", z1 if down else z0, not down)
                datum(f, "outer", z0 if down else z1, down)
                return f

            pb = frame("plenum_bottom", 0.0, z_hold, "underside", True)
            self.connect(
                pb.interface("holder_face"),
                holder.interface("underside"),
                name="plenum_bottom",
            )
            pt = frame("plenum_top", z_top, z_top + st + pl, "top", False)
            self.connect(
                pt.interface("holder_face"), holder.interface("top"), name="plenum_top"
            )
            z = z_top + st + pl
            seat = pt.interface("outer")
        else:
            seat = stp.interface("outer")
        self.expose(holder.interface("bottom"), "bottom")
        if bms:
            # insulating pad between the strips and the board (1 mm)
            pad = Part()
            pad.name.value = "bms_pad"  # type: ignore[attr-defined]
            zb = z + BMS_INSULATION
            box(pad, (-W / 2 + 2, -D / 2 + 2, z), (W / 2 - 2, D / 2 - 2, zb))
            pad.paint(PAD_TAN)
            datum(pad, "bottom", z, True)
            datum(pad, "top", zb, False)
            self.connect(pad.interface("bottom"), seat, name="bms_pad")
            self.bms_pad = pad
            board = Part()
            board.name.value = "bms"  # type: ignore[attr-defined]
            box(
                board,
                (-W / 2 + 2, -D / 2 + 2, zb),
                (W / 2 - 2, D / 2 - 2, zb + BMS_PCB),
            )
            # JST XH with S + 1 pins: width (n - 1) * 2.5 + 4.9 [S81]
            from cadbuildr.electronics import balance_header

            hdr = balance_header(s)
            hw, hd, hh = hdr._width, hdr._depth, hdr._height
            self.balance_pins = s + 1
            box(
                board,
                (-hw / 2, D / 2 - 2 - BALANCE_HEADER_INSET - hd, zb + BMS_PCB),
                (hw / 2, D / 2 - 2 - BALANCE_HEADER_INSET, zb + BMS_PCB + hh),
            )
            for x in (-W / 4, W / 4):  # balancing MOSFET / resistor blocks
                box(
                    board,
                    (x - 4, -4, zb + BMS_PCB),
                    (x + 4, 4, zb + BMS_PCB + BMS_PARTS),
                )
            board.paint(PCB_GREEN)
            datum(board, "bottom", zb, True)
            self.connect(board.interface("bottom"), pad.interface("top"), name="bms")
            z = zb + BMS_PCB + max(BMS_PARTS, hh)
        self.size = (W, D, z)
        self.strip = (st_one, sw, nl)

    def __checks__(self) -> list:
        from .checks import pack_issues

        return pack_issues(self)

    def bom_line(self) -> dict:
        n = self.series * self.parallel
        v = "" if self.voltage is None else f", {self.voltage:g} V nominal"
        return {
            "item": f"{self.series}S{self.parallel}P {self.cell} pack ({n} cells{v})",
            "category": "Electronics",
        }


# --------------------------------------------------------------------------- #
# Prismatic compression fixture
# --------------------------------------------------------------------------- #


class _EndPlate(Part):
    """Compression end plate: rods outside the cell outline, cell face at
    z = 0 (``cell_face``, -Z), ``rod_<k>`` ``ScrewHole`` on the outer face."""

    def __init__(self, W, H, t, rods, rod, hole, cy):
        slab(self, W, H, 0.0, t, r=3.0, cy=cy)
        cylinders(self, rods, hole / 2.0, -0.01, t + 0.01, cut=True)
        self.paint(FIXTURE_ALU)
        a = self.add_anchor(
            make_anchor(
                "cell_face",
                (0.0, cy, 0.0),
                z_axis=(0.0, 0.0, -1.0),
                x_axis=(1.0, 0.0, 0.0),
            )
        )
        self.add_interface(PlaneFace(name="cell_face"), a)
        for k, (x, y) in enumerate(rods, start=1):
            self.add_interface(
                ScrewHole(size=rod, depth=t),
                self.add_anchor(make_anchor(f"rod_{k}", (x, y, t))),
                group="rods",
            )


@assembly(
    category="Batteries",
    name="Compression fixture",
    standard="Prismatic LFP stack between end plates and tie rods",
    configurations={
        "EVE LF304 x 4": dict(model="EVE LF304", cells=4),
        "EVE MB31 x 2, M10": dict(model="EVE MB31", cells=2, rod="M10"),
    },
)
class CompressionFixture(Assembly):
    """``cells`` prismatic LFP cells face to face between two end plates
    with four tie-rod holes, sized from the cell's compression data. The rods are not drawn: each plate exposes ``rod_<k>``
    (``ScrewHole``) on its outer face for stdlib rods / nuts to ``connect``.

    ``self.preload`` is the recommended module preload range (LF304 / MB31
    3-7 kN [S35][S37]); ``self.design_force`` the end-of-life swelling force
    the plates and rods must hold (LF304 30 kN, MB31 50 kN, CB310 40 kN), or
    ``design_force=`` when the datasheet gives none (LF280K, LF105: unknown,
    UnknownValueError). ``self.rod_stress`` = design force / (rods x the ISO
    898-1 stress area of ``rod``, from cadbuildr-stdlib) in MPa; pass
    ``rod_allowable`` (MPa, your rod's grade) to have it checked (LoadError).
    Rod and plate material strength are not in the sources, so nothing is
    claimed without it.

    Example::

        from cadbuildr.electronics.batteries import CompressionFixture

        CompressionFixture(model="EVE LF304", cells=4)

    Args:
        model: prismatic cell (``PRISMATIC``).
        cells: cells in the stack.
        plate: end plate thickness.
        margin: plate overhang past the cell.
        rod: tie-rod thread.
        design_force: force to design for (N), overrides the EOL swelling force.
        rod_allowable: allowable rod stress (MPa).
    """

    def __init__(
        self,
        model: OneOf[
            ["EVE LF304", "EVE MB31", "EVE LF280K", "EVE LF105"]
        ] = "EVE LF304",
        cells: Num(min=1, max=16, step=1, unit=None, integer=True) = 4,
        plate: Num(min=5, max=40, step=1) = 15.0,
        margin: Num(min=10, max=40, step=1) = 20.0,
        rod: OneOf[["M6", "M8", "M10", "M12", "M16"]] = "M10",
        design_force: Optional[float] = None,
        rod_allowable: Optional[float] = None,
    ):
        super().__init__()
        from cadbuildr.stdlib.standards.threads import clearance_diameter, thread

        s = prismatic(model)
        self.name.value = f"compression_{int(cells)}x_{model.replace(' ', '_')}"
        F = design_force if design_force is not None else s.swell_eol
        if F is None:
            raise UnknownValueError(
                f"{model}: the swelling force is unknown in the sources; pass design_force= (N)"
            )
        n = int(cells)
        self.preload, self.design_force = s.preload, float(F)
        area = thread(rod).stress_area
        self.rod_stress = round(self.design_force / (4 * area), 1)
        if rod_allowable is not None and self.rod_stress > float(rod_allowable):
            raise LoadError(
                f"{rod} rods at {self.rod_stress} MPa exceed {rod_allowable} MPa under "
                f"{self.design_force:.0f} N; use a larger rod"
            )
        hole = clearance_diameter(rod)
        stack = [PrismaticCell(model=model) for _ in range(n)]
        self.ground(stack[0])
        for k in range(1, n):
            self.connect(
                stack[k].interface("face_-y"),
                stack[k - 1].interface("face_+y"),
                name=f"cell_{k + 1}",
            )
        L, Hb = s.l, s.h_body
        mg, t = float(margin), float(plate)
        rx, ry_lo, ry_hi = L / 2 + mg / 2, Hb * 0.15, Hb * 0.85
        rods = [(x, y) for x in (-rx, rx) for y in (ry_lo, ry_hi)]
        W = L + 2 * mg
        self.plates = []
        for k, (side, cell) in enumerate((("-y", stack[0]), ("+y", stack[-1]))):
            pr = rods if side == "-y" else [(-x, y) for x, y in rods]
            pl = _EndPlate(W, Hb, t, pr, rod, hole, Hb / 2)
            pl.name.value = f"plate_{side}"  # type: ignore[attr-defined]
            self.connect(
                pl.interface("cell_face"),
                cell.interface(f"face_{side}"),
                name=f"plate_{side}",
            )
            self.plates.append(pl)
        self.cells = stack
        self.stack_length = n * s.t + 2 * t
        self.rod = rod


__all__ = [
    "BALANCE_HEADER",
    "BMS_PARTS",
    "BMS_PCB",
    "CellHolder",
    "CellPack",
    "CompressionFixture",
    "FITS",
    "HIGH_ENERGY_GAP",
    "PROPAGATION_GAP",
    "VENT_CLEARANCE",
    "cell_grid",
    "holder_pitch",
]
