"""Battery packs as enclosure contents: cylindrical cell packs (``CellPack``,
NsMp in printed cell holders with nickel strips and a balancer board),
printed cell trays (``CellTray``), pouch cells (``PouchCell``) and a
compression test fixture for a prismatic cell (``CellTestFixture``).

A ``CellPack`` is an ordinary content item: ``Enclosure(contents=[pack],
style=PrintedShell(closure="snap", gasket=1.5, wall=3.6), glands=[...])`` is
a sealed, screwless pack case (snap lid over an O-ring cord in the rim
groove, cable glands for the main and balance leads).

Cell data lives in ``cadbuildr.electronics.batteries.cells`` (``CELLS``, ``POUCH_CELLS``),
re-exported as ``hardware.CELLS`` and ``battery.POUCH_CELLS``.
"""

from __future__ import annotations

from typing import ClassVar, List, Tuple

from cadbuildr.foundation import (
    Assembly,
    Axis,
    Lathe,
    Line,
    Part,
    Point,
    Sketch,
    anchor_plane,
    make_anchor,
)
from cadbuildr.foundation.interfaces import PlaneFace, ScrewHole
from cadbuildr.foundation.library import Num, OneOf
from cadbuildr.electronics._library import (
    assembly,
    part,
)  # ids electronics.enclosures:<Class>

from .errors import EnclosureError
from .features import box, cylinders, rounded_polygon, slab
from .hardware import CELLS, NYLON_BLACK
from .styles.base import din912
from cadbuildr.electronics.batteries.pack import (
    BMS_PARTS,
    BMS_PCB,
)  # noqa: F401  (back-compat)

CELL_BLUE = "#2f6db5"
NICKEL = "#b9bcc0"
PCB_GREEN = "#1f6f43"
POUCH_SILVER = "#c9ccd1"
PRINT_ORANGE = "#e07a2e"
FIXTURE_ALU = "#c4c8ce"

# Pouch cells (TTWWLL naming): moved to ``cadbuildr.electronics.batteries.cells``;
# re-exported here for back-compat. New code: ``cadbuildr.electronics.batteries.PouchCell``.
from cadbuildr.electronics.batteries.cells import POUCH_CELLS  # noqa: E402

# Holder / strip / balancer constants live with ``CellPack`` in
# ``cadbuildr.electronics.batteries.pack``; re-exported for back-compat.
from cadbuildr.electronics.batteries.pack import (  # noqa: E402,F401
    BALANCE_HEADER,
    BALANCE_HEADER_INSET,
    BMS_INSULATION,
    HOLDER_DEPTH,
    HOLDER_LEDGE,
    HOLDER_WEB,
    WELD_WINDOW,
)


def _cell(name: str) -> dict:
    if name not in CELLS:
        raise EnclosureError(f"Unknown cell {name!r}; pick {list(CELLS)}")
    return CELLS[name]


def _lead_in(part: Part, x: float, y: float, z_top: float, r: float, c: float) -> None:
    """A 45 deg lead-in chamfer ``c`` mm on a round pocket of radius ``r``
    opening upward at ``z_top`` (lathe cut about the pocket axis).

    The profile plane is an anchor registered on the part: a free
    ``make_anchor`` plane renders on XY in the Prototype viewer."""
    k = len(part.anchors) if hasattr(part, "anchors") else 0
    a = part.add_anchor(
        make_anchor(
            f"lead_in_{k}_{x:.1f}_{y:.1f}",
            (x, y, 0.0),
            z_axis=(0.0, -1.0, 0.0),
            x_axis=(1.0, 0.0, 0.0),
        )
    )
    sk = Sketch(anchor_plane(a))
    eps = 0.01
    shape = rounded_polygon(
        sk,
        [
            (0.0, z_top + eps),
            (r + c + eps, z_top + eps),
            (r, z_top - c),
            (0.0, z_top - c),
        ],
        (0.0, 0.0, 0.0, 0.0),
    )
    axis = Axis(Line(Point(sk, 0.0, z_top - c), Point(sk, 0.0, z_top + eps)))
    part.add_operation(Lathe(shape, axis, cut=True))


def _grid(n_x: int, n_y: int, pitch: float) -> List[Tuple[float, float]]:
    x0 = -(n_x - 1) * pitch / 2.0
    y0 = -(n_y - 1) * pitch / 2.0
    return [(x0 + i * pitch, y0 + j * pitch) for i in range(n_x) for j in range(n_y)]


# --------------------------------------------------------------------------- #
# Cylindrical cell pack
# --------------------------------------------------------------------------- #


def _datum(part: Part, name: str, z: float, down: bool) -> None:
    part.add_interface(
        PlaneFace(name=name),
        part.add_anchor(make_anchor(name, (0.0, 0.0, z), z_down=down)),
    )


# ``CellPack`` moved to ``cadbuildr.electronics.batteries.pack`` (gap / mica / vent
# plenum / strip current options); re-exported here for back-compat.
from cadbuildr.electronics.batteries.pack import CellPack  # noqa: E402

# --------------------------------------------------------------------------- #
# Cell tray
# --------------------------------------------------------------------------- #


@part(
    category="Batteries",
    name="Cell tray",
    standard="Printed storage / charging tray for cylindrical cells",
    configurations={
        "18650, 4 x 5, 1 mm clearance": dict(cell="18650", columns=4, rows=5),
        "21700, 3 x 4": dict(cell="21700", columns=3, rows=4),
        "26650, 2 x 3": dict(cell="26650", columns=2, rows=3),
    },
)
class CellTray(Part):
    """A printed tray holding ``columns`` x ``rows`` cylindrical cells upright.

    Each pocket is the cell diameter + ``clearance`` (diametral), ``depth``
    of the cell length deep, with a 45 deg lead-in so a cell drops in, and a
    push-out hole through the floor. The outer vertical edges are rounded
    (``corner_radius``) because they are handled; the pocket rims are
    chamfered (lead-in), the top edge left sharp (it prints flat).

    Frame: centred in XY, z = 0 the underside (``bottom`` ``PlaneFace``).

    Example::

        from cadbuildr.electronics.enclosures import CellTray

        CellTray(cell="18650", columns=4, rows=5)

    Args:
        cell: cylindrical cell (``hardware.CELLS``).
        columns: pockets along X.
        rows: pockets along Y.
        clearance: diametral gap per pocket (1 mm = drops in freely).
        depth: pocket depth as a fraction of the cell length.
        wall: web between pockets and the outer wall.
        floor: floor under the cells.
        corner_radius: outer vertical corner radius.
    """

    CELLS: ClassVar[dict] = CELLS

    def __init__(
        self,
        cell: OneOf[CELLS] = "18650",
        columns: Num(min=1, max=12, step=1, unit=None, integer=True) = 4,
        rows: Num(min=1, max=12, step=1, unit=None, integer=True) = 5,
        clearance: Num(min=0.2, max=3, step=0.1) = 1.0,
        depth: Num(min=0.2, max=0.9, step=0.05, unit=None) = 0.4,
        wall: Num(min=1.2, max=5, step=0.2) = 2.0,
        floor: Num(min=1.0, max=5, step=0.2) = 2.0,
        corner_radius: Num(min=0, max=10, step=0.5) = 4.0,
    ):
        c = _cell(cell)
        nx, ny = int(columns), int(rows)
        if nx < 1 or ny < 1:
            raise EnclosureError("columns and rows must be >= 1")
        d = float(c["d"])
        r = (d + float(clearance)) / 2.0
        pitch = 2 * r + float(wall)
        W, D = nx * pitch + float(wall), ny * pitch + float(wall)
        f = float(floor)
        H = f + float(depth) * float(c["l"])
        lead = min(1.0, float(wall) / 2.0 - 0.2)
        self.cell, self.pockets, self.pocket_d = cell, nx * ny, 2 * r
        self.size = (W, D, H)
        slab(self, W, D, 0.0, H, r=float(corner_radius))
        centres = _grid(nx, ny, pitch)
        cylinders(self, centres, r, f, H + 0.01, cut=True)
        cylinders(self, centres, d / 4.0, -0.01, f + 0.01, cut=True)  # push-out
        for x, y in centres:
            _lead_in(self, x, y, H, r, lead)
        self.paint(PRINT_ORANGE)
        self.add_interface(
            PlaneFace(name="bottom"),
            self.add_anchor(make_anchor("bottom", z_down=True)),
        )


# --------------------------------------------------------------------------- #
# Pouch cell
# --------------------------------------------------------------------------- #


@part(
    category="Batteries",
    name="Pouch cell",
    standard="IEC 61960-3 prismatic (LiPo pouch) cell",
    configurations={"503450": dict(model="503450"), "8565150": dict(model="8565150")},
)
class PouchCell(Part):
    """A LiPo pouch cell lying flat (thickness along Z), tabs toward +X.

    Frame: centred in XY on the body, z = 0 the underside (``bottom``).

    Example::

        from cadbuildr.electronics.enclosures import PouchCell

        PouchCell(model="503450")

    Args:
        model: IEC designation (``POUCH_CELLS``).
    """

    MODELS: ClassVar[dict] = POUCH_CELLS

    def __init__(self, model: OneOf[POUCH_CELLS] = "503450"):
        if model not in self.MODELS:
            raise EnclosureError(
                f"Unknown pouch cell {model!r}; pick {list(self.MODELS)}"
            )
        m = self.MODELS[model]
        t, w, ln, tab = m["t"], m["w"], m["l"], m["tab"]
        self.model, self.voltage = model, m["v"]
        box(self, (-ln / 2, -w / 2, 0.0), (ln / 2, w / 2, t))
        for y in (-w / 4, w / 4):  # tabs at mid-thickness
            box(
                self,
                (ln / 2 - 0.01, y - 2.5, t / 2 - 0.1),
                (ln / 2 + tab, y + 2.5, t / 2 + 0.1),
            )
        self.paint(POUCH_SILVER)
        self.add_interface(
            PlaneFace(name="bottom"),
            self.add_anchor(make_anchor("bottom", z_down=True)),
        )


# --------------------------------------------------------------------------- #
# Prismatic cell test fixture
# --------------------------------------------------------------------------- #

# Thermocouple: a welded-bead type K probe of 30 AWG wire (~0.8 mm bead).
TC_BEAD = 0.8
TC_GROOVE = (
    1.5,
    1.2,
)  # groove width x depth: bead + 0.7 mm so the bead lies below the face
TC_POCKET = 3.0  # pocket diameter at the cell centre for the bead and a dab of paste
FIXTURE_ROD = "M8"  # tie rods (DIN 912 + DIN 934 nut)
FIXTURE_HOLE = 9.0  # ISO 273 medium clearance for M8
FIXTURE_NUT_H = 6.5  # DIN 934 M8 nut height


class PrismaticCell(Part):
    """A prismatic / large pouch cell standing on edge: ``length`` along X,
    ``thickness`` along Y, ``height`` along Z, terminals on top.

    Anchors: ``bottom`` (``PlaneFace``) and ``face_-y`` / ``face_+y`` (the
    two large faces, ``PlaneFace``, +Z out of the cell, +Y up)."""

    def __init__(
        self, length: float = 260.0, height: float = 100.0, thickness: float = 60.0
    ):
        L, H, T = float(length), float(height), float(thickness)
        box(self, (-L / 2, -T / 2, 0.0), (L / 2, T / 2, H))
        for x in (-L / 4, L / 4):  # M6 stud terminals
            cylinders(self, [(x, 0.0)], 6.0, H - 0.01, H + 3.0)
            cylinders(self, [(x, 0.0)], 3.0, H + 2.99, H + 15.0)
        self.paint(CELL_BLUE)
        self.size = (L, T, H)
        self.add_interface(
            PlaneFace(name="bottom"),
            self.add_anchor(make_anchor("bottom", z_down=True)),
        )
        for sy in (-1.0, 1.0):
            name = f"face_{'+' if sy > 0 else '-'}y"
            a = self.add_anchor(
                make_anchor(
                    name,
                    (0.0, sy * T / 2, H / 2),
                    z_axis=(0.0, sy, 0.0),
                    x_axis=(-sy, 0.0, 0.0),
                )
            )
            self.add_interface(PlaneFace(name=name), a)


class PressurePlate(Part):
    """Fixture clamping plate: a flat plate against the cell face with four
    tie-rod holes outside the cell outline and, optionally, a thermocouple
    groove from the cell centre to the top edge.

    Frame: the cell-side face is z = 0 (+Z into the plate, away from the
    cell); X along the cell length, Y up. ``cell_face`` (``PlaneFace``, -Z,
    its +Y down so the face-to-face mate keeps the plate upright)
    takes the cell; ``rod_<k>`` (``ScrewHole``) are on the outer face."""

    def __init__(
        self,
        width: float,
        height: float,
        thickness: float,
        rods: List[Tuple[float, float]],
        centre: Tuple[float, float],
        thermocouple: bool,
    ):
        W, H, t = width, height, thickness
        slab(self, W, H, 0.0, t, r=3.0, cy=H / 2.0)
        cylinders(self, rods, FIXTURE_HOLE / 2.0, -0.01, t + 0.01, cut=True)
        cx, cy = centre
        if thermocouple:
            gw, gd = TC_GROOVE
            box(self, (cx - gw / 2, cy, -0.01), (cx + gw / 2, H + 0.01, gd), cut=True)
            cylinders(self, [(cx, cy)], TC_POCKET / 2.0, -0.01, gd + 0.3, cut=True)
        self.paint(FIXTURE_ALU)
        a = self.add_anchor(
            make_anchor(
                "cell_face",
                (cx, cy, 0.0),
                z_axis=(0.0, 0.0, -1.0),
                x_axis=(1.0, 0.0, 0.0),
            )
        )
        self.add_interface(PlaneFace(name="cell_face"), a)
        for k, (x, y) in enumerate(rods, start=1):
            self.add_interface(
                ScrewHole(size=FIXTURE_ROD, depth=t),
                self.add_anchor(make_anchor(f"rod_{k}", (x, y, t))),
                group="rods",
            )
            self.add_interface(
                ScrewHole(size=FIXTURE_ROD, depth=t),
                self.add_anchor(make_anchor(f"rod_{k}_in", (x, y, 0.0), z_down=True)),
                group="rods_in",
            )


@assembly(
    category="Batteries",
    name="Cell test fixture",
    standard="Two-plate compression fixture for a prismatic / pouch cell",
    configurations={
        "260 x 100 x 60 cell": dict(),
        "Pouch 150 x 65 x 8.5": dict(length=150, height=65, thickness=8.5),
    },
)
class CellTestFixture(Assembly):
    """A cell between two pressure plates clamped by four M8 tie rods
    (DIN 912 bolt + DIN 934 nut), with a type K thermocouple groove in one
    plate running from the cell's centre to the plate's top edge.

    Plate edges are sharp (machined plate); the rods sit ``rod_margin``
    outside the cell outline so they never touch it.

    Example::

        from cadbuildr.electronics.enclosures import CellTestFixture

        CellTestFixture()

    Args:
        length: cell length (X).
        height: cell height (Z).
        thickness: cell thickness (Y, the clamped direction).
        plate: pressure plate thickness.
        margin: plate overhang past the cell on each side.
        rod_margin: rod axis distance outside the cell outline.
        thermocouple: cut the thermocouple groove.
    """

    def __init__(
        self,
        length: Num(min=20, max=400, step=1) = 260.0,
        height: Num(min=20, max=300, step=1) = 100.0,
        thickness: Num(min=2, max=120, step=0.5) = 60.0,
        plate: Num(min=5, max=30, step=1) = 12.0,
        margin: Num(min=10, max=40, step=1) = 20.0,
        rod_margin: Num(min=6, max=30, step=1) = 10.0,
        thermocouple: bool = True,
    ):
        super().__init__()
        self.name.value = "cell_test_fixture"
        L, H, T, t = float(length), float(height), float(thickness), float(plate)
        if float(rod_margin) + FIXTURE_HOLE / 2.0 + 3.0 > float(margin):
            raise EnclosureError(
                f"margin {margin} mm leaves no wall around the M8 rods at {rod_margin} mm"
            )
        W, PH = L + 2 * float(margin), H + float(margin)
        rx, ry_lo, ry_hi = L / 2 + float(rod_margin), H * 0.2, H + float(rod_margin)
        # plate frame: x along the cell, y up from the plate's lower edge
        rods = [(x, y) for x in (-rx, rx) for y in (ry_lo, ry_hi)]
        centre = (0.0, H / 2.0)
        cell = PrismaticCell(length=L, height=H, thickness=T)
        self.ground(cell)
        self.cell = cell
        self.plates = []
        for k, side in enumerate(("-y", "+y")):
            # the +y plate faces the other way: mirror X so rod_<k> lines up across the cell
            plate_rods = rods if side == "-y" else [(-x, y) for x, y in rods]
            pl = PressurePlate(
                W, PH, t, plate_rods, centre, thermocouple=thermocouple and k == 0
            )
            pl.name.value = f"plate_{side}"  # type: ignore[attr-defined]
            self.connect(
                pl.interface("cell_face"),
                cell.interface(f"face_{side}"),
                name=f"plate_{side}",
            )
            self.plates.append(pl)
        self.rods = []
        grip = 2 * t + T
        bolt_len = _stock_bolt_length(grip + FIXTURE_NUT_H + 2.0)
        from cadbuildr.stdlib.fasteners.nuts.hex_din934_part import HexNut

        a, b = self.plates
        for k in range(1, len(rods) + 1):
            bolt = din912(FIXTURE_ROD, bolt_len)
            self.connect(
                bolt.interface("head_seat"), a.interface(f"rod_{k}"), name=f"rod_{k}"
            )
            nut = HexNut(size=FIXTURE_ROD, with_thread=False)
            self.connect(
                nut.interface("bottom"), b.interface(f"rod_{k}"), name=f"nut_{k}"
            )
            self.rods.append((bolt, nut))
        self.bolt_length = bolt_len
        self.groove = TC_GROOVE if thermocouple else None


# DIN 912 / ISO 4762 preferred lengths above 30 mm (M8 goes to 200 mm).
LONG_BOLT_LENGTHS = (
    35,
    40,
    45,
    50,
    55,
    60,
    65,
    70,
    80,
    90,
    100,
    110,
    120,
    130,
    140,
    150,
    160,
    180,
    200,
)


def _stock_bolt_length(need: float) -> float:
    for n in LONG_BOLT_LENGTHS:
        if n >= need - 1e-6:
            return float(n)
    raise EnclosureError(
        f"no stock M8 DIN 912 bolt reaches {need:.0f} mm; use threaded rod"
    )


__all__ = [
    "BALANCE_HEADER",
    "CellPack",
    "CellTestFixture",
    "CellTray",
    "POUCH_CELLS",
    "PouchCell",
    "PrismaticCell",
    "PressurePlate",
]
