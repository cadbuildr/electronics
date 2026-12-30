"""Purchase data of bought modules: what ``cadbuildr-bom`` needs to put a
real, orderable line in a BOM (manufacturer, MPN, a default vendor with a
link and a unit price, mass).

A part keeps its :class:`Purchase` rows in a table keyed by its model and
returns :func:`bom_of` from ``__bom__()``. The result is a plain mapping
(the ``cadbuildr.bom`` ``BomInfo`` contract), so this library does not
depend on ``cadbuildr-bom``.

Prices are list prices in USD for ONE piece, read on the vendor page on
``checked`` (they drift; a BOM shows them as "list price on <date>").
US vendors come first (Adafruit, DigiKey, Pololu, Amazon US, Seeed US,
Waveshare), AliExpress only when nobody in the US sells the part.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

__all__ = ["Purchase", "bom_of"]


@dataclass(frozen=True)
class Purchase:
    """One orderable item.

    Args:
        part_number: manufacturer part number (or the vendor SKU when the
            maker publishes none — generic modules).
        designation: human name of the BOM line.
        manufacturer: who makes it ("generic" for unbranded modules).
        vendor: default vendor.
        url: product page at that vendor.
        unit_cost: USD for one piece (``None`` when no vendor lists it).
        mass_g: mass of one piece in grams.
        sku: vendor's own SKU when it differs from ``part_number``.
        pack_size: pieces in one vendor SKU (unit_cost is per pack).
        checked: date the price and link were read (ISO).
        sources: datasheet / drawing URLs the geometry comes from.
        category: BOM category.
    """

    part_number: str
    designation: str
    manufacturer: str
    vendor: str
    url: str
    unit_cost: Optional[float]
    mass_g: Optional[float]
    sku: Optional[str] = None
    pack_size: int = 1
    checked: str = "2026-12-09"
    sources: Tuple[str, ...] = ()
    category: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)


def bom_of(p: Purchase, **overrides: Any) -> Dict[str, Any]:
    """The ``BomInfo`` mapping of a purchased item (``procurement="buy"``,
    one vendor, mass from the catalogue). ``**overrides`` are ``BomInfo``
    fields that replace the ones built here, for example ``designation="Idler"``."""
    vendor: Dict[str, Any] = {
        "vendor": p.vendor,
        "sku": p.sku or p.part_number,
        "url": p.url,
        "pack_size": p.pack_size,
    }
    if p.unit_cost is not None:
        vendor["unit_cost"] = p.unit_cost
        vendor["currency"] = "USD"
    out: Dict[str, Any] = {
        "part_number": p.part_number,
        "designation": p.designation,
        "procurement": "buy",
        "vendors": [vendor],
        "extra": {
            "manufacturer": p.manufacturer,
            "price_checked": p.checked,
            "sources": list(p.sources),
            **p.extra,
        },
    }
    if p.category:
        out["category"] = p.category
    if p.unit_cost is not None:
        out["unit_cost"] = round(p.unit_cost / p.pack_size, 4)
        out["currency"] = "USD"
    if p.mass_g is not None:
        out["mass_kg"] = p.mass_g / 1000.0
        out["mass_source"] = "catalog"
    out.update(overrides)
    return out
