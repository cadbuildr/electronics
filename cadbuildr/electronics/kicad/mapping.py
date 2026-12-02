"""KiCad footprint → library part, checked pad by pad.

A **rule** looks at a footprint (name, 3D-model names, value) and returns a
library part — or ``None``. Rules are tried in order; the first part that
**fits** wins. Fitting is what makes the mapping safe: the library part's
own land pattern is laid over the KiCad pads, trying the four quarter turns,
and the part is only used if its pads land on KiCad's (within
:data:`TOL_TH` for holes, :data:`TOL_SMD` for lands). The board is then
drilled from the **KiCad** pads, so a mapped part changes the 3D body,
never the holes.

Add a rule for your own parts::

    from cadbuildr.electronics.kicad import kicad_rule

    @kicad_rule(r"^MyConn_(\\d+)P")
    def my_conn(fp, m):
        return MyConnector(int(m.group(1)))

Anything no rule claims becomes a :class:`~.generic.KicadPart`.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Optional

from ..footprint import Pad
from .model import KFootprint, rotate

#: Max distance between a library pad and its KiCad pad (mm).
TOL_TH = 0.35
TOL_SMD = 0.6

RuleFn = Callable[[KFootprint, "re.Match[str]"], Any]


@dataclass
class Rule:
    name: str
    pattern: "re.Pattern[str]"
    build: RuleFn
    on: str = "name"  # name | model | any


_RULES: list[Rule] = []


def kicad_rule(pattern: str, *, on: str = "any", name: str = "", first: bool = False):
    """Register a footprint → part rule. ``pattern`` is a regex searched in
    the footprint name (``on="name"``), its 3D-model file names
    (``on="model"``) or both (``"any"``). The function gets the footprint
    and the match and returns a placeable part, or ``None`` to pass."""

    def deco(fn: RuleFn) -> RuleFn:
        rule = Rule(name or fn.__name__, re.compile(pattern), fn, on)
        if first:
            _RULES.insert(0, rule)
        else:
            _RULES.append(rule)
        return fn

    return deco


def rules() -> list[Rule]:
    return list(_RULES)


def candidates(fp: KFootprint) -> list[tuple[str, Any]]:
    """``[(rule name, part), ...]`` every rule proposes for ``fp``."""
    out = []
    for rule in _RULES:
        keys = []
        if rule.on in ("name", "any"):
            keys.append(fp.name)
        if rule.on in ("model", "any"):
            keys += fp.model_names
        for key in keys:
            m = rule.pattern.search(key)
            if not m:
                continue
            try:
                part = rule.build(fp, m)
            except Exception:  # noqa: BLE001 - a rule that can't build passes
                part = None
            if part is not None:
                out.append((rule.name, part))
                break
    return out


# -- fitting -----------------------------------------------------------------


@dataclass
class Fit:
    rotation: float  # library placement rotation (deg)
    x: float
    y: float
    matched: int
    total: int
    max_error: float


def _lib_board(pads: list[Pad], rot: float, side: str) -> list[tuple[float, float]]:
    """Library pad positions on the board for a placement at the origin
    (bottom side mirrors local Y first, as ``PCB.place`` does)."""
    out = []
    for p in pads:
        local = (p.x, -p.y) if side == "bottom" else (p.x, p.y)
        out.append(rotate(local, rot))
    return out


def fit(fp: KFootprint, lib_pads: list[Pad]) -> Optional[Fit]:
    """Best pose of a library land pattern over the KiCad pads, or ``None``.

    Every library through-hole pad must land on a KiCad hole, and at least
    70% of all library pads on a KiCad pad of the same kind."""
    if not lib_pads:
        return None
    kpads = [p for p in fp.pads if p.kind != "np_thru_hole"] or list(fp.pads)
    ksites = [fp.to_board((p.x, p.y)) for p in kpads]
    kholes = [p.is_hole for p in kpads]
    if not ksites:
        return None
    best: Optional[Fit] = None
    lib_holes = [p.is_through_hole for p in lib_pads]
    for k in range(4):
        rot = (fp.rotation + 90.0 * k) % 360.0
        q = _lib_board(lib_pads, rot, fp.side)
        anchors = [i for i, h in enumerate(lib_holes) if h] or [0]
        a0 = anchors[0]
        trials = [
            (sx - q[a0][0], sy - q[a0][1])
            for (sx, sy), h in zip(ksites, kholes)
            if h == lib_holes[a0]
        ]
        cx = sum(s[0] for s in ksites) / len(ksites) - sum(p[0] for p in q) / len(q)
        cy = sum(s[1] for s in ksites) / len(ksites) - sum(p[1] for p in q) / len(q)
        trials.append((cx, cy))
        for tx, ty in trials:
            matched, worst, ok = 0, 0.0, True
            for (px, py), hole in zip(q, lib_holes):
                X, Y = px + tx, py + ty
                tol = TOL_TH if hole else TOL_SMD
                d = min(
                    (
                        math.hypot(X - s[0], Y - s[1])
                        for s, kh in zip(ksites, kholes)
                        if kh == hole
                    ),
                    default=math.inf,
                )
                if d <= tol:
                    matched += 1
                    worst = max(worst, d)
                elif hole:
                    ok = False
                    break
            if not ok or matched < max(1, math.ceil(0.7 * len(lib_pads))):
                continue
            cand = Fit(rot, tx, ty, matched, len(lib_pads), worst)
            if best is None or (cand.matched, -cand.max_error) > (best.matched, -best.max_error):
                best = cand
    return best


def kicad_pads_in_frame(fp: KFootprint, x: float, y: float, rot: float, side: str) -> list[Pad]:
    """The KiCad pads expressed in a part frame placed at ``(x, y, rot,
    side)`` — the land pattern to drill, whatever body sits on it."""
    out = []
    for p in fp.pads:
        bx, by = fp.to_board((p.x, p.y))
        lx, ly = rotate((bx - x, by - y), -rot)
        if side == "bottom":
            ly = -ly
        land = min(p.size) if min(p.size) > 0 else max(p.size)
        if p.kind == "np_thru_hole":
            land = p.drill  # no copper ring on a mechanical hole
        out.append(
            Pad(lx, ly, drill=p.drill if p.is_hole else 0.0, pad_diameter=land, name=p.number)
        )
    return out


# -- the built-in rules --------------------------------------------------------


@lru_cache(maxsize=1)
def _package_index() -> list[tuple[str, str]]:
    data = json.loads(
        (Path(__file__).resolve().parent.parent / "data" / "packages.json").read_text()
    )
    out = []
    for code, pkg in data.items():
        kfp = pkg.get("kicad_fp", "")
        if kfp:
            out.append((kfp.split(":", 1)[-1], code))
    out.sort(key=lambda t: len(t[0]), reverse=True)  # longest name first
    return out


def _package_for(key: str) -> Optional[str]:
    for kname, code in _package_index():
        if key == kname or key.startswith(kname + "_"):
            return code
    return None


@kicad_rule(r".+", name="catalog-package")
def _catalog_package(fp: KFootprint, m: "re.Match[str]"):
    """Any footprint whose name (or 3D model) is a catalogued KiCad package
    (``R_0805_2012Metric``, ``SOIC-8_3.9x4.9mm_P1.27mm``, ``TO-220-3_Vertical``…)."""
    from ..catalog import Catalog

    code = _package_for(m.group(0))
    if not code:
        return None
    part = Catalog.load().build_package(code)
    part.package = part.package_code = code  # BOM column + code emitter
    return part


@kicad_rule(r"^Pin(Header|Socket)_(\d)x(\d+)_P2\.54mm_Vertical", name="header")
def _header(fp, m):
    from ..components.connectors import FemaleHeader, PinHeader

    rows, n = int(m.group(2)), int(m.group(3))
    if rows not in (1, 2) or not 1 <= n <= 50:
        return None
    cls = PinHeader if m.group(1) == "Header" else FemaleHeader
    return cls(positions=n, rows=rows)


@kicad_rule(r"^USB_C_Receptacle", name="usb-c")
def _usb_c(fp, m):
    from ..components.connectors import USBTypeC

    return USBTypeC()


@kicad_rule(r"^USB_Micro-B", name="usb-micro-b")
def _usb_micro(fp, m):
    from ..components.connectors import USBMicroB

    return USBMicroB()


@kicad_rule(r"^USB_A_", name="usb-a")
def _usb_a(fp, m):
    from ..components.connectors import USBTypeA

    return USBTypeA(2 if "Stacked" in fp.name else 1)


@kicad_rule(r"^JST_(PH|XH|SH|GH)_[A-Z]*?(\d+)B-.*_(Vertical|Horizontal)", name="jst")
def _jst(fp, m):
    from ..components.jst import JSTConnector

    entry = "top" if m.group(3) == "Vertical" else "side"
    return JSTConnector(series=m.group(1), positions=int(m.group(2)), entry=entry)


@kicad_rule(r"^SW_(PUSH|Push)_6mm|SW_Push_1P1T_NO_6x6mm|SW_SPST_TL3342", name="tactile")
def _tactile(fp, m):
    from ..components.misc import TactileButton

    return TactileButton("6x6")


@kicad_rule(r"^SW_PUSH_12mm|SW_Push_1P1T_NO_12x12", name="tactile-12")
def _tactile12(fp, m):
    from ..components.misc import TactileButton

    return TactileButton("12x12")


@kicad_rule(r"^BarrelJack", name="barrel-jack")
def _barrel(fp, m):
    from ..components.connectors import BarrelJack

    return BarrelJack()


@kicad_rule(r"^Crystal_HC49-U_Vertical|^Crystal_HC49-4H_Vertical", name="crystal-hc49")
def _crystal(fp, m):
    from ..components.misc import Crystal

    return Crystal()


@kicad_rule(r"^LED_D(3\.0|5\.0)mm$", name="led-tht")
def _led(fp, m):
    from ..components.diodes import LED

    return LED(diameter=float(m.group(1)))


@kicad_rule(r"(RJ45|8P8C)", name="rj45")
def _rj45(fp, m):
    from ..components.connectors import RJ45

    return RJ45()


@kicad_rule(r"(microSD|MicroSD|Micro_SD|TF_CARD)", name="microsd")
def _microsd(fp, m):
    from ..components.connectors import MicroSDSocket

    return MicroSDSocket()


@kicad_rule(r"ESP32-(S3-WROOM-1|WROOM-32E?|WROOM-32D?)", name="rf-module")
def _rf(fp, m):
    from ..components.modules import RF_MODULES, RFModule

    want = "ESP32-S3-WROOM-1" if m.group(1).startswith("S3") else "ESP32-WROOM-32E"
    return RFModule(want) if want in RF_MODULES else None


__all__ = [
    "kicad_rule",
    "rules",
    "candidates",
    "fit",
    "Fit",
    "kicad_pads_in_frame",
    "TOL_TH",
    "TOL_SMD",
]
