"""KiCad → CADbuildr: turn any ``.kicad_pcb`` into a populated foundation
``PCB`` — or into the Python that builds it.

```python
from cadbuildr.electronics.kicad import import_kicad_pcb, kicad_to_python

res = import_kicad_pcb("board.kicad_pcb")   # -> KicadImport
pcb = res.pcb                               # a PCB: show(pcb), enclosures, checks
print(res.report())                         # what mapped to library parts, what didn't
open("board.py", "w").write(kicad_to_python(res))   # editable foundation code
```

Footprints that a rule maps **and** whose land pattern fits the KiCad pads
become library parts (headers, USB, JST, catalog packages...); everything
else is a :class:`KicadPart` with its exact pads and a stand-in body.
Holes always come from KiCad. See ``docs/KICAD.md``.
"""

from __future__ import annotations

from ..footprint import Pad
from .build import KicadImport, PlacedItem, _with_pads, import_kicad_pcb, kicad_to_python
from .compare import compare_boards
from .generic import BodyHint, KicadPart, body_hint
from .mapping import candidates, fit, kicad_rule, rules
from .model import KBoard, KFootprint, KPad, read_kicad_pcb
from .sources import OPEN_BOARDS, OpenBoard, fetch_board, open_board


def pads(rows: list[tuple]) -> list[Pad]:
    """``[(x, y, drill, land, name), ...]`` → ``[Pad, ...]`` (the compact form
    :func:`kicad_to_python` writes)."""
    return [Pad(x, y, drill=d, pad_diameter=land, name=str(n)) for x, y, d, land, n in rows]


def with_pads(part, land_pattern: list[Pad]):
    """Place ``part`` with ``land_pattern`` drilled instead of its own pads
    (the body stays the library one)."""
    return _with_pads(part, land_pattern)


__all__ = [
    "import_kicad_pcb",
    "kicad_to_python",
    "read_kicad_pcb",
    "compare_boards",
    "open_board",
    "fetch_board",
    "OPEN_BOARDS",
    "OpenBoard",
    "KicadImport",
    "PlacedItem",
    "KicadPart",
    "BodyHint",
    "body_hint",
    "kicad_rule",
    "rules",
    "candidates",
    "fit",
    "pads",
    "with_pads",
    "KBoard",
    "KFootprint",
    "KPad",
]
