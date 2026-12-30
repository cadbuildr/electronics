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
- S110 https://www.rotorama.com/assets/docs/b44c1efac18d74bc06d6cbcc02bbcd47/45426-1/manual-xt30u-en.pdf
  (Amass XT30U drawing: mated pair 20.1 long, 10.2 high); masses XT30U-M
  0.7 g / -F 0.9 g (https://hobbyking.com/xt30u-m-f-male-female-5pairs-per-bag.html)
- S111 https://shillehtek.com/products/hx-2s-jh20-2s-7-4v-18650-lithium-battery-protection-board-10a-with-balancer
  (HX-2S-JH20 46.7 x 23 x 3.15); S112 Open Duck Mini v2 ``bms.stl``
  (the upstream 2S 20 A board, measured 40.6 x 15.9 x 3.6)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

from cadbuildr.foundation import Part, make_anchor
from cadbuildr.foundation.interfaces import PlaneFace
from cadbuildr.foundation.library import OneOf, part

from ._solids import add_box
from .components.jst import JSTConnector
from .errors import ElectronicsError
from .interfaces import ConnectorPort
from .purchase import Purchase, bom_of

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

    Example::

        from cadbuildr.electronics import PowerConnector

        PowerConnector(name="XT60")

    Other interfaces (default inputs, mm): ``port`` ConnectorPort at (0, 10.8,
    4.2), facing +Y.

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
        self.name_key = name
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
        # the mouth as a connector port (kind "xt30", "xt60", ...), for cables
        self.add_interface(
            ConnectorPort(kind=name.lower(), width=W, height=H),
            self.add_anchor(
                make_anchor(
                    "port",
                    (0.0, L / 2, H / 2),
                    z_axis=(0.0, 1.0, 0.0),
                    x_axis=(1.0, 0.0, 0.0),
                )
            ),
            group="ports",
        )

    def __bom__(self):
        buy = CONNECTOR_PURCHASE.get(self.name_key)
        if buy is None:
            return {
                "part_number": self.name_key,
                "procurement": "buy",
                "category": "Connectors/Power",
            }
        return bom_of(buy)


CONNECTOR_PURCHASE: Dict[str, Purchase] = {
    "XT30": Purchase(
        part_number="XT30U-F",
        designation="Amass XT30U female (battery side), 15 A / 30 A peak",
        manufacturer="Amass (Gator RC XT30U pair in the US)",
        vendor="Gator RC",
        sku="GRC-BPC-526",
        url="https://www.gator-rc.com/products/gator-rc-xt30u-connector-1-pair",
        unit_cost=2.15,
        mass_g=0.9,
        sources=(
            "https://www.rotorama.com/assets/docs/b44c1efac18d74bc06d6cbcc02bbcd47/45426-1/manual-xt30u-en.pdf",
        ),
        category="Connectors/Power",
        extra={
            "mate": "XT30U-M (0.7 g)",
            "price_note": "price of one M/F pair",
            "alt": "TME XT30U-M $0.71 https://www.tme.com/mx/en/details/xt30u-m/dc-power-connectors/amass/",
        },
    ),
}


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

    Example::

        from cadbuildr.electronics import Fuse

        Fuse(name="MIDI")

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
        BMSSpec(
            "HX-2S-JH20",
            46.7,
            23.0,
            3.15,
            ("S111",),
            "2",
            amps=10.0,
            note="balanced 2S Li-ion 8.4 V; another vendor gives 50 x 22 x 3.5",
        ),
        BMSSpec(
            "2S 20A (Open Duck)",
            40.6,
            15.9,
            3.6,
            ("S112",),
            "2",
            amps=20.0,
            note="upstream Open Duck Mini v2 BMS, outline from its model",
        ),
    )
}
BMS_PURCHASE: Dict[str, Purchase] = {
    "2S 20A (Open Duck)": Purchase(
        part_number="2S-20A-BMS",
        designation="2S 7.4 V Li-ion BMS protection board, 20 A",
        manufacturer="generic",
        vendor="upstream BOM (shorturl.at/OEXM1)",
        url="https://shorturl.at/OEXM1",
        unit_cost=None,
        mass_g=3.0,
        category="Electronics/BMS",
        extra={
            "upstream_price_eur": 8.4,
            "mass_note": "estimate",
            "alt_us": "HX-2S-JH20 (10 A) at ShillehTek, $6.99",
        },
    ),
    "HX-2S-JH20": Purchase(
        part_number="HX-2S-JH20",
        designation="HX-2S-JH20 2S 7.4 V Li-ion BMS with balancing, 10 A",
        manufacturer="generic",
        vendor="ShillehTek",
        sku="ST-GC2VNNJQIF5M",
        url="https://shillehtek.com/products/hx-2s-jh20-2s-7-4v-18650-lithium-battery-protection-board-10a-with-balancer",
        unit_cost=6.99,
        mass_g=3.0,
        category="Electronics/BMS",
        extra={"mass_note": "estimate"},
    ),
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
        "2S 20A (Open Duck)": dict(model="2S 20A (Open Duck)"),
    },
)
class BMSBoard(Part):
    """A BMS as its outline box (length X, width Y, height Z, ``bottom``
    at z = 0, ``top`` above). JBD sizes are unknown in the sources.

    Example::

        from cadbuildr.electronics import BMSBoard

        BMSBoard(model="Daly 4S LFP 60A")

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

    def __bom__(self):
        buy = BMS_PURCHASE.get(self.spec.model)
        if buy is None:
            return {
                "part_number": self.spec.model,
                "procurement": "buy",
                "category": "Electronics/BMS",
            }
        return bom_of(buy)


# ---------------------------------------------------------------------------
# Power network model + budget checks
# ---------------------------------------------------------------------------
# Power network model + budget checks for battery-powered devices (robots, gadgets).
#
# Describe the source, the protection chain, the regulated rails and the loads;
# :func:`power_budget` returns findings (as plain dicts → convert with your
# review layer) for every rating that is exceeded or too tight:
#
# PWR-001 error  peak current exceeds a protection/connector/switch/source rating (warn when it stays within the
#                part's short-time rating ``short_a``: a time-bounded peak, e.g. a stall the servos' own overload
#                shutdown ends — the bound must be argued by the caller)
# PWR-002 warn   typical current above 80 % of a continuous rating
# PWR-003 error  a load's voltage window does not contain its rail voltage range
# PWR-004 error  regulator output current exceeded (peak); warn when within the regulator's ``short_a``
# PWR-005 warn   wire gauge below ampacity for the branch current
# PWR-006 info   estimated runtime at typical draw


# Chassis-wiring ampacity (A) for short runs, silicone-insulated stranded copper (conservative).
AWG_AMPACITY = {
    26: 2.2,
    24: 3.5,
    22: 5.0,
    20: 7.5,
    18: 10.0,
    16: 13.0,
    14: 17.0,
    12: 23.0,
}


@dataclass
class Source:
    name: str
    v_min: float
    v_nom: float
    v_max: float
    capacity_ah: float
    max_continuous_a: float


@dataclass
class Rated:
    """Anything in series with the source: fuse, switch, connector, BMS, main lead."""

    name: str
    continuous_a: float
    awg: int | None = None
    short_a: float | None = None  # short-time / burst rating (datasheet), if any


@dataclass
class Rail:
    name: str
    v: float | None  # None = unregulated (battery voltage)
    max_out_a: float | None = None
    efficiency: float = 0.9
    short_a: float | None = (
        None  # short-time output limit (e.g. the regulator's instantaneous current limit)
    )


@dataclass
class Load:
    name: str
    rail: str
    typ_a: float
    peak_a: float
    count: int = 1
    v_window: tuple[float, float] | None = None
    awg: int | None = None  # branch wire


@dataclass
class PowerNetwork:
    source: Source
    series: list[Rated] = field(default_factory=list)
    rails: list[Rail] = field(default_factory=list)
    loads: list[Load] = field(default_factory=list)

    def rail(self, name):
        return next(r for r in self.rails if r.name == name)


def power_budget(net: PowerNetwork) -> list[dict]:
    out: list[dict] = []
    s = net.source

    def f(rule, sev, parts, msg, value=None, threshold=None):
        out.append(
            dict(
                rule=rule,
                severity=sev,
                parts=tuple(parts),
                message=msg,
                value=value,
                threshold=threshold,
            )
        )

    # current drawn from the battery, per rail
    batt_typ = batt_peak = 0.0
    for rail in net.rails:
        loads = [l for l in net.loads if l.rail == rail.name]
        typ = sum(l.typ_a * l.count for l in loads)
        peak = sum(l.peak_a * l.count for l in loads)
        if rail.max_out_a is not None and peak > rail.max_out_a:
            short = rail.short_a is not None and peak <= rail.short_a
            f(
                "PWR-004",
                "warn" if short else "error",
                (rail.name,),
                f"rail peak {peak:.2f} A > regulator {rail.max_out_a} A"
                + (
                    f" (within its {rail.short_a:g} A short-time limit: time-bounded peak only)"
                    if short
                    else ""
                ),
                peak,
                rail.max_out_a,
            )
        if rail.v is None:
            batt_typ += typ
            batt_peak += peak
        else:
            batt_typ += typ * rail.v / (s.v_nom * rail.efficiency)
            batt_peak += peak * rail.v / (s.v_min * rail.efficiency)
        for l in loads:
            lo, hi = (s.v_min, s.v_max) if rail.v is None else (rail.v, rail.v)
            if l.v_window and not (l.v_window[0] <= lo and hi <= l.v_window[1]):
                f(
                    "PWR-003",
                    "error",
                    (l.name, rail.name),
                    f"rail spans {lo:.1f}–{hi:.1f} V but {l.name} accepts {l.v_window[0]}–{l.v_window[1]} V",
                )
            if l.awg is not None and l.peak_a * l.count > AWG_AMPACITY.get(l.awg, 0):
                f(
                    "PWR-005",
                    "warn",
                    (l.name,),
                    f"{l.awg} AWG carries {l.peak_a * l.count:.1f} A peak > {AWG_AMPACITY.get(l.awg)} A",
                )
    for r in [Rated(s.name, s.max_continuous_a), *net.series]:
        if batt_peak > r.continuous_a:
            short = r.short_a is not None and batt_peak <= r.short_a
            f(
                "PWR-001",
                "warn" if short else "error",
                (r.name,),
                f"peak draw {batt_peak:.1f} A > {r.name} {r.continuous_a} A rating"
                + (
                    f" (within its {r.short_a:g} A short-time rating: time-bounded peak only)"
                    if short
                    else ""
                ),
                batt_peak,
                r.continuous_a,
            )
        elif batt_typ > 0.8 * r.continuous_a:
            f(
                "PWR-002",
                "warn",
                (r.name,),
                f"typical {batt_typ:.1f} A is >80 % of {r.continuous_a} A",
                batt_typ,
                r.continuous_a,
            )
        if r.awg is not None and batt_peak > AWG_AMPACITY.get(r.awg, 0):
            f(
                "PWR-005",
                "warn",
                (r.name,),
                f"{r.awg} AWG main lead carries {batt_peak:.1f} A peak > {AWG_AMPACITY.get(r.awg)} A",
            )
    if batt_typ > 0:
        f(
            "PWR-006",
            "info",
            (s.name,),
            f"runtime ≈ {60 * 0.8 * s.capacity_ah / batt_typ:.0f} min at {batt_typ:.1f} A typical (80 % usable)",
            batt_typ,
            None,
        )
    return out


__all__ = [
    "AWG_AMPACITY",
    "Source",
    "Rated",
    "Rail",
    "Load",
    "PowerNetwork",
    "power_budget",
    "BMSBoard",
    "BMS_BOARDS",
    "BMS_PURCHASE",
    "CONNECTOR_PURCHASE",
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
