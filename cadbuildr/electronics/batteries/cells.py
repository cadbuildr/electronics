"""Cell catalogue: cylindrical Li-ion, prismatic LFP, pouch, coin, consumer
primary / NiMH and 12 V sealed lead-acid blocks, with the parts that model them.

Every number is a row of the published sources and carries its source
keys (``src``), resolved by :data:`cadbuildr.electronics.batteries.sources.SOURCES`.
A figure the map marks ``unknown`` is ``None`` here; a part that needs it
raises :class:`UnknownValueError` and names the input that takes your
datasheet value. Nothing is filled in by guess.

Size pockets from the **datasheet max envelope**, never from the trade name:
IEC 61960-3 numbers are maximum envelopes and trade codes are rounded
(a cell sold as 802540 measured 7.65 x 23 x 40.5, [S6]).

Sources (keys):
- S3  https://en.wikipedia.org/wiki/List_of_battery_sizes (nominal sizes)
- S8..S29 cylindrical datasheets, S30..S32 flat/button/protected tops
- S33..S40 prismatic LFP datasheets, S41..S45 pouch + swelling
- S46..S49 coin cells, S50..S56 primary sizes, S57..S62 SLA blocks
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, Dict, Optional, Tuple

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.holes import tap_drill_diameter
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import Num, OneOf
from cadbuildr.electronics._library import part  # ids electronics.batteries:<Class>

from ._geom import box, cylinders, datum
from .errors import UnknownCellError, UnknownValueError
from .sources import SOURCES

CELL_BLUE = "#2f6db5"
CELL_GREEN = "#2f8a5b"
POUCH_SILVER = "#c9ccd1"
COIN_STEEL = "#b8bcc2"
SLA_GREY = "#3b3f45"


def _need(value, what: str, how: str):
    """Return ``value`` or raise: the map marks this figure unknown."""
    if value is None:
        raise UnknownValueError(
            f"{what} is unknown in the published sources (no public "
            f"source); pass {how} from your cell's datasheet"
        )
    return value


# --------------------------------------------------------------------------- #
# Cylindrical Li-ion
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class CylSpec:
    """One cylindrical cell row of the catalogue.

    ``d_max`` / ``l_max`` are the datasheet max envelope (None = unknown);
    ``mass_g`` the datasheet (or quoted) mass; ``top`` the variant the
    envelope describes (``flat`` / ``button`` / ``protected``)."""

    size: str
    sku: str
    d_nom: float
    l_nom: float
    d_max: Optional[float]
    l_max: Optional[float]
    mass_g: Optional[float]
    src: Tuple[str, ...]
    chemistry: str = "Li-ion"
    top: str = "flat"
    note: str = ""


# Nominal D x L from the trade name (DDLL0: diameter mm, length mm, then 0
# for round) [S3]; envelope and mass from the cited datasheets.
CYLINDRICAL: Dict[str, CylSpec] = {
    s.sku: s
    for s in (
        CylSpec(
            "10440",
            "10440 (vendor)",
            10,
            44,
            10.1,
            44.2,
            23.0,
            ("S3", "S8"),
            note="10 +/-0.1 x 44 +/-0.2 vendor figure; mass single vendor, unverified; AAA size",
        ),
        CylSpec(
            "14500",
            "14500",
            14,
            50,
            None,
            None,
            21.0,
            ("S3", "S9", "S10"),
            note="envelope unknown; 19-21 g [S9], Nitecore NL1410 21 g [S10]; protected cells are longer",
        ),
        CylSpec(
            "16340",
            "16340 / RCR123A protected",
            16,
            34,
            17.0,
            35.0,
            20.0,
            ("S3", "S11", "S12"),
            top="protected",
            note="protected ~17 x 35 [S11]; 15-20 g [S12]; no maker datasheet",
        ),
        CylSpec(
            "18350",
            "18350 protected",
            18,
            35,
            None,
            38.5,
            23.5,
            ("S3", "S13"),
            top="protected",
            note="protected 38.5 long, 23.5 g; diameter unknown",
        ),
        CylSpec("18500", "Keeppower E260", 18, 50, 18.3, 48.7, 35.0, ("S3", "S14")),
        CylSpec(
            "18500",
            "Keeppower E260 protected",
            18,
            50,
            18.7,
            54.5,
            37.0,
            ("S3", "S14"),
            top="protected",
        ),
        CylSpec(
            "18650",
            "Samsung INR18650-35E",
            18,
            65,
            18.55,
            65.25,
            50.0,
            ("S3", "S15", "S16", "S17"),
            note="50.0 g max [S16], ~48 g measured [S17]; ~68 mm long with protection [S3]",
        ),
        CylSpec(
            "18650",
            "Molicel INR18650-P30B",
            18,
            65,
            18.6,
            65.2,
            47.0,
            ("S3", "S150"),
            note="3000 mAh, 36 A continuous; Open Duck Mini v2 pack cell",
        ),
        CylSpec("20700", "Sanyo NCR20700B", 20, 70, 20.35, 70.3, 63.0, ("S3", "S18")),
        CylSpec(
            "21700",
            "Molicel P45B",
            21,
            70,
            21.55,
            70.15,
            70.0,
            ("S3", "S19", "S20"),
            note="21.40 +/-0.15 x 70.00 +/-0.15",
        ),
        CylSpec(
            "21700",
            "LG INR21700-M50LT",
            21,
            70,
            None,
            70.60,
            68.2,
            ("S3", "S21", "S22"),
            note="height <= 70.60 [S21]; 68.2 +/-1.0 g from a draft sheet [S22]; diameter unknown",
        ),
        CylSpec(
            "26650",
            "A123 ANR26650M1B",
            26,
            65,
            25.96,
            65.15,
            76.0,
            ("S3", "S23"),
            chemistry="LFP",
            note="diameter is over the sleeve; usually LFP",
        ),
        CylSpec(
            "32650",
            "32650 LFP 5 Ah",
            32,
            65,
            None,
            None,
            137.0,
            ("S3", "S24"),
            chemistry="LFP",
            note="envelope unknown",
        ),
        CylSpec(
            "32700",
            "32700 LFP 6 Ah",
            32,
            70,
            32.2,
            70.5,
            141.0,
            ("S3", "S25", "S26"),
            chemistry="LFP",
            note="~32.2 x 70.5 'depending on manufacturer' [S25]",
        ),
        CylSpec(
            "4680",
            "Tesla 4680 (Model Y)",
            46,
            80,
            None,
            80.0,
            355.0,
            ("S3", "S27", "S28"),
            note="80 mm long from a teardown; no official Tesla spec; diameter unknown",
        ),
        CylSpec(
            "4695",
            "EVE INR46950",
            46,
            95,
            None,
            96.5,
            420.0,
            ("S3", "S29"),
            note="96.5 tall; mass is the BMW Gen6 ~0.42 kg estimate",
        ),
    )
}

# Reference SKU per size: the row a bare size name resolves to.
SIZE_REFERENCE: Dict[str, str] = {
    "10440": "10440 (vendor)",
    "14500": "14500",
    "16340": "16340 / RCR123A protected",
    "18350": "18350 protected",
    "18500": "Keeppower E260",
    "18650": "Samsung INR18650-35E",
    "20700": "Sanyo NCR20700B",
    "21700": "Molicel P45B",
    "26650": "A123 ANR26650M1B",
    "32650": "32650 LFP 5 Ah",
    "32700": "32700 LFP 6 Ah",
    "4680": "Tesla 4680 (Model Y)",
    "4695": "EVE INR46950",
}

# 18650 top styles [S30][S31][S32]: flat ~65, unprotected button ~67,
# protected button ~69-70 (NCR18650GA protected ~69.5). Modelled as a length
# delta on a flat-top envelope (derived from those sources). Only sourced
# for 18650: other sizes raise UnknownValueError for a non-flat top.
TOP_LENGTH_DELTA: Dict[str, float] = {"flat": 0.0, "button": 2.0, "protected": 4.5}
TOP_SRC = ("S30", "S31", "S32")


# Where to buy a catalogued SKU (ids are keys of CYLINDRICAL).
def _cell_purchase():
    from ..purchase import Purchase

    return {
        "Molicel INR18650-P30B": Purchase(
            part_number="INR-18650-P30B",
            designation="Molicel INR18650-P30B Li-ion cell, 3000 mAh, 36 A",
            manufacturer="Molicel",
            vendor="18650BatteryStore",
            url="https://www.18650batterystore.com/products/molicel-p30b-18650-3000mah-36a-battery",
            unit_cost=6.99,
            mass_g=47.0,
            sources=("https://fsaeonline.com/content/INR-18650-P30B-80111.pdf",),
            category="Batteries/Cells",
            extra={
                "upstream": "https://www.nkon.nl/molicel-inr18650-p30b-3000mah-30a.html"
            },
        ),
    }


CELL_PURCHASE: Dict = _cell_purchase()


def cylindrical(cell: str) -> CylSpec:
    """The catalogue row for a size (``"18650"``) or SKU (``"Molicel P45B"``)."""
    if cell in CYLINDRICAL:
        return CYLINDRICAL[cell]
    if cell in SIZE_REFERENCE:
        return CYLINDRICAL[SIZE_REFERENCE[cell]]
    raise UnknownCellError(
        f"Unknown cylindrical cell {cell!r}; pick a size {list(SIZE_REFERENCE)} "
        f"or a SKU {list(CYLINDRICAL)}"
    )


def cylindrical_envelope(
    cell: str,
    top: str = "flat",
    diameter: Optional[float] = None,
    length: Optional[float] = None,
) -> Tuple[float, float]:
    """``(d_max, l_max)`` of ``cell`` with a ``top`` style; ``diameter`` /
    ``length`` override a figure the map marks unknown (your datasheet)."""
    s = cylindrical(cell)
    d = diameter if diameter is not None else s.d_max
    ln = length if length is not None else s.l_max
    d = _need(d, f"max diameter of {s.sku}", "diameter=")
    ln = _need(ln, f"max length of {s.sku}", "length=")
    if top not in TOP_LENGTH_DELTA:
        raise UnknownCellError(f"Unknown top {top!r}; pick {list(TOP_LENGTH_DELTA)}")
    if top != s.top:
        if s.top != "flat" or s.size != "18650":
            raise UnknownValueError(
                f"the {top} length of {s.sku} is unknown (the flat/button/protected "
                f"deltas are only sourced for 18650 [S30]); pass length="
            )
        if length is None:
            ln = ln + TOP_LENGTH_DELTA[top]
    return float(d), float(ln)


def pocket_envelope(size: str) -> Tuple[float, float]:
    """The largest sourced ``(d_max, l_max)`` over every catalogued SKU of
    ``size`` (flat top): a pocket this big takes any of them."""
    rows = [s for s in CYLINDRICAL.values() if s.size == size and s.top == "flat"]
    rows += [p for p in PRIMARY.values() if p.name == size and p.shape == "round"]
    ds = [r.d_max for r in rows if r.d_max is not None]
    ls = [r.l_max for r in rows if r.l_max is not None]
    if not ds or not ls:
        raise UnknownValueError(
            f"no sourced max envelope for {size!r}; pass diameter= and length="
        )
    return max(ds), max(ls)


@part(
    category="Batteries",
    name="Cylindrical cell",
    standard="IEC 61960-3 cylindrical (datasheet max envelope)",
    configurations={
        "18650 Samsung 35E": dict(cell="18650"),
        "21700 Molicel P45B": dict(cell="21700"),
        "26650 A123": dict(cell="26650"),
        "18650 protected button top": dict(cell="18650", top="protected"),
    },
)
class CylindricalCell(Part):
    """A cylindrical cell standing upright at its datasheet max envelope:
    negative can at z = 0, positive cap on top.

    Interfaces: ``negative`` (``PlaneFace``, -Z, the can bottom) and
    ``positive`` (``PlaneFace``, +Z, the cap). ``self.spec`` is the catalogue
    row (sources in ``spec.src``), ``self.d`` / ``self.l`` the envelope.

    Example::

        from cadbuildr.electronics.batteries import CylindricalCell

        CylindricalCell(cell="18650")

    Args:
        cell: a size (resolves to the reference SKU) or a SKU.
        top: ``flat`` / ``button`` / ``protected`` (+0 / +2 / +4.5 mm, 18650 only).
        diameter: max diameter from your datasheet (required when unknown) (mm).
        length: max length from your datasheet (required when unknown) (mm).
    """

    SIZES: ClassVar[list] = list(SIZE_REFERENCE) + list(CYLINDRICAL)

    def __init__(
        self,
        cell: OneOf[list(SIZE_REFERENCE) + list(CYLINDRICAL)] = "18650",
        top: OneOf[["flat", "button", "protected"]] = "flat",
        diameter: Optional[float] = None,
        length: Optional[float] = None,
    ):
        self.spec = cylindrical(cell)
        self.d, self.l = cylindrical_envelope(cell, top, diameter, length)
        self.top, self.mass_g, self.chemistry = (
            top,
            self.spec.mass_g,
            self.spec.chemistry,
        )
        cylinders(self, [(0.0, 0.0)], self.d / 2.0, 0.0, self.l)
        self.paint(CELL_GREEN if self.spec.chemistry == "LFP" else CELL_BLUE)
        datum(self, "negative", 0.0, True)
        datum(self, "positive", self.l, False)
        self.size = (self.d, self.d, self.l)

    def __bom__(self):
        """Part number = the cell SKU, catalogue mass; vendor and price
        when :data:`CELL_PURCHASE` lists the SKU."""
        out = {
            "part_number": self.spec.sku,
            "designation": f"{self.spec.size} {self.spec.chemistry} cell {self.spec.sku}",
            "procurement": "buy",
            "category": "Batteries/Cells",
        }
        if self.spec.mass_g is not None:
            out["mass_kg"] = self.spec.mass_g / 1000.0
            out["mass_source"] = "catalog"
        buy = CELL_PURCHASE.get(self.spec.sku)
        if buy is not None:
            from ..purchase import bom_of

            return bom_of(buy)
        return out


# --------------------------------------------------------------------------- #
# Prismatic LFP
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PrismaticSpec:
    """One prismatic LFP row (values at 300 +/- 20 kgf test
    preload). ``h`` includes the terminals, ``h_body`` is the can.

    Compression (N): ``preload`` = recommended module preload range,
    ``preload_max``, ``swell_bol`` / ``swell_eol`` swelling force
    (``swell_soh`` = the state of health the EOL figure is given at)."""

    model: str
    l: float
    t: float
    h: float
    h_body: Optional[float]
    mass_g: float
    terminal: Optional[str]
    pole_cc: Optional[float]
    src: Tuple[str, ...]
    thread: Optional[str] = None
    thread_depth: Optional[float] = None
    torque_max: Optional[float] = None
    press_max: Optional[float] = None
    preload: Optional[Tuple[float, float]] = None
    preload_max: Optional[float] = None
    swell_bol: Optional[float] = None
    swell_eol: Optional[float] = None
    swell_soh: Optional[float] = None


PRISMATIC: Dict[str, PrismaticSpec] = {
    s.model: s
    for s in (
        PrismaticSpec(
            "EVE LF280K",
            173.6,
            72.0,
            207.5,
            204.6,
            5220.0,
            "aluminium poles, M6 female thread",
            123.0,
            ("S33",),
            thread="M6",
            thread_depth=6.0,
            torque_max=8.0,
        ),
        PrismaticSpec(
            "EVE LF304",
            173.70,
            71.70,
            207.20,
            204.40,
            5450.0,
            "aluminium poles for laser-welded busbar (retail: M6 studs [S36])",
            123.00,
            ("S35", "S36"),
            torque_max=6.0,
            press_max=700.0,
            preload=(3000.0, 7000.0),
            preload_max=10000.0,
            swell_bol=3000.0,
            swell_eol=30000.0,
        ),
        PrismaticSpec(
            "EVE MB31",
            173.7,
            71.7,
            207.2,
            204.6,
            5600.0,
            "aluminium poles (single-stud retail variant [S38])",
            123.0,
            ("S37", "S38"),
            torque_max=6.0,
            press_max=700.0,
            preload=(3000.0, 7000.0),
            preload_max=10000.0,
            swell_eol=50000.0,
            swell_soh=0.70,
        ),
        PrismaticSpec(
            "EVE LF105", 130.3, 36.7, 200.5, 195.5, 1980.0, None, 67.0, ("S39",)
        ),
        PrismaticSpec(
            "CATL CB310",
            173.9,
            71.7,
            207.2,
            None,
            5340.0,
            None,
            None,
            ("S40",),
            preload=(500.0, 5000.0),
            swell_eol=40000.0,
            swell_soh=0.60,
        ),
    )
}


def prismatic(model: str) -> PrismaticSpec:
    if model not in PRISMATIC:
        raise UnknownCellError(
            f"Unknown prismatic cell {model!r}; pick {list(PRISMATIC)}"
        )
    return PRISMATIC[model]


@part(
    category="Batteries",
    name="Prismatic LFP cell",
    standard="Prismatic LFP cell (datasheet envelope, poles at c-c)",
    configurations={
        "EVE LF280K": dict(model="EVE LF280K"),
        "EVE LF304": dict(model="EVE LF304"),
        "EVE LF105": dict(model="EVE LF105"),
    },
)
class PrismaticCell(Part):
    """A prismatic LFP cell standing on its base: ``l`` along X, ``t``
    along Y, ``h_body`` along Z, poles on top at ``pole_cc`` centre to centre.

    The pole outline is not in the sources, so the poles are not drawn: the
    top face carries ``terminal_neg`` / ``terminal_pos`` interfaces at the
    pole centres and, for a threaded pole (LF280K: M6 female, 6 mm
    effective depth [S33]), the tapped hole. ``self.size`` is the full
    envelope including terminals (``h``). Large faces: ``face_-y`` /
    ``face_+y`` (``PlaneFace``) take compression plates.

    Example::

        from cadbuildr.electronics.batteries import PrismaticCell

        PrismaticCell(model="EVE LF280K")

    Other interfaces (default inputs, mm): ``bottom`` PlaneFace at (0, 0, 0),
    facing -Z.

    Args:
        model: catalogue model (``PRISMATIC``).
        body_height: can height without terminals (mm); default: the cell table.
    """

    MODELS: ClassVar[dict] = PRISMATIC

    def __init__(
        self,
        model: OneOf[list(PRISMATIC)] = "EVE LF280K",
        body_height: Optional[float] = None,
    ):
        s = self.spec = prismatic(model)
        hb = body_height if body_height is not None else s.h_body
        hb = _need(hb, f"body height of {model}", "body_height=")
        L, T = s.l, s.t
        box(self, (-L / 2, -T / 2, 0.0), (L / 2, T / 2, hb))
        self.mass_g = s.mass_g
        self.size = (L, T, s.h)
        self.paint(CELL_BLUE)
        datum(self, "bottom", 0.0, True)
        if s.pole_cc is not None:
            for name, x in (
                ("terminal_neg", -s.pole_cc / 2),
                ("terminal_pos", s.pole_cc / 2),
            ):
                datum(self, name, hb, False, xy=(x, 0.0))
                if s.thread:
                    cylinders(
                        self,
                        [(x, 0.0)],
                        tap_drill_diameter(float(s.thread[1:])) / 2.0,
                        hb - s.thread_depth,
                        hb + 0.01,
                        cut=True,
                    )
        for sy in (-1.0, 1.0):
            name = f"face_{'+' if sy > 0 else '-'}y"
            a = self.add_anchor(
                make_anchor(
                    name,
                    (0.0, sy * T / 2, hb / 2),
                    z_axis=(0.0, sy, 0.0),
                    x_axis=(-sy, 0.0, 0.0),
                )
            )
            self.add_interface(PlaneFace(name=name), a)


# --------------------------------------------------------------------------- #
# Pouch
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PouchSpec:
    model: str
    t: float
    w: float
    l: float
    mass_g: Optional[float]
    src: Tuple[str, ...]
    note: str = ""


POUCH: Dict[str, PouchSpec] = {
    s.model: s
    for s in (
        PouchSpec(
            "503450", 5.0, 34.0, 50.0, None, ("S4",), "dimensions per the TTWWLL naming"
        ),
        PouchSpec(
            "603450", 6.0, 34.0, 50.0, None, ("S4",), "dimensions per the TTWWLL naming"
        ),
        PouchSpec(
            "103450",
            10.0,
            34.0,
            50.0,
            None,
            ("S4",),
            "dimensions per the TTWWLL naming",
        ),
        PouchSpec("A123 AMP20M1HD-A", 7.25, 160.0, 227.0, 496.0, ("S41",), "20 Ah LFP"),
        PouchSpec(
            "Kokam SLPB60216216",
            6.5,
            215.0,
            220.0,
            620.0,
            ("S42",),
            "25 Ah; 6.5 +/-0.3 x 215 +/-2 x 220 +/-2",
        ),
        PouchSpec(
            "Kokam SLPB11543140H5",
            11.5,
            42.5,
            142.0,
            128.0,
            ("S43",),
            "5 Ah; 11.5 +/-0.2 x 42.5 +/-0.5 x 142.0 +/-0.5",
        ),
    )
}

# Allow ~10 % cell thickness growth over life (10-20 % at stack level) [S44].
POUCH_SWELL = 0.10
POUCH_SWELL_SRC = ("S44",)
# Beginning-of-life stack pressure 20-40 kPa for NMC/graphite [S44]; can
# rise to 300-500 kPa after expansion, so use compliant foam [S45].
POUCH_PRESSURE_BOL_KPA = (20.0, 40.0)
POUCH_PRESSURE_EOL_KPA = (300.0, 500.0)

# Back-compat table of cadbuildr.electronics.enclosures (moved here). The t/w/l of the
# three small cells follow the TTWWLL naming [S4]; ``tab``, ``v`` and the
# 8565150 row predate the published sources (legacy CADbuildr values, not
# sourced there). New code should use ``POUCH`` + :class:`PouchCell`.
POUCH_CELLS: dict = {
    "503450": dict(t=5.0, w=34.0, l=50.0, tab=10.0, v=3.7),
    "603450": dict(t=6.0, w=34.0, l=50.0, tab=10.0, v=3.7),
    "103450": dict(t=10.0, w=34.0, l=50.0, tab=10.0, v=3.7),
    "8565150": dict(t=8.5, w=65.0, l=150.0, tab=12.0, v=3.7),
}


@part(
    category="Batteries",
    name="Pouch cell",
    standard="Pouch cell, TTWWLL or datasheet envelope, with swelling allowance",
    configurations={
        "503450": dict(model="503450"),
        "Kokam 25 Ah": dict(model="Kokam SLPB60216216"),
        "503450 at end of life": dict(model="503450", end_of_life=True),
    },
)
class PouchCell(Part):
    """A pouch cell lying flat: length along X, width along Y, thickness
    along Z (z = 0 the underside, ``bottom`` ``PlaneFace``; ``top`` on the
    upper face).

    Tab width and thickness are not in the datasheets (unknown), so tabs are
    drawn only when you pass ``tab_length`` / ``tab_width`` /
    ``tab_thickness`` from your own cell; otherwise the body is the part.
    ``end_of_life`` adds the 10 % thickness growth [S44]
    (``self.swell`` = the allowance in mm).

    Example::

        from cadbuildr.electronics.batteries import PouchCell

        PouchCell(model="503450")

    Args:
        model: catalogue model (``POUCH``).
        end_of_life: draw the swollen thickness.
        tab_length: tab protrusion past the length (your datasheet).
        tab_width: tab width (your datasheet).
        tab_thickness: tab thickness (your datasheet).
    """

    MODELS: ClassVar[dict] = POUCH

    def __init__(
        self,
        model: OneOf[list(POUCH)] = "503450",
        end_of_life: bool = False,
        tab_length: Optional[float] = None,
        tab_width: Optional[float] = None,
        tab_thickness: Optional[float] = None,
    ):
        if model not in POUCH:
            raise UnknownCellError(f"Unknown pouch cell {model!r}; pick {list(POUCH)}")
        s = self.spec = POUCH[model]
        self.swell = POUCH_SWELL * s.t
        t = s.t + (self.swell if end_of_life else 0.0)
        box(self, (-s.l / 2, -s.w / 2, 0.0), (s.l / 2, s.w / 2, t))
        tabs = (tab_length, tab_width, tab_thickness)
        if any(v is not None for v in tabs):
            tl = _need(tab_length, "tab length", "tab_length=")
            tw = _need(tab_width, "tab width", "tab_width=")
            tt = _need(tab_thickness, "tab thickness", "tab_thickness=")
            for y in (-s.w / 4, s.w / 4):
                box(
                    self,
                    (s.l / 2 - 0.01, y - tw / 2, t / 2 - tt / 2),
                    (s.l / 2 + tl, y + tw / 2, t / 2 + tt / 2),
                )
        self.paint(POUCH_SILVER)
        self.mass_g, self.size = s.mass_g, (s.l, s.w, t)
        datum(self, "bottom", 0.0, True)
        datum(self, "top", t, False)


# --------------------------------------------------------------------------- #
# Coin cells
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class CoinSpec:
    name: str
    d: float
    h: float
    mass_g: float
    src: Tuple[str, ...]
    note: str = ""


COIN: Dict[str, CoinSpec] = {
    s.name: s
    for s in (
        CoinSpec(
            "CR2032",
            20.0,
            3.2,
            3.0,
            ("S46", "S47"),
            "3.0 g Energizer; ~2.8 g Panasonic",
        ),
        CoinSpec("CR2025", 20.0, 2.5, 2.3, ("S3", "S48")),
        CoinSpec("CR2016", 20.0, 1.6, 1.6, ("S3", "S48")),
        CoinSpec(
            "LR44",
            11.60,
            5.40,
            1.85,
            ("S49",),
            "max 11.60 x 5.40, min 11.25 x 4.90; AG13 / A76 / SR44 same size",
        ),
    )
}


@part(
    category="Batteries",
    name="Coin cell",
    standard="Coin / button cell (CR20xx, LR44)",
    configurations={"CR2032": dict(name="CR2032"), "LR44": dict(name="LR44")},
)
class CoinCell(Part):
    """A coin cell lying flat, negative face down (``negative`` at z = 0,
    ``positive`` on top). Args: name: ``COIN`` key.

    Example::

        from cadbuildr.electronics.batteries import CoinCell

        CoinCell(name="CR2032")

    Args:
        name: IEC cell name.
    """

    def __init__(self, name: OneOf[list(COIN)] = "CR2032"):
        if name not in COIN:
            raise UnknownCellError(f"Unknown coin cell {name!r}; pick {list(COIN)}")
        s = self.spec = COIN[name]
        cylinders(self, [(0.0, 0.0)], s.d / 2.0, 0.0, s.h)
        self.paint(COIN_STEEL)
        self.mass_g, self.size = s.mass_g, (s.d, s.d, s.h)
        datum(self, "negative", 0.0, True)
        datum(self, "positive", s.h, False)


# --------------------------------------------------------------------------- #
# Consumer primary / NiMH, IEC 60086 names
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PrimarySpec:
    """``shape`` round: ``d_max`` x ``l_max``; ``box`` (9 V): ``w`` x ``depth`` x ``l_max``."""

    name: str
    iec: Tuple[str, ...]
    shape: str
    d_max: Optional[float]
    l_max: float
    mass_g: float
    src: Tuple[str, ...]
    d_min: Optional[float] = None
    l_min: Optional[float] = None
    w: Optional[float] = None
    depth: Optional[float] = None
    note: str = ""


PRIMARY: Dict[str, PrimarySpec] = {
    s.name: s
    for s in (
        PrimarySpec(
            "AA",
            ("LR6", "HR6", "FR6"),
            "round",
            14.5,
            50.5,
            23.0,
            ("S50", "S51"),
            d_min=13.7,
            l_min=49.5,
            note="R6 size; 23.0 g is the Energizer E91",
        ),
        PrimarySpec(
            "AAA", ("LR03",), "round", 10.5, 44.5, 11.5, ("S3", "S52"), note="E92"
        ),
        PrimarySpec("C", ("LR14",), "round", 26.2, 50.0, 66.2, ("S53",), note="E93"),
        PrimarySpec(
            "D",
            ("LR20",),
            "round",
            34.2,
            61.5,
            139.0,
            ("S3", "S54"),
            note="139 g EN95; older sheets 148 g",
        ),
        PrimarySpec(
            "9V",
            ("6LR61", "6LP3146", "6F22"),
            "box",
            None,
            48.5,
            45.0,
            ("S55", "S56"),
            w=26.5,
            depth=17.5,
            note="PP3; 45 g Energizer 522; snap geometry unknown",
        ),
    )
}


@part(
    category="Batteries",
    name="Primary cell",
    standard="IEC 60086 consumer sizes (AA, AAA, C, D, 9 V)",
    configurations={"AA": dict(name="AA"), "D": dict(name="D"), "9 V": dict(name="9V")},
)
class PrimaryCell(Part):
    """A consumer cell standing upright at its max envelope (``negative``
    at z = 0, ``positive`` on top). The 9 V block is its 26.5 x 17.5 x 48.5
    body; the snap terminals are not in the sources and not drawn.

    Example::

        from cadbuildr.electronics.batteries import PrimaryCell

        PrimaryCell(name="AA")

    Args:
        name: ``PRIMARY`` key (IEC names in ``spec.iec``).
    """

    def __init__(self, name: OneOf[list(PRIMARY)] = "AA"):
        if name not in PRIMARY:
            raise UnknownCellError(
                f"Unknown primary cell {name!r}; pick {list(PRIMARY)}"
            )
        s = self.spec = PRIMARY[name]
        if s.shape == "round":
            cylinders(self, [(0.0, 0.0)], s.d_max / 2.0, 0.0, s.l_max)
            self.size = (s.d_max, s.d_max, s.l_max)
        else:
            box(self, (-s.w / 2, -s.depth / 2, 0.0), (s.w / 2, s.depth / 2, s.l_max))
            self.size = (s.w, s.depth, s.l_max)
        self.paint(CELL_BLUE)
        self.mass_g = s.mass_g
        datum(self, "negative", 0.0, True)
        datum(self, "positive", s.l_max, False)


# --------------------------------------------------------------------------- #
# Sealed lead-acid 12 V
# --------------------------------------------------------------------------- #

# Faston tab widths: F1 = 0.187 in (~4.75 mm), F2 = 0.250 in (6.35 mm) [S62].
FASTON = {"F1": 4.75, "F2": 6.35}


@dataclass(frozen=True)
class SLASpec:
    model: str
    l: float
    w: float
    h: float
    terminal: str
    mass_kg: Tuple[float, float]
    src: Tuple[str, ...]
    h_case: Optional[float] = None


SLA: Dict[str, SLASpec] = {
    s.model: s
    for s in (
        SLASpec("Yuasa NP7-12", 151.0, 65.0, 97.5, "F1", (2.2, 2.65), ("S57", "S58")),
        SLASpec(
            "CSB GP1272 F2", 150.9, 64.8, 98.6, "F2", (2.1, 2.4), ("S59",), h_case=94.3
        ),
        SLASpec("Yuasa NP12-12", 151.0, 98.0, 97.5, "F2", (4.05, 4.05), ("S60", "S61")),
    )
}


@part(
    category="Batteries",
    name="SLA block",
    standard="12 V sealed lead-acid block (envelope incl. terminals)",
    configurations={
        "Yuasa NP7-12": dict(model="Yuasa NP7-12"),
        "Yuasa NP12-12": dict(model="Yuasa NP12-12"),
    },
)
class SLABlock(Part):
    """A 12 V SLA block as its envelope including terminals (L along X, W
    along Y, H along Z). Faston tab positions are not in the sources, so the
    terminals are not drawn; ``self.tab_width`` is the F1/F2 width [S62].

    Example::

        from cadbuildr.electronics.batteries import SLABlock

        SLABlock(model="Yuasa NP7-12")

    Interfaces (default inputs, mm): ``bottom`` PlaneFace at (0, 0, 0), facing
    -Z.

    Args:
        model: ``SLA`` key.
    """

    def __init__(self, model: OneOf[list(SLA)] = "Yuasa NP7-12"):
        if model not in SLA:
            raise UnknownCellError(f"Unknown SLA block {model!r}; pick {list(SLA)}")
        s = self.spec = SLA[model]
        box(self, (-s.l / 2, -s.w / 2, 0.0), (s.l / 2, s.w / 2, s.h))
        self.paint(SLA_GREY)
        self.tab_width = FASTON[s.terminal]
        self.size, self.mass_kg = (s.l, s.w, s.h), s.mass_kg
        datum(self, "bottom", 0.0, True)


# --------------------------------------------------------------------------- #
# Back-compat: the cylindrical table cadbuildr.electronics.enclosures reads
# --------------------------------------------------------------------------- #

# Pre-map CADbuildr values (enclosures ``hardware.CELLS``). ``v`` is a legacy
# nominal voltage: the published sources give no voltages, so batteries parts do
# not carry one.
_LEGACY_CELLS = {
    "AAA": dict(d=10.5, l=44.5, v=1.5),
    "AA": dict(d=14.5, l=50.5, v=1.5),
    "C": dict(d=26.2, l=50.0, v=1.5),
    "18650": dict(d=18.6, l=65.2, v=3.7),
    "21700": dict(d=21.4, l=70.4, v=3.7),
    "26650": dict(d=26.4, l=65.6, v=3.2),
}


def _compat(name: str, legacy: dict) -> dict:
    """Pocket envelope that is never smaller than any sourced max of the
    size, e.g. 21700 d 21.4 < Molicel 21.55 [S20] and
    18650 l 65.2 < Samsung 35E 65.25 [S15]; a legacy figure already larger
    than every sourced max (26650: 26.4 x 65.6 vs A123 25.96 x 65.15) stays."""
    d, ln = pocket_envelope(name)
    return dict(legacy, d=max(legacy["d"], d), l=max(legacy["l"], ln))


CELLS: dict = {k: _compat(k, v) for k, v in _LEGACY_CELLS.items()}


def all_sources_known() -> bool:
    """Every ``src`` key of every table resolves in ``SOURCES``."""
    tables = (CYLINDRICAL, PRISMATIC, POUCH, COIN, PRIMARY, SLA)
    return all(k in SOURCES for t in tables for r in t.values() for k in r.src)


__all__ = [
    "CELLS",
    "COIN",
    "CYLINDRICAL",
    "CoinCell",
    "CylSpec",
    "CylindricalCell",
    "FASTON",
    "POUCH",
    "POUCH_CELLS",
    "POUCH_SWELL",
    "PRIMARY",
    "PRISMATIC",
    "PouchCell",
    "PrimaryCell",
    "PrismaticCell",
    "SIZE_REFERENCE",
    "SLA",
    "SLABlock",
    "TOP_LENGTH_DELTA",
    "cylindrical",
    "cylindrical_envelope",
    "pocket_envelope",
    "prismatic",
]
