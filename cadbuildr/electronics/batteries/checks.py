"""Pack design checks: ``pack.check()`` issues in the ``assembly.check()``
shape (``{severity, code, interfaces, components, delta, message, fix}``).

Rules from the published sources:

- Energy: ``Wh = S x P x V x Ah``; a battery above 100 Wh or a cell above
  20 Wh leaves the IATA small-battery threshold (PI 965 Section IA)
  [S139] https://www.iata.org/contentassets/05e6d8742b0047259bf3a700bc9d42b9/lithium-battery-guidance-document.pdf
- Strip current: table B of the nickel-strip guide [S76]; busbar ampacity [S77].
- Creepage between opposite-polarity strips and busbars across plastic:
  >= 1.25 mm for packs up to 63 V (IEC 60664-1 PD2, material group III);
  4.0 mm on the 400 V row [S137] https://www.ti.com/lit/pdf/slup419 ; the
  rows between are not public, so a pack above 63 V is checked against 4.0.
- Cell gap >= 2 mm for propagation; ~0.5 mm is too tight; 3 mm + mica for
  high energy [S145] https://ntrs.nasa.gov/api/citations/20150020936/downloads/20150020936.pdf
- >= 2 mm free above the positive caps to vent [S147]
  https://ul.org/wp-content/uploads/2024/11/Finegan_ULBatterySafetySeminar_Aug2020_0.pdf
- Glands sized to the measured cable OD (Lapp ST-M clamp range [S110]).
"""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from cadbuildr.foundation.checks import issue

AIR_BATTERY_WH = 100.0  # [S139]
AIR_CELL_WH = 20.0  # [S139]
CREEPAGE_63V = 1.25  # mm, PD2 group III, 63 V RMS row [S137]
CREEPAGE_400V = 4.0  # mm, PD2 group III, 400 V row [S137]
MIN_CELL_GAP = 2.0  # mm [S145]
MIN_VENT_CLEARANCE = 2.0  # mm [S147]

Rect = Tuple[float, float, float, float]  # xmin, ymin, xmax, ymax


def energy_wh(
    series: int, parallel: int, cell_v: Optional[float], cell_ah: Optional[float]
) -> Optional[float]:
    """``S x P x V x Ah``, None when V or Ah is unknown."""
    if cell_v is None or cell_ah is None:
        return None
    return float(series) * float(parallel) * float(cell_v) * float(cell_ah)


def required_creepage(voltage: Optional[float]) -> float:
    """Creepage across plastic between opposite polarities for a pack of
    ``voltage`` (nominal, V): 1.25 mm up to 63 V, 4.0 mm (the 400 V row)
    above; unknown voltage is treated as <= 63 V (the map's <= 60 V rule)."""
    if voltage is None or voltage <= 63.0:
        return CREEPAGE_63V
    return CREEPAGE_400V


def rect_gap(a: Rect, b: Rect) -> float:
    """Shortest distance between two axis-aligned rectangles (0 if they touch)."""
    dx = max(b[0] - a[2], a[0] - b[2], 0.0)
    dy = max(b[1] - a[3], a[1] - b[3], 0.0)
    return math.hypot(dx, dy)


def min_net_gap(nets: Dict[Any, Sequence[Rect]]) -> Tuple[float, Any, Any]:
    """Smallest edge-to-edge gap between conductors of different nets on one
    face: ``(gap, net_a, net_b)``; ``inf`` with a single net."""
    best = (math.inf, None, None)
    keys = list(nets)
    for i, ka in enumerate(keys):
        for kb in keys[i + 1 :]:
            for ra in nets[ka]:
                for rb in nets[kb]:
                    g = rect_gap(ra, rb)
                    if g < best[0]:
                        best = (g, ka, kb)
    return best


def gland_issues(
    leads: Iterable[Tuple[Any, ...]], component: str
) -> List[Dict[str, Any]]:
    """Each ``(thread, clamp_min, clamp_max, cable_od, strict)`` lead gland:
    error when the measured OD is outside the clamp range, a note (a warning
    when ``strict``, e.g. an IPX5+ case) when no OD was given."""
    out = []
    for i, lead in enumerate(leads, start=1):
        thread, lo, hi, od = lead[:4]
        strict = bool(lead[4]) if len(lead) > 4 else False
        if od is None:
            out.append(
                issue(
                    "warning" if strict else "info",
                    "battery.gland_cable_od",
                    f"lead gland {i} ({thread}, clamps {lo:g}-{hi:g} mm): cable OD not given, "
                    "so the strain relief and seal are unchecked",
                    [component],
                    fix="measure the lead (a gauge is not an OD) and pass it: glands=[(wall, thread, od)]",
                )
            )
        elif not lo <= float(od) <= hi:
            out.append(
                issue(
                    "error",
                    "battery.gland_cable_od",
                    f"lead gland {i} ({thread}) clamps {lo:g}-{hi:g} mm; the {float(od):g} mm lead "
                    f"{'slips through' if float(od) < lo else 'does not fit'} [S110]",
                    [component],
                    delta={"mm": round(float(od) - (lo if float(od) < lo else hi), 2)},
                    fix="pick the gland with cadbuildr.electronics.enclosures.gland_for(od)",
                )
            )
    return out


def pack_issues(pack: Any) -> List[Dict[str, Any]]:
    """The checks of a :class:`~cadbuildr.electronics.batteries.pack.CellPack` (its
    ``__checks__``): Wh vs 100 Wh / 20 Wh per cell, strip current, creepage
    between opposite-polarity strips, cell gap, vent-cap clearance and the
    lead glands of its enclosure."""
    name = pack.name.value
    out: List[Dict[str, Any]] = []
    s, p = pack.series, pack.parallel

    # -- energy ---------------------------------------------------------------
    wh = energy_wh(s, p, pack.cell_voltage, pack.capacity_ah)
    if wh is None:
        out.append(
            issue(
                "info",
                "battery.energy",
                f"{s}S{p}P {pack.cell}: Wh not checked ("
                + (
                    "cell capacity"
                    if pack.cell_voltage is not None
                    else "cell voltage and capacity"
                )
                + " unknown: the catalogue has no capacities)",
                [name],
                fix="pass cell_voltage= and capacity_ah= from the cell datasheet",
            )
        )
    else:
        cell_wh = float(pack.cell_voltage) * float(pack.capacity_ah)
        pack.energy_wh = round(wh, 1)
        if wh > AIR_BATTERY_WH:
            out.append(
                issue(
                    "warning",
                    "battery.energy",
                    f"{wh:.0f} Wh is above the 100 Wh small-battery limit: air transport is "
                    "PI 965 Section IA (UN3480, <= 30 % SOC) [S139]",
                    [name],
                    delta={"Wh": round(wh - AIR_BATTERY_WH, 1)},
                    fix="split the pack below 100 Wh or plan for Class 9 shipping",
                )
            )
        if cell_wh > AIR_CELL_WH:
            out.append(
                issue(
                    "warning",
                    "battery.cell_energy",
                    f"{cell_wh:.1f} Wh per cell is above the 20 Wh small-cell limit [S139]",
                    [name],
                    delta={"Wh": round(cell_wh - AIR_CELL_WH, 1)},
                )
            )
        if wh <= AIR_BATTERY_WH and cell_wh <= AIR_CELL_WH:
            out.append(
                issue(
                    "info",
                    "battery.energy",
                    f"{wh:.1f} Wh ({cell_wh:.1f} Wh per cell): inside the 100 Wh / 20 Wh limits [S139]",
                    [name],
                )
            )

    # -- strip current --------------------------------------------------------
    st, sw, nl = pack.strip
    if pack.group_current is None:
        out.append(
            issue(
                "info",
                "battery.strip_current",
                f"strip current not checked ({st:g} x {sw:g} mm x {nl})",
                [name],
                fix="pass group_current= (continuous pack current, A)",
            )
        )
    else:
        from .interconnect import strip_rating

        opt, acc, poor = strip_rating(st, sw)
        per = float(pack.group_current) / p / nl
        sev, what = (
            ("info", "optimal")
            if per <= opt
            else ("info", "acceptable") if per <= acc else ("error", "poor")
        )
        out.append(
            issue(
                sev,
                "battery.strip_current",
                f"{per:.1f} A per {st:g} x {sw:g} mm strip ({pack.group_current:g} A over {p} rows x {nl} "
                f"layers): {what} (table B: optimal <= {opt:g}, acceptable <= {acc:g} A) [S76]",
                [name],
                delta={"A": round(per - acc, 2)} if sev == "error" else None,
                fix=(
                    "stack layers (strip_layers=), a thicker strip or copper"
                    if sev == "error"
                    else None
                ),
            )
        )

    # -- creepage between opposite-polarity strips ---------------------------
    need = required_creepage(pack.voltage)
    for face, nets in pack.strip_nets.items():
        gap, a, b = min_net_gap(nets)
        if gap == math.inf:
            continue
        if gap < need - 1e-9:
            out.append(
                issue(
                    "error",
                    "battery.creepage",
                    f"{face} strips {a} and {b} are {gap:.2f} mm apart; opposite polarities "
                    f"need >= {need:g} mm across plastic (IEC 60664-1 PD2, group III) [S137]",
                    [name],
                    delta={"mm": round(gap - need, 3)},
                    fix="narrower strips, a larger pitch or an insulating barrier",
                )
            )
        else:
            out.append(
                issue(
                    "info",
                    "battery.creepage",
                    f"{face}: {gap:.1f} mm between opposite-polarity strips (>= {need:g} mm) [S137]",
                    [name],
                )
            )

    # -- cell gap -------------------------------------------------------------
    if pack.gap < MIN_CELL_GAP - 1e-9:
        out.append(
            issue(
                "warning",
                "battery.cell_gap",
                f"{pack.gap:.2f} mm between cells is under the 2 mm propagation practice; "
                "~0.5 mm is too tight, 3 mm + mica for high energy [S145]",
                [name],
                delta={"mm": round(pack.gap - MIN_CELL_GAP, 3)},
                fix="CellPack(gap=2.0) (or gap=3.0, mica=True)",
            )
        )

    # -- vent-cap clearance ---------------------------------------------------
    if pack.vent_clearance < MIN_VENT_CLEARANCE - 1e-9:
        faces = " and ".join(pack.vent_faces)
        out.append(
            issue(
                "warning",
                "battery.vent_clearance",
                f"{pack.vent_clearance:g} mm free above the positive caps ({faces}): a cell needs "
                ">= 2 mm to vent and eject [S147]",
                [name],
                delta={"mm": round(pack.vent_clearance - MIN_VENT_CLEARANCE, 3)},
                fix="CellPack(plenum=True) leaves 2 mm at both cap faces",
            )
        )

    # -- lead glands (set by the enclosure) ----------------------------------
    out += gland_issues(getattr(pack, "lead_glands", None) or [], name)
    return out


def busbar_issues(bar: Any) -> List[Dict[str, Any]]:
    """A :class:`~cadbuildr.electronics.batteries.interconnect.Busbar`'s current check
    (over-current already raises at construction)."""
    name = bar.name.value
    if bar.current is None:
        return [
            issue(
                "info",
                "battery.busbar_current",
                f"{bar.bar} in copper bar ({bar.ampacity:g} A [S77]): current not checked",
                [name],
                fix="pass current= (continuous, A)",
            )
        ]
    return [
        issue(
            "info",
            "battery.busbar_current",
            f"{bar.current:g} A on a {bar.bar} in bar rated {bar.ampacity:g} A "
            f"({bar.current / bar.ampacity:.0%}) [S77]",
            [name],
        )
    ]


__all__ = [
    "AIR_BATTERY_WH",
    "AIR_CELL_WH",
    "CREEPAGE_400V",
    "CREEPAGE_63V",
    "MIN_CELL_GAP",
    "MIN_VENT_CLEARANCE",
    "busbar_issues",
    "energy_wh",
    "gland_issues",
    "min_net_gap",
    "pack_issues",
    "rect_gap",
    "required_creepage",
]
