"""The fallback part for a KiCad footprint no library rule claims.

Its land pattern is the KiCad footprint's own pads (so every hole lands
exactly where KiCad drilled it) and its body is a stand-in sized from the
footprint's fabrication outline, with a height / colour guessed from the
footprint name (see :func:`body_hint`). Electrolytic cans become
cylinders.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from .._solids import add_box, add_cylinder_z
from ..footprint import ElectronicComponent, Footprint, Pad


@dataclass
class BodyHint:
    height: float
    color: str
    shape: str = "box"  # box | cylinder | none
    diameter: float = 0.0


BLACK = "#1c1c1c"
METAL = "#b8bcc2"
CERAMIC = "#c9a46a"
RESISTOR = "#202020"
CONNECTOR = "#2a2a2a"
LED_COLOR = "#e8e8e0"
GOLD = "#c8a032"

# (regex on the footprint name, height mm, colour). First match wins.
_HINTS: list[tuple[str, float, str]] = [
    (r"^(R|RN|R_Array)_", 0.5, RESISTOR),
    (r"^(C|L|FB|Fuse)_\d{4}", 0.8, CERAMIC),
    (r"^D_\d{4}", 0.6, BLACK),
    (r"^L_", 3.0, "#4a4a4a"),
    (r"^D_\d{4}", 0.6, BLACK),
    (r"^LED_\d{4}", 0.7, LED_COLOR),
    (r"^LED_D(\d+(\.\d+)?)mm", 8.6, "#c03030"),
    (r"^D_(SOD|SMA|SMB|SMC|MiniMELF)", 1.2, BLACK),
    (r"(QFN|DFN|WSON|SON|VSON|UQFN|WQFN|LGA)", 0.9, BLACK),
    (r"(BGA|WLCSP|CSP)", 1.0, BLACK),
    (r"(LQFP|TQFP|QFP)", 1.6, BLACK),
    (r"(TSSOP|MSOP|SSOP|VSSOP|TSOP)", 1.2, BLACK),
    (r"(SOIC|SO-)", 1.75, BLACK),
    (r"^SOT|SC-70|SC-88", 1.1, BLACK),
    (r"TO-252|TO-263|DPAK", 2.3, BLACK),
    (r"^(DIP|PDIP)", 4.5, BLACK),
    (r"(ESP32|WROOM|WROVER|RF_Module|Module)", 3.1, METAL),
    (r"^Crystal_SMD", 0.9, METAL),
    (r"^Crystal_HC49", 3.6, METAL),
    (r"(Oscillator|Resonator)", 1.2, METAL),
    (r"^USB_C", 3.2, METAL),
    (r"^USB_Micro", 2.7, METAL),
    (r"^USB_Mini", 3.9, METAL),
    (r"^USB_A", 7.0, METAL),
    (r"^USB_B", 10.9, METAL),
    (r"(RJ45|8P8C|Ethernet|LPJ|HR911)", 13.5, METAL),
    (r"(microSD|MicroSD|SD_?Card|TF-)", 1.9, METAL),
    (r"(HDMI)", 3.4, METAL),
    (r"(BarrelJack|DC_?Jack|PJ-)", 11.0, BLACK),
    (r"^PinHeader", 8.5, CONNECTOR),
    (r"^PinSocket", 8.5, CONNECTOR),
    (r"^(JST|Molex|Hirose|TE_|Connector|Conn)", 5.0, "#f0eee0"),
    (r"^TerminalBlock", 10.0, "#2b6cb0"),
    (r"^SW_(Push|PUSH|Tactile|SPST)", 3.5, BLACK),
    (r"^SW_", 2.5, BLACK),
    (r"(Buzzer|Speaker)", 7.5, BLACK),
    (r"(Battery|CR20|CR12|BatteryHolder)", 3.5, METAL),
    (r"(Inductor|Choke)", 3.0, "#4a4a4a"),
    (r"(Relay)", 15.0, "#2050a0"),
    (r"(Transformer|Magjack)", 6.0, BLACK),
]

_FLAT = re.compile(
    r"(TestPoint|Fiducial|SolderJumper|NetTie|Logo|Symbol|MountingHole|"
    r"Jumper.*Bridged|Pad_|ArduinoLogo|OSHW|CopperArea|Kibuzzard|"
    r"Hole|Castellated|Edge|Label|QR|Via)",
    re.IGNORECASE,
)
_ELEC = re.compile(r"CP_Elec_(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)")
_RADIAL = re.compile(r"(?:CP|C)_Radial_D(\d+(?:\.\d+)?)mm(?:_H(\d+(?:\.\d+)?)mm)?")


def body_hint(name: str, through_hole: bool) -> BodyHint:
    """Best-guess body height / colour / shape for a footprint name."""
    if _FLAT.search(name):
        return BodyHint(0.0, BLACK, "none")
    m = _ELEC.search(name)
    if m:
        return BodyHint(float(m.group(2)), "#20304a", "cylinder", float(m.group(1)))
    m = _RADIAL.search(name)
    if m:
        d = float(m.group(1))
        h = float(m.group(2)) if m.group(2) else max(5.0, 1.6 * d)
        return BodyHint(h, "#20304a", "cylinder", d)
    for pat, h, col in _HINTS:
        if re.search(pat, name):
            return BodyHint(h, col)
    return BodyHint(5.0 if through_hole else 1.2, BLACK)


class KicadPart(ElectronicComponent):
    """A placed KiCad footprint with no library model: its exact pads plus a
    stand-in body.

    Args:
        name: footprint name (drives the body hint).
        pads: land pattern in the part frame (+Y up).
        body: ``(x0, x1, y0, y1)`` of the body outline in the part frame.
        courtyard: courtyard size for the layout checks.
        hint: body height / colour / shape (defaults from ``name``).
    """

    def __init__(
        self,
        name: str,
        pads: list[Pad],
        body: Optional[tuple[float, float, float, float]] = None,
        courtyard: tuple[float, float] = (0.0, 0.0),
        hint: Optional[BodyHint] = None,
    ):
        super().__init__()
        self.footprint_name = name
        self._pads = list(pads)
        self._courtyard = courtyard
        through_hole = any(p.drill > 0 for p in pads)
        self.hint = hint or body_hint(name, through_hole)
        self.body = body or _pads_bbox(pads)
        self._build()
        self.add_seat()

    def _build(self) -> None:
        h = self.hint
        x0, x1, y0, y1 = self.body
        w, d = max(x1 - x0, 0.2), max(y1 - y0, 0.2)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        if h.shape == "none" or h.height <= 0:
            # Flat items (test points, logos): a copper-thin marker so the
            # part still has a solid; the pads carry the real geometry.
            add_box(self, min(w, 1.0), min(d, 1.0), 0.035, cx, cy)
            self.paint(GOLD)
            return
        if h.shape == "cylinder":
            r = (h.diameter or min(w, d)) / 2.0
            add_cylinder_z(self, r, h.height, cx, cy)
        else:
            add_box(self, w, d, h.height, cx, cy)
        self.paint(h.color)

    def footprint(self) -> Footprint:
        return Footprint(self.footprint_name, pads=list(self._pads), courtyard=self._courtyard)


def _pads_bbox(pads: list[Pad]) -> tuple[float, float, float, float]:
    if not pads:
        return (-0.5, 0.5, -0.5, 0.5)
    r = [max(p.effective_pad_diameter(), 0.3) / 2.0 for p in pads]
    xs0 = [p.x - ri for p, ri in zip(pads, r)]
    xs1 = [p.x + ri for p, ri in zip(pads, r)]
    ys0 = [p.y - ri for p, ri in zip(pads, r)]
    ys1 = [p.y + ri for p, ri in zip(pads, r)]
    return (min(xs0), max(xs1), min(ys0), max(ys1))


def bbox_size(b: Optional[tuple[float, float, float, float]]) -> tuple[float, float]:
    if not b:
        return (0.0, 0.0)
    return (abs(b[1] - b[0]), abs(b[3] - b[2]))


__all__ = ["KicadPart", "BodyHint", "body_hint", "bbox_size"]
