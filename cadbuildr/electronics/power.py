"""Battery-pack power hardware: high-current connectors (XT30/60/90,
Anderson PP/SB), ring terminals, fuses, BMS board outlines and the balance
header (JST XH, S + 1 pins).

Every figure is a row of the published sources with its source key. Retail
connector bodies conflict and the Anderson drawings are unlabelled, so
outlines the map marks ``unknown`` raise :class:`UnknownDimension` instead of
being drawn from a guess. The map's own action item: pull the Amass and
Anderson drawings before modelling more.

Sources:
- S80 https://www.jst-mfg.com/product/detail_e.php?series=277 (XH 2.5 mm, 3 A, 250 V)
- S82 https://manuals.plus/asin/B0872W8K2D (Daly 3-16S common port)
- S83 https://forum.esk8.news/t/daly-bms-thread/48326 (Daly 15/16S Li-ion)
- S84 https://www.tme.eu/en/katalog/p,daly_1435/ (Daly 4S LFP 60 A)
- S85 https://manuals.plus/asin/B0D5M3RCK6 (JK B2A24S20P)
- S86 https://forum.digikey.com/t/xt30-xt60-xt90-deans-connector-comparison/34551
- S87 https://eu.robotshop.com/products/fingertech-xt30u-battery-connector-female
- S88 https://components101.com/connectors/xt60-connector
- S89 https://cmbatteries.com/xt90-vs-xt60/
- S90..S93 Anderson PP / SB50 / SB120 / SB175 datasheets
- S94 https://waytekwire.com/userfiles/content%20page%20images/tools%20and%20resources/wire%20and%20cable/terminals/terminals%20guides.pdf
- S99..S109 Littelfuse / Eaton fuse datasheets
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import OneOf, part

from ._solids import add_box
from .components.jst import JSTConnector
from .errors import ElectronicsError

HOUSING_YELLOW = "#e1b12c"
HOUSING_RED = "#c0392b"
FUSE_GREY = "#8d939b"
PCB_GREEN = "#1f6f43"


class UnknownDimension(ElectronicsError):
    """The published sources mark this figure unknown; pass it from the part's
    datasheet or pick another part."""


def _face(p: Part, name: str, z: float, down: bool) -> None:
    p.add_interface(
        PlaneFace(name=name),
        p.add_anchor(make_anchor(name, (0.0, 0.0, z), z_down=down)),
    )


# --------------------------------------------------------------------------- #
# Power connectors
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PowerConnectorSpec:
    """``amps`` continuous, ``peak`` A; ``awg`` wire (str for ranges);
    ``body`` = (length, width, height) mm of the named half or None."""

    name: str
    amps: float
    peak: Optional[float]
    awg: str
    body: Optional[Tuple[float, float, float]]
    src: Tuple[str, ...]
    note: str = ""


POWER_CONNECTORS: Dict[str, PowerConnectorSpec] = {
    s.name: s
    for s in (
        PowerConnectorSpec(
            "XT30",
            15.0,
            30.0,
            "18",
            (9.4, 10.2, 5.2),
            ("S86", "S87"),
            "body is the XT30U female",
        ),
        PowerConnectorSpec(
            "XT60",
            30.0,
            60.0,
            "12",
            (21.6, 15.7, 8.4),
            ("S88", "S89"),
            "male, retailer figure; another lists 24 x 15 x 8; 500 V, 0.55 mOhm",
        ),
        PowerConnectorSpec(
            "XT90",
            40.0,
            90.0,
            "10",
            (30.0, 21.0, 10.0),
            ("S86", "S89"),
            "male; sources disagree on the rating",
        ),
        PowerConnectorSpec(
            "Anderson PP15",
            15.0,
            None,
            "16-20",
            None,
            ("S90",),
            "insulation <= 4.45 mm; outline unknown",
        ),
        PowerConnectorSpec(
            "Anderson PP30",
            30.0,
            None,
            "12-16",
            None,
            ("S90",),
            "insulation <= 4.45 mm; outline unknown",
        ),
        PowerConnectorSpec(
            "Anderson PP45",
            45.0,
            None,
            "10-14",
            None,
            ("S90",),
            "insulation <= 4.45 mm; outline unknown",
        ),
        PowerConnectorSpec(
            "Anderson SB50",
            50.0,
            None,
            "16-6",
            None,
            ("S91",),
            "insulation <= 11.2 mm; outline unknown",
        ),
        PowerConnectorSpec(
            "Anderson SB120",
            130.0,
            None,
            "10-1",
            None,
            ("S92",),
            "240 A UL / 130 A CSA (CSA used); insulation <= 15.24",
        ),
        PowerConnectorSpec(
            "Anderson SB175",
            175.0,
            None,
            "up to 1/0",
            None,
            ("S93",),
            "280 A UL / 175 A CSA (CSA used)",
        ),
    )
}


def connector_for(current: float) -> str:
    """Lowest-rated connector whose continuous rating covers ``current`` A."""
    for s in sorted(POWER_CONNECTORS.values(), key=lambda s: s.amps):
        if s.amps >= current:
            return s.name
    raise ElectronicsError(
        f"{current} A is above every listed connector (max 175 A CSA)"
    )


@part(
    category="Connectors/Power",
    name="Battery power connector",
    standard="XT30 / XT60 / XT90 body envelope (Anderson: rating only)",
    configurations={
        "XT60": dict(name="XT60"),
        "XT90": dict(name="XT90"),
        "XT30": dict(name="XT30"),
    },
)
class PowerConnector(Part):
    """A battery power connector half as its body envelope: length along Y
    (the mating axis, mouth at +Y, ``mate`` interface), width along X,
    height along Z (``bottom`` at z = 0). Anderson outlines are unknown
    (unlabelled drawings) and raise :class:`UnknownDimension`.

    Args:
        name: ``POWER_CONNECTORS`` key.
    """

    def __init__(self, name: OneOf[list(POWER_CONNECTORS)] = "XT60"):
        if name not in POWER_CONNECTORS:
            raise ElectronicsError(
                f"Unknown connector {name!r}; pick {list(POWER_CONNECTORS)}"
            )
        s = self.spec = POWER_CONNECTORS[name]
        if s.body is None:
            raise UnknownDimension(
                f"{name} outline is unknown (drawing unlabelled [{s.src[0]}]); pick an XT connector"
            )
        L, W, H = s.body
        add_box(self, W, L, H)
        self.paint(HOUSING_YELLOW)
        self.size, self.amps = (W, L, H), s.amps
        _face(self, "bottom", 0.0, True)
        self.add_interface(
            PlaneFace(name="mate"),
            self.add_anchor(
                make_anchor(
                    "mate",
                    (0.0, L / 2, H / 2),
                    z_axis=(0.0, 1.0, 0.0),
                    x_axis=(1.0, 0.0, 0.0),
                )
            ),
        )


# --------------------------------------------------------------------------- #
# Ring terminals
# --------------------------------------------------------------------------- #

# Insulation colour -> AWG range (thickest, thinnest) [S94]
RING_COLOURS: Dict[str, Tuple[int, int]] = {
    "red": (18, 22),
    "blue": (14, 16),
    "yellow": (10, 12),
}
RING_STUDS = (
    "#8",
    "#10",
    "1/4in",
    "5/16in",
    "3/8in",
)  # [S94]; metric M4-M8 tables unknown


def ring_terminal(awg: int, stud: str) -> str:
    """Insulated ring terminal for ``awg`` wire on ``stud``:
    ``"<colour> <stud>"``. Metric studs are not in the sources."""
    if stud not in RING_STUDS:
        raise UnknownDimension(
            f"stud {stud!r}: only {RING_STUDS} are sourced [S94] (metric tables unknown)"
        )
    for colour, (thick, thin) in RING_COLOURS.items():
        if thick <= int(awg) <= thin:
            return f"{colour} {stud}"
    raise UnknownDimension(
        f"AWG {awg} is outside the insulated ring range 10-22 AWG [S94]"
    )


# --------------------------------------------------------------------------- #
# Fuses
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class FuseSpec:
    """``shape`` box: ``dims`` = (length, width, height); cylinder: (length, d).
    ``None`` where the map says unknown."""

    name: str
    shape: str
    dims: Optional[Tuple[float, ...]]
    src: Tuple[str, ...]
    stud: Optional[str] = None
    amps: Optional[Tuple[float, float]] = None
    note: str = ""


FUSES: Dict[str, FuseSpec] = {
    s.name: s
    for s in (
        FuseSpec(
            "ATO",
            "box",
            None,
            ("S99", "S100"),
            note="19.1 / 5.1 unlabelled; old 257 drawing 19.05 x 14.48 (thickness unknown)",
        ),
        FuseSpec("MINI", "box", (10.9, 3.8, 8.8), ("S101",)),
        FuseSpec("MAXI", "box", None, ("S102",)),
        FuseSpec(
            "MIDI",
            "box",
            (41.0, 12.0, 8.3),
            ("S103", "S104"),
            stud="M5",
            note="holder uses M5 studs",
        ),
        FuseSpec(
            "MEGA",
            "box",
            (29.2, 19.0, 10.7),
            ("S105", "S106"),
            stud="M6 or M8",
            note="body; 68.6 long over the tabs, holes 6.6 (M6) / 8.6 (M8); stud pitch 50.8 only inferred",
        ),
        FuseSpec(
            "ANL",
            "box",
            None,
            ("S107",),
            stud="5/16in",
            amps=(50.0, 500.0),
            note="81 x 22.2, thickness unknown",
        ),
        FuseSpec(
            "Class T JLLN200",
            "cylinder",
            (61.9, 27.0),
            ("S108", "S109"),
            note="400 A: 69.9 long (sources conflict)",
        ),
        FuseSpec("5x20", "cylinder", (20.0, 5.0), (), note="size is in the name"),
        FuseSpec("6.3x32", "cylinder", (32.0, 6.3), (), note="size is in the name"),
    )
}


@part(
    category="Connectors/Power",
    name="Fuse",
    standard="Automotive blade / bolt-down / Class T / glass cartridge fuse body",
    configurations={
        "MIDI": dict(name="MIDI"),
        "MEGA": dict(name="MEGA"),
        "Class T 200 A": dict(name="Class T JLLN200"),
    },
)
class Fuse(Part):
    """A fuse body: boxes lie flat (length along X, ``bottom`` at z = 0);
    cartridges lie along X. Outlines the map marks unknown (ATO thickness,
    MAXI, ANL thickness) raise :class:`UnknownDimension`.

    Args:
        name: ``FUSES`` key.
    """

    def __init__(self, name: OneOf[list(FUSES)] = "MIDI"):
        if name not in FUSES:
            raise ElectronicsError(f"Unknown fuse {name!r}; pick {list(FUSES)}")
        s = self.spec = FUSES[name]
        if s.dims is None:
            raise UnknownDimension(
                f"{name} outline is incomplete in the sources ({s.note or 'unknown'})"
            )
        if s.shape == "box":
            L, W, H = s.dims
            add_box(self, L, W, H)
            self.size = (L, W, H)
            _face(self, "bottom", 0.0, True)
        else:
            L, D = s.dims
            a = self.add_anchor(
                make_anchor(
                    "axis",
                    (-L / 2, 0.0, D / 2),
                    z_axis=(1.0, 0.0, 0.0),
                    x_axis=(0.0, 1.0, 0.0),
                )
            )
            from cadbuildr.foundation import (
                Circle,
                Extrusion,
                Point,
                Sketch,
                anchor_plane,
            )

            sk = Sketch(anchor_plane(a))
            self.add_operation(Extrusion(Circle(Point(sk, 0.0, 0.0), D / 2), L))
            self.size = (L, D, D)
            _face(self, "bottom", 0.0, True)
        self.paint(FUSE_GREY)


# --------------------------------------------------------------------------- #
# BMS boards and the balance header
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class BMSSpec:
    model: str
    l: float
    w: float
    h: float
    src: Tuple[str, ...]
    series: str
    amps: Optional[float] = None
    note: str = ""


BMS_BOARDS: Dict[str, BMSSpec] = {
    s.model: s
    for s in (
        BMSSpec("Daly 3-16S common port", 75.0, 48.0, 14.0, ("S82",), "3-16"),
        BMSSpec(
            "Daly 15/16S Li-ion",
            75.0,
            48.0,
            9.0,
            ("S83",),
            "15-16",
            note="allow ~11 mm",
        ),
        BMSSpec("Daly 4S LFP 60A", 80.0, 61.0, 16.0, ("S84",), "4", amps=60.0),
        BMSSpec("JK B2A24S20P", 162.0, 102.0, 20.4, ("S85",), "8-24", amps=200.0),
    )
}
XH_MAX_S = (
    9  # 10S and above uses multi-row / proprietary connectors (unknown per vendor)
)


def balance_header(series: int, entry: str = "top") -> JSTConnector:
    """The balance connector of an ``series``-S pack: JST XH with S + 1
    pins (``JSTConnector("XH", S + 1)``; width (n - 1) * 2.5 + 4.9 [S81]).
    S + 1 is the convention (no vendor source fetched); 10S and above use
    multi-row or proprietary headers, unknown per vendor."""
    s = int(series)
    if s < 1:
        raise ElectronicsError("series must be >= 1")
    if s > XH_MAX_S:
        raise UnknownDimension(
            f"{s}S balance leads use multi-row / proprietary connectors (unknown per vendor)"
        )
    return JSTConnector(series="XH", positions=s + 1, entry=entry)


@part(
    category="Electronics/BMS",
    name="BMS board",
    standard="Battery management board outline (Daly, JK)",
    configurations={
        "Daly 4S LFP 60A": dict(model="Daly 4S LFP 60A"),
        "JK B2A24S20P": dict(model="JK B2A24S20P"),
    },
)
class BMSBoard(Part):
    """A BMS as its outline box (length X, width Y, height Z, ``bottom``
    at z = 0, ``top`` above). JBD sizes are unknown in the sources.

    Args:
        model: ``BMS_BOARDS`` key.
    """

    def __init__(self, model: OneOf[list(BMS_BOARDS)] = "Daly 4S LFP 60A"):
        if model not in BMS_BOARDS:
            raise ElectronicsError(
                f"Unknown BMS {model!r}; pick {list(BMS_BOARDS)} (JBD sizes unknown)"
            )
        s = self.spec = BMS_BOARDS[model]
        add_box(self, s.l, s.w, s.h)
        self.paint(PCB_GREEN)
        self.size = (s.l, s.w, s.h)
        _face(self, "bottom", 0.0, True)
        _face(self, "top", s.h, False)


__all__ = [
    "BMSBoard",
    "BMS_BOARDS",
    "FUSES",
    "Fuse",
    "POWER_CONNECTORS",
    "PowerConnector",
    "RING_COLOURS",
    "RING_STUDS",
    "UnknownDimension",
    "XH_MAX_S",
    "balance_header",
    "connector_for",
    "ring_terminal",
]
