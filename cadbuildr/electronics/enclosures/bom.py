"""Bill of materials of a generated enclosure (contents excluded).

Every hardware part of this library answers ``bom_line()`` with
``{"item", "category"}``; stdlib screws are read from their ``ScrewHead``
interface; shell parts get the style's manufacturing process. Lines are
grouped by item text with a quantity.
"""

from __future__ import annotations

from collections import OrderedDict
from typing import Any, Dict, List

from cadbuildr.foundation import Assembly, Part

# style name -> {shell part name prefix: process}
PROCESSES: Dict[str, Dict[str, str]] = {
    "printed": {"": "3D print (FDM, PETG / ASA)"},
    "sheet_metal": {"": "Sheet metal, laser cut + bent"},
    "flatpack": {"": "Laser-cut sheet (plywood / acrylic)"},
    "extruded": {
        "tube": "Aluminium extrusion, cut to length",
        "carrier": "FR-4 / aluminium plate",
        "": "Aluminium plate, 2 mm",
    },
    "rack": {
        "front_panel": "Aluminium plate, 3 mm, anodised",
        "": "Sheet metal, laser cut + bent",
    },
}


def _process(style: str, name: str) -> str:
    table = PROCESSES.get(style, {"": "-"})
    for prefix, process in table.items():
        if prefix and name.startswith(prefix):
            return process
    return table.get("", "-")


def line_of(part: Any) -> Dict[str, str]:
    """``{"item", "category"}`` for one hardware part."""
    if hasattr(part, "bom_line"):
        return dict(part.bom_line())
    cls = type(part).__name__
    if cls == "DIN912Screw":
        head = part.interface("head_seat").spec
        return {
            "item": f"Socket head cap screw DIN 912 {head.size} x {float(head.length):g}",
            "category": "Fasteners",
        }
    return {"item": cls, "category": "Other"}


def enclosure_bom(enclosure: Any) -> List[Dict[str, Any]]:
    """Grouped lines: the shell parts (with their process), then hardware."""
    style = enclosure.style.name
    rows: "OrderedDict[tuple, Dict[str, Any]]" = OrderedDict()

    def add(line: Dict[str, Any], qty: int = 1) -> None:
        key = (line["item"], line.get("process"))
        if key in rows:
            rows[key]["qty"] += qty
        else:
            rows[key] = {**line, "qty": qty}

    shell_parts = [enclosure.base] + [
        p
        for k, p in enclosure.shell.parts.items()
        if isinstance(p, Part) and not hasattr(p, "bom_line") and type(p) is Part
    ]
    seen = set()
    for p in shell_parts:
        if id(p) in seen:
            continue
        seen.add(id(p))
        name = p.name.value
        add(
            {
                "item": f"{enclosure.name.value} {name}",
                "category": "Enclosure",
                "process": _process(style, name),
            }
        )
    for key, p in enclosure.parts.items():
        if not isinstance(p, (Part, Assembly)) or type(p) is Part:
            continue
        add(line_of(p))
    bosses = getattr(enclosure.style, "bosses", None)
    if bosses == "insert":
        for node in enclosure.base.interfaces:
            g = node.group.value if node.group is not None else None
            if g in ("bosses", "lid_bosses"):
                add(
                    {
                        "item": f"Heat-set insert {node.spec.size}",
                        "category": "Fasteners",
                    }
                )
    cord = float(getattr(enclosure.style, "gasket", 0.0) or 0.0)
    if cord:
        w, d = enclosure.fit.inner
        t = float(enclosure.style.wall)
        length = 2 * (w + t) + 2 * (d + t)
        add(
            {
                "item": f"Gasket cord {cord:g} mm (ISO 3601-1 section), {length:.0f} mm long",
                "category": "Seals",
            }
        )
    return list(rows.values())


__all__ = ["PROCESSES", "enclosure_bom", "line_of"]
